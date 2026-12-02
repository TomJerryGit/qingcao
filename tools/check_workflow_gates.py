# -*- coding: utf-8 -*-
"""工作流门禁纪律检查（审计附录 T）

规则：`.github/workflows/*.yml` 里每一处 `continue-on-error: true` 都必须在
附近的注释中同时写明 **原因** 与 **移除条件**。否则这条容错迟早变成
"永远绿"的假门禁 —— 本轮审计已经因此挖出 3 处长期失效的检查。

写法约定（注释可写在步骤上方或同行）::

    # 原因：macOS 仅为探索性 spike，非合并门禁
    # 移除条件：spike 转为正式平台后删除本步骤
    continue-on-error: true

用法::

    python tools/check_workflow_gates.py          # 检查（有问题退出码 1）
    python tools/check_workflow_gates.py --list   # 列出所有容错点及说明
"""

import argparse
import glob
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKFLOWS_DIR = os.path.join(ROOT, ".github", "workflows")
MARKER = "continue-on-error: true"
REQUIRED = ("原因", "移除条件")
WINDOW = 20  # 向上查看的注释行窗口


def _comment_blob(lines, index, window=WINDOW):
    """收集该行之前 window 行内的注释文本（含同行注释）"""
    start = max(0, index - window)
    parts = []
    for line in lines[start : index + 1]:
        stripped = line.strip()
        pos = stripped.find("#")
        if pos >= 0:
            parts.append(stripped[pos:])
    return "\n".join(parts)


def violations(text, window=WINDOW):
    """返回 [(行号, 缺少的标记)]"""
    lines = text.splitlines()
    out = []
    for index, line in enumerate(lines):
        if MARKER not in line:
            continue
        blob = _comment_blob(lines, index, window=window)
        missing = [marker for marker in REQUIRED if marker not in blob]
        if missing:
            out.append((index + 1, missing))
    return out


def scan_dir(directory=WORKFLOWS_DIR):
    """返回 [(相对路径, 行号, 缺少的标记)]"""
    out = []
    for path in sorted(glob.glob(os.path.join(directory, "*.yml"))):
        try:
            with open(path, encoding="utf-8") as f:
                text = f.read()
        except OSError:
            continue
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        for line_no, missing in violations(text):
            out.append((rel, line_no, missing))
    return out


def list_sites(directory=WORKFLOWS_DIR):
    """列出所有容错点及其说明（用于人工复核）"""
    out = []
    for path in sorted(glob.glob(os.path.join(directory, "*.yml"))):
        with open(path, encoding="utf-8") as f:
            lines = f.read().splitlines()
        rel = os.path.relpath(path, ROOT).replace("\\", "/")
        for index, line in enumerate(lines):
            if MARKER in line:
                blob = _comment_blob(lines, index)
                has_reason = REQUIRED[0] in blob
                has_remove = REQUIRED[1] in blob
                out.append((rel, index + 1, has_reason, has_remove))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", action="store_true", help="列出所有容错点及说明状态")
    args = ap.parse_args(argv)

    if args.list:
        sites = list_sites()
        print("[workflow-gates] 共 %d 处 continue-on-error:" % len(sites))
        for rel, line_no, has_reason, has_remove in sites:
            marks = []
            marks.append("原因✓" if has_reason else "原因✗")
            marks.append("移除条件✓" if has_remove else "移除条件✗")
            print("  - %s:%d  %s" % (rel, line_no, " ".join(marks)))
        return 0

    problems = scan_dir()
    if problems:
        print("[workflow-gates] 发现 %d 处容错缺少说明：" % len(problems))
        for rel, line_no, missing in problems:
            print("  - %s:%d 缺少 %s" % (rel, line_no, "+".join(missing)))
        print()
        print("请在注释中补上「原因：...」和「移除条件：...」，否则就是下一颗雷。")
        return 1

    print("[workflow-gates] OK：所有 continue-on-error 都写明了原因与移除条件")
    return 0


if __name__ == "__main__":
    sys.exit(main())
