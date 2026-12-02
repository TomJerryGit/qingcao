# -*- coding: utf-8 -*-
"""把 JUnit XML 的失败用例输出为 GitHub 注解（审计附录 T.2）

背景：CI 日志需要仓库管理员权限才能读取，而 check-run annotations 是公开可读的。
把失败 nodeid 以 `::error` 工作流命令输出，GitHub 会把它们转成注解，
于是"哪些用例失败"可以直接从 API 读到，不必翻日志。

用法::

    python tools/junit_to_annotations.py linux-tests.xml
"""

import argparse
import os
import sys
import xml.etree.ElementTree as ET


def parse_failures(xml_text, limit=None):
    """返回 [(nodeid, message)]，按文档顺序"""
    root = ET.fromstring(xml_text)
    out = []
    for case in root.iter("testcase"):
        classname = case.get("classname") or ""
        name = case.get("name") or ""
        nodeid = "%s::%s" % (classname, name) if classname else name
        for bad in list(case.findall("failure")) + list(case.findall("error")):
            message = (bad.get("message") or bad.text or "").strip()
            first = message.splitlines()[0] if message else "failed"
            out.append((nodeid, first[:160]))
            if limit is not None and len(out) >= limit:
                return out
    return out


def to_annotations(failures):
    """生成 GitHub 注解行"""
    lines = []
    for nodeid, message in failures:
        safe = message.replace("\n", " ").replace("\r", " ")
        lines.append("::error title=Linux test failure::%s — %s" % (nodeid, safe))
    return lines


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("xml_path", nargs="?", default="linux-tests.xml")
    ap.add_argument("--limit", type=int, default=None)
    args = ap.parse_args(argv)

    if not os.path.isfile(args.xml_path):
        print("[junit] 未找到 %s（测试可能未产出报告）" % args.xml_path)
        return 0

    with open(args.xml_path, encoding="utf-8") as f:
        failures = parse_failures(f.read(), limit=args.limit)

    if not failures:
        print("[junit] 无失败用例")
        return 0

    print("[junit] 失败用例 %d 个：" % len(failures))
    for nodeid, message in failures:
        print("  - %s — %s" % (nodeid, message))
    for line in to_annotations(failures):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
