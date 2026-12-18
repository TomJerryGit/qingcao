# -*- coding: utf-8 -*-
"""GPLv3 合规门禁（2026-12-18）：发行目录 / 便携 ZIP / 源码归档必须携带许可文件。

用法::
    python tools/check_release_licenses.py                 # 用 VERSION 推导默认路径
    python tools/check_release_licenses.py --version 2.26.50
    python tools/check_release_licenses.py --dist-dir dist/QingCaoEditor \
        --zip dist/QingCaoEditor-v2.26.50-windows.zip \
        --zip dist/QingCaoEditor-v2.26.50-source.zip

退出码 0 = 全部通过；1 = 有缺失。
"""

import argparse
import os
import sys
import zipfile


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 发行包必须携带的许可/声明文件（方案 B：发行版整体 GPLv3，Qt 运行库 LGPLv3）。
REQUIRED_LICENSE_FILES = (
    "LICENSE",
    "COPYING",
    "COPYING.LESSER",
    "LICENSE_DISTRIBUTION.txt",
    "THIRD_PARTY_NOTICES.md",
)


def _read_version():
    with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def default_paths(version):
    """返回 (dist_dir, windows_zip, source_zip)。"""
    return (
        os.path.join(ROOT, "dist", "QingCaoEditor"),
        os.path.join(ROOT, "dist", "QingCaoEditor-v%s-windows.zip" % version),
        os.path.join(ROOT, "dist", "QingCaoEditor-v%s-source.zip" % version),
    )


def missing_in_directory(directory):
    """返回目录中缺少的必需许可文件清单。"""
    return [n for n in REQUIRED_LICENSE_FILES if not os.path.isfile(os.path.join(directory, n))]


def _names_have(names, fname):
    """允许根级文件或一个顶层前缀目录（源码归档形如 prefix/LICENSE）。"""
    if fname in names:
        return True
    for n in names:
        parts = n.replace("\\", "/").split("/")
        if len(parts) == 2 and parts[0] and parts[1] == fname:
            return True
    return False


def missing_in_zip(zip_path):
    """返回 ZIP 中缺少的必需许可文件清单；损坏/不可读时返回全部（视为缺失）。"""
    try:
        with zipfile.ZipFile(zip_path) as z:
            names = set(z.namelist())
    except Exception:
        return list(REQUIRED_LICENSE_FILES)
    return [n for n in REQUIRED_LICENSE_FILES if not _names_have(names, n)]


def check_release(version=None, dist_dir=None, zips=None):
    """检查一次发布的三类输入；返回问题字符串列表（空 = 通过）。"""
    version = version or _read_version()
    default_dist, default_win_zip, default_source_zip = default_paths(version)
    dist_dir = dist_dir or default_dist
    if zips is None:
        zips = [default_win_zip, default_source_zip]

    problems = []
    if not os.path.isdir(dist_dir):
        problems.append("发行目录不存在: %s" % dist_dir)
    else:
        missing = missing_in_directory(dist_dir)
        if missing:
            problems.append("发行目录缺少许可文件: %s（%s）" % (missing, dist_dir))

    for z in zips:
        if not os.path.isfile(z):
            problems.append("归档不存在: %s" % z)
            continue
        missing = missing_in_zip(z)
        if missing:
            problems.append("归档缺少许可文件: %s（%s）" % (missing, z))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description="检查 GPLv3 发布资产中的许可文件")
    ap.add_argument("--version", default=None)
    ap.add_argument("--dist-dir", default=None)
    ap.add_argument(
        "--dist-only",
        action="store_true",
        help="只检查发行目录（构建后、归档前使用；默认同时检查两个 ZIP）",
    )
    ap.add_argument(
        "--zip",
        dest="zips",
        action="append",
        default=None,
        help="要检查的 ZIP（可重复；默认检查 Windows ZIP 与源码归档）",
    )
    args = ap.parse_args(argv)
    version = args.version or _read_version()
    zips = [] if args.dist_only else args.zips
    problems = check_release(version=version, dist_dir=args.dist_dir, zips=zips)
    if problems:
        for p in problems:
            print("[release-licenses] FAIL: %s" % p)
        return 1
    print(
        "[release-licenses] OK: 发行目录 + %d 个归档均含 %s"
        % (
            0 if args.dist_only else (2 if args.zips is None else len(args.zips)),
            ", ".join(REQUIRED_LICENSE_FILES),
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
