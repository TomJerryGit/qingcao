# -*- coding: utf-8 -*-
"""仓库卫生检查（审计 5-6）：根目录杂物与构建产物

用法:
    python tools/check_repo_hygiene.py [--root DIR] [--fail]

默认只报告（退出码 0）；加 `--fail` 时有杂物则返回 1，便于接进 CI。
"""

import argparse
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# 明确属于"运行时/编辑器残留"的文件名
JUNK_NAMES = {
    "findstr",
    "msg.txt",
    "crash.log",
    ".coverage",
    "session.json",
    "plugin_report.txt",
    ".dsh_write_probe.tmp",
}

# 后缀即杂物
JUNK_SUFFIXES = {".tmp", ".bak", ".orig", ".rej"}

# 无后缀但合法
NO_SUFFIX_ALLOW = {"VERSION", "LICENSE", "Dockerfile", "Makefile", "CHANGELOG"}

# 构建/缓存产物目录（只在报告里提示，不算"杂物"）
ARTIFACT_DIRS = {"build", "dist", "__pycache__", ".pytest_cache", ".ruff_cache", "release_runtime"}


def find_clutter(root: str = ".") -> list:
    """返回根目录下的杂物文件名（有序）"""
    out = []
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for name in names:
        path = os.path.join(root, name)
        if not os.path.isfile(path) or name.startswith("."):
            continue
        if name in JUNK_NAMES:
            out.append(name)
            continue
        _, ext = os.path.splitext(name)
        if ext.lower() in JUNK_SUFFIXES:
            out.append(name)
            continue
        if not ext and name not in NO_SUFFIX_ALLOW:
            out.append(name)
    return sorted(out)


def find_artifacts(root: str = ".") -> list:
    """返回存在的构建/缓存目录名（仅提示）"""
    out = []
    try:
        names = os.listdir(root)
    except OSError:
        return out
    for name in sorted(names):
        if name in ARTIFACT_DIRS and os.path.isdir(os.path.join(root, name)):
            out.append(name)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--fail", action="store_true", help="有杂物时返回非零")
    args = ap.parse_args(argv)

    clutter = find_clutter(args.root)
    artifacts = find_artifacts(args.root)

    if clutter:
        print("[hygiene] 根目录杂物 %d 个:" % len(clutter))
        for name in clutter:
            print("  - " + name)
        print("[hygiene] 建议删除，或确认已被 .gitignore 覆盖")
    else:
        print("[hygiene] 根目录干净")

    if artifacts:
        print("[hygiene] 构建/缓存目录（可清理，不影响源码）: %s" % ", ".join(artifacts))

    if args.fail and clutter:
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
