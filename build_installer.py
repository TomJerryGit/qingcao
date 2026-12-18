#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""构建 Windows 安装程序"""
import io
import os
import shutil
import subprocess
import sys


ROOT = os.path.dirname(os.path.abspath(__file__))
ISS_FILE = os.path.join(ROOT, 'installer.iss')
VERSION_ISS_FILE = os.path.join(ROOT, 'installer_version.iss')


def generate_version_iss() -> bool:
    """C4 修复：生成 installer_version.iss，供 installer.iss #include"""
    try:
        # P1-1: 版本号唯一来源 version.py
        try:
            from version import __version__
        except ImportError:  # pragma: no cover
            # 发布准备时修复：原为硬编码 "2.1.0"（version.py 导入失败时
            # 会生成过期版本的安装器）。改为读 VERSION 文件兜底。
            import os as _os
            _vf = _os.path.join(_os.path.dirname(_os.path.abspath(__file__)),
                                "VERSION")
            try:
                with open(_vf, encoding="utf-8") as _f:
                    __version__ = _f.read().strip()
            except OSError:
                __version__ = ""
            if not __version__:
                raise SystemExit(
                    "无法确定版本号：version.py 与 VERSION 均不可用"
                )

        content = (
            '; 此文件由 build_installer.py 自动生成，请勿手动编辑\n'
            f'#define MyAppVersion "{__version__}"\n'
        )
        with open(VERSION_ISS_FILE, 'w', encoding='utf-8') as f:
            f.write(content)
        print("[OK] 版本文件: installer_version.iss (v%s)" % __version__)
        return True
    except Exception as e:
        print("[ERROR] 生成版本文件失败: %s" % e)
        return False


def find_inno_setup():
    """查找 Inno Setup 编译程序"""
    candidates = [
        r"C:\Program Files (x86)\Inno Setup 6\ISCC.exe",
        r"C:\Program Files\Inno Setup 6\ISCC.exe",
        r"C:\Program Files (x86)\Inno Setup 5\ISCC.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs",
                     "Inno Setup 6", "ISCC.exe"),
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    # 检查 PATH
    found = shutil.which('iscc')
    if found:
        return found
    return None


def check_inno_setup() -> int:
    """检查 Inno Setup 是否可用（供 CI 的发布前置检查复用）

    审计附录 S：发布流水线原先在缺 ISCC 时静默跳过安装包、仍创建 Release。
    这里把"能否找到编译器"做成单一判定入口，避免 YAML 里再复制一套路径逻辑
    （`find_inno_setup` 还覆盖 winget 装的 per-user 路径）。
    """
    iscc = find_inno_setup()
    if iscc:
        print("[OK] Inno Setup: " + iscc)
        return 0

    print("[ERROR] 未找到 Inno Setup（安装包构建被中止）")
    print("  下载: https://jrsoftware.org/isdl.php")
    print("  或:   winget install JRSoftware.InnoSetup")
    print("  或:   choco install innosetup -y")
    print("  注意: winget 默认装到 %LOCALAPPDATA%\\Programs\\Inno Setup 6，本脚本已覆盖该路径")
    return 1


def main():
    print("=" * 60)
    print("青草编辑器 - 安装包构建")
    print("=" * 60)

    # 1. 检查 Inno Setup（失败时已由 check_inno_setup 打印指引）
    if check_inno_setup() != 0:
        return 1
    iscc = find_inno_setup()

    # 2. 检查 dist
    dist = os.path.join(ROOT, 'dist', 'QingCaoEditor')
    if not os.path.isdir(dist):
        print("[ERROR] 未找到构建输出: " + dist)
        print("请先运行: python build.py")
        return 1

    print("[OK] 构建输出: " + dist)

    # GPLv3 合规（2026-12-18）：安装包源目录必须带齐许可文件（build.py 负责复制）
    try:
        from tools.check_release_licenses import missing_in_directory

        missing_licenses = missing_in_directory(dist)
    except Exception as e:
        print("[ERROR] 无法校验 GPLv3 许可文件: %s" % e)
        return 1
    if missing_licenses:
        print("[ERROR] 构建输出缺少 GPLv3 许可文件: %s" % ", ".join(missing_licenses))
        print("请重新运行 python build.py（或者检查 build.py 的 LICENSE_BUNDLE_FILES）")
        return 1

    # 3. 检查图标
    icon = os.path.join(ROOT, 'resources', 'icons', 'qingcao.ico')
    if not os.path.exists(icon):
        print("[WARN] 图标不存在: " + icon)

    # 4. 生成版本文件（C4 修复）
    # 审计 5-1：生成失败必须中止。否则 installer.iss 会沿用仓库里遗留的
    # 旧版本号，产出 QingCaoEditor_Setup_v<旧版本>.exe，而资产校验期望
    # 新版本 —— 发布链路会在最后一步才失败。
    if not generate_version_iss():
        print("[ERROR] 无法生成 installer_version.iss，已中止")
        return 1

    # 5. 运行 Inno Setup 编译
    print()
    print("[RUN] 编译安装包...")
    iss_file = ISS_FILE
    try:
        src = io.open(ISS_FILE, encoding="utf-8").read() if False else open(ISS_FILE, encoding="utf-8").read()
        lang = os.path.join(ROOT, "installer",
                            "ChineseSimplified.isl")
        if "ChineseSimplified.isl" in src and not os.path.isfile(lang):
            lines = [ln for ln in src.splitlines()
                     if "ChineseSimplified.isl" not in ln]
            iss_file = os.path.join(ROOT, "installer_local.iss")
            open(iss_file, "w", encoding="utf-8").write("\n".join(lines) + "\n")
            print("[WARN] 缺少中文语言文件，使用英文安装界面编译")
    except Exception as e:
        print("[WARN] 准备本地 ISS 失败: %s" % e)
    cmd = [iscc, iss_file]

    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print("[ERROR] 编译失败")
        return result.returncode

    # 5. 显示结果
    installer_dir = os.path.join(ROOT, 'installer')
    if os.path.isdir(installer_dir):
        files = [f for f in os.listdir(installer_dir)
                 if f.endswith('.exe')]
        if files:
            latest = max(
                [os.path.join(installer_dir, f) for f in files],
                key=os.path.getmtime
            )
            size_mb = os.path.getsize(latest) / 1024 / 1024
            print()
            print("=" * 60)
            print("[OK] 安装包构建成功！")
            print("  文件: " + latest)
            print("  大小: %.1f MB" % size_mb)
            print("=" * 60)

    return 0


def cli(argv=None) -> int:
    """命令行入口：`--check` 只检查编译环境（供 CI 前置检查使用）"""
    import argparse

    ap = argparse.ArgumentParser(description="构建 Windows 安装程序")
    ap.add_argument(
        "--check",
        action="store_true",
        help="只检查 Inno Setup 是否可用，不执行构建",
    )
    args = ap.parse_args(argv)
    if args.check:
        return check_inno_setup()
    return main()


if __name__ == "__main__":
    sys.exit(cli())
