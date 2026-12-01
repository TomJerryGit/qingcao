# -*- coding: utf-8 -*-
"""为 requirements-lock.txt 补 `--hash=`（不下载 wheel）

背景
----
`pip-compile --generate-hashes` 会把**每个候选 wheel/sdist 完整下载**再算哈希，
PyQt5 这类包一个版本就有多个几十 MB 的文件 —— 国内网络基本必然读超时。

PyPI 的 JSON API 已经给出每个文件的 `digests.sha256`，所以这里直接取元数据：

    https://pypi.org/pypi/<name>/<version>/json

用法::

    python tools/gen_lock_hashes.py --check   # 只检查缺哪些 hash（退出码 1 = 有缺失）
    python tools/gen_lock_hashes.py --write   # 补齐并写回 requirements-lock.txt

写入后可用 `python tools/check_lock.py --require-hashes` 校验完整性。
"""

import argparse
import json
import os
import re
import sys
import urllib.request


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCK_FILE = os.path.join(ROOT, "requirements-lock.txt")
DEFAULT_INDEX = "https://pypi.org"

_PIN_RE = re.compile(
    r"^([A-Za-z0-9][A-Za-z0-9._-]*)\s*(\[[^\]]*\])?\s*==\s*([^;\s]+)\s*(?:;\s*(.+))?$"
)
_HASH_RE = re.compile(r"--hash=[A-Za-z0-9]+:([A-Fa-f0-9]+)")


def logical_lines(text: str) -> list:
    """把 `\\` 续行合并成逻辑行"""
    out = []
    buf = ""
    for raw in text.splitlines():
        line = raw.rstrip()
        if line.endswith("\\"):
            buf += line[:-1] + " "
            continue
        buf += line
        out.append(buf)
        buf = ""
    if buf:
        out.append(buf)
    return out


def parse_entries(text: str) -> list:
    """解析锁文件，返回条目列表

    条目是 dict：
      * {"kind": "verbatim", "text": "# 注释"}   —— 原样保留
      * {"kind": "pin", "name", "version", "marker", "hashes": [...]}
    """
    entries = []
    for line in logical_lines(text):
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or stripped.startswith("-"):
            entries.append({"kind": "verbatim", "text": line.rstrip()})
            continue
        hashes = _HASH_RE.findall(stripped)
        # 先把 --hash 选项摘掉，剩下的才是 "name==version ; marker"
        body = re.sub(r"--hash=\S+", "", stripped).strip()
        m = _PIN_RE.match(body) if body else None
        if not m:
            entries.append({"kind": "verbatim", "text": line.rstrip()})
            continue
        entries.append(
            {
                "kind": "pin",
                "name": m.group(1),
                "version": m.group(3),
                "marker": (m.group(4) or "").strip(),
                "hashes": hashes,
            }
        )
    return entries


def render_entries(entries: list) -> str:
    """把条目渲染回锁文件文本"""
    lines = []
    for entry in entries:
        if entry["kind"] != "pin":
            lines.append(entry["text"])
            continue
        head = "%s==%s" % (entry["name"], entry["version"])
        if entry.get("marker"):
            head += " ; %s" % entry["marker"]
        hashes = entry.get("hashes") or []
        if not hashes:
            lines.append(head)
            continue
        lines.append(head + " \\")
        for i, digest in enumerate(hashes):
            suffix = " \\" if i < len(hashes) - 1 else ""
            lines.append("    --hash=sha256:%s%s" % (digest, suffix))
    return "\n".join(lines) + "\n"


def missing_hashes(entries: list) -> list:
    """返回缺少 hash 的依赖名列表"""
    return [
        "%s==%s" % (e["name"], e["version"])
        for e in entries
        if e["kind"] == "pin" and not e.get("hashes")
    ]


def strip_hashes(text: str) -> str:
    """去掉 `--hash` 选项与续行符，得到等价的纯版本清单

    `pip-audit` 不解析带 hash 的 requirements（会直接报错），而审计只需要
    "装了哪些版本"，因此生成一份无 hash 的临时副本给它。
    """
    lines = []
    for entry in parse_entries(text):
        if entry["kind"] != "pin":
            lines.append(entry["text"])
            continue
        head = "%s==%s" % (entry["name"], entry["version"])
        if entry.get("marker"):
            head += " ; %s" % entry["marker"]
        lines.append(head)
    return "\n".join(lines) + "\n"


def fetch_sha256(
    name: str, version: str, index: str = DEFAULT_INDEX, timeout: float = 30.0
) -> list:
    """从 PyPI JSON API 取该版本所有文件的 sha256（返回排序去重列表）"""
    url = "%s/pypi/%s/%s/json" % (index.rstrip("/"), name, version)
    with urllib.request.urlopen(url, timeout=timeout) as resp:  # noqa: S310 - 固定 https 索引
        data = json.load(resp)
    digests = {item.get("digests", {}).get("sha256", "") for item in data.get("urls", [])}
    return sorted(d for d in digests if d)


def fill_hashes(entries: list, fetcher=fetch_sha256, index: str = DEFAULT_INDEX) -> int:
    """为缺 hash 的条目补充哈希，返回补齐数量（fetcher 可注入便于测试）"""
    filled = 0
    for entry in entries:
        if entry["kind"] != "pin" or entry.get("hashes"):
            continue
        hashes = fetcher(entry["name"], entry["version"], index)
        if hashes:
            entry["hashes"] = hashes
            filled += 1
    return filled


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="只报告缺少 hash 的依赖")
    ap.add_argument("--write", action="store_true", help="补齐并写回锁文件")
    ap.add_argument(
        "--strip-out",
        metavar="PATH",
        help="写出不含 --hash 的等价清单（供 pip-audit 使用）",
    )
    ap.add_argument("--index", default=DEFAULT_INDEX, help="索引基地址（可用镜像）")
    args = ap.parse_args(argv)

    if not os.path.isfile(LOCK_FILE):
        print("[gen_hash] 缺少 requirements-lock.txt")
        return 1

    with open(LOCK_FILE, encoding="utf-8") as f:
        text = f.read()

    if args.strip_out:
        with open(args.strip_out, "w", encoding="utf-8", newline="\n") as f:
            f.write(strip_hashes(text))
        print("[gen_hash] 已写出无 hash 清单 → %s" % args.strip_out)
        return 0

    entries = parse_entries(text)
    missing = missing_hashes(entries)

    if args.check or not args.write:
        if missing:
            print("[gen_hash] 以下 %d 个依赖缺少 --hash：" % len(missing))
            for name in missing:
                print("  - " + name)
            print("[gen_hash] 运行 `python tools/gen_lock_hashes.py --write` 补齐")
            return 1
        print("[gen_hash] 所有依赖都带 --hash")
        return 0

    try:
        filled = fill_hashes(entries, index=args.index)
    except Exception as e:
        print("[gen_hash] 获取 hash 失败: %s" % e)
        return 1

    with open(LOCK_FILE, "w", encoding="utf-8", newline="\n") as f:
        f.write(render_entries(entries))
    print("[gen_hash] 已补齐 %d 个依赖的 hash → %s" % (filled, LOCK_FILE))
    return 0


if __name__ == "__main__":
    sys.exit(main())
