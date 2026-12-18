# -*- coding: utf-8 -*-
"""生成 GPLv3「对应源码」归档（2026-12-18 方案 B）。

用法::
    python tools/build_source_archive.py
    python tools/build_source_archive.py --out dist/QingCaoEditor-v2.26.50-source.zip

归档来自 `git ls-files --cached --others --exclude-standard`：包含当前工作树中
所有已跟踪文件与未忽略的新文件（本文件改动在提交前也能被归档）。排除 .gitignore
的构建产物/数据。归档内有一个顶层目录 QingCaoEditor-v<version>/ 与
SOURCE_MANIFEST.json（version、commit、dirty、生成时间），并强制包含许可文件。
"""

import argparse
import datetime
import json
import os
import subprocess
import sys
import zipfile


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if os.path.join(ROOT, "tools") not in sys.path:
    sys.path.insert(0, os.path.join(ROOT, "tools"))

from check_release_licenses import REQUIRED_LICENSE_FILES, missing_in_zip  # noqa: E402


def _git(args):
    return subprocess.check_output(["git"] + args, cwd=ROOT)


def _read_version():
    with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def _source_files():
    """返回排序后的 [(相对路径, 绝对路径)]；包含 tracked + 未忽略的新文件。"""
    raw = _git(["ls-files", "-z", "--cached", "--others", "--exclude-standard"])
    rels = sorted({p for p in raw.decode("utf-8").split("\0") if p})
    out = []
    for rel in rels:
        abs_path = os.path.join(ROOT, rel.replace("/", os.sep))
        if os.path.isfile(abs_path):
            out.append((rel.replace("\\", "/"), abs_path))
    return out


def _git_info():
    try:
        commit = _git(["rev-parse", "HEAD"]).decode("ascii").strip()
    except Exception:
        commit = ""
    try:
        dirty = bool(_git(["status", "--porcelain"]).strip())
    except Exception:
        dirty = False
    return commit, dirty


def default_out(version=None):
    version = version or _read_version()
    return os.path.join(ROOT, "dist", "QingCaoEditor-v%s-source.zip" % version)


def build_source_archive(out_path=None, version=None):
    """生成源码归档并校验许可文件；返回输出路径。"""
    version = version or _read_version()
    out_path = out_path or default_out(version)
    prefix = "QingCaoEditor-v%s" % version
    files = _source_files()
    rel_set = {rel for rel, _ in files}
    missing = [n for n in REQUIRED_LICENSE_FILES if n not in rel_set]
    if missing:
        raise SystemExit("[source] 源码树缺少许可文件，拒绝生成归档: %s" % missing)

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    tmp_path = out_path + ".tmp"
    commit, dirty = _git_info()
    manifest = {
        "schema": 1,
        "name": "QingCaoEditor",
        "version": version,
        "commit": commit,
        "dirty_worktree": dirty,
        "generated_at": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
        "note": "GPLv3 Corresponding Source archive. Includes build scripts and license files.",
    }
    try:
        with zipfile.ZipFile(tmp_path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for rel, abs_path in files:
                z.write(abs_path, arcname=prefix + "/" + rel)
            z.writestr(
                prefix + "/SOURCE_MANIFEST.json",
                json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            )
        os.replace(tmp_path, out_path)
    finally:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass

    miss = missing_in_zip(out_path)
    if miss:
        raise SystemExit("[source] 归档缺少许可文件: %s" % miss)
    print(
        "[source] 已生成 %s（%d 个文件，%.2f MB，version=%s commit=%s%s）"
        % (
            out_path,
            len(files) + 1,
            os.path.getsize(out_path) / 1048576.0,
            version,
            commit[:12],
            "，dirty" if dirty else "",
        )
    )
    return out_path


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成 GPLv3 对应源码归档")
    ap.add_argument(
        "--out", default=None, help="输出 ZIP 路径（默认 dist/QingCaoEditor-v<version>-source.zip）"
    )
    ap.add_argument("--version", default=None)
    args = ap.parse_args(argv)
    build_source_archive(args.out, args.version)
    return 0


if __name__ == "__main__":
    sys.exit(main())
