# -*- coding: utf-8 -*-
"""宽泛异常 / 静默 pass 债务的基线门禁（2026-12-18 评估整改）

背景：v2.26.50 的产品源码（app/core/ui/infrastructure/plugins）里有大量
``except Exception`` / 裸 except，其中约四成处理体只有一个 ``pass``。
这些静默失败让缺陷难以定位。本工具把「债务」量化为两个指标，并把当前值
写进基线（tools/baselines/exception_debt.json）：

  * broad  —— ``except Exception`` / ``except BaseException`` / 裸 except 的数量
  * silent —— broad 异常处理体只有一个 ``pass`` 的数量

门禁规则（只降不升 / 新代码禁止新增）：
  * 每个文件、每项指标都不能高于基线；
  * 基线里没有的新文件只要出现债务就算新增，直接失败；
  * 总量也不得高于基线；
  * 修好之后用 ``--write-baseline`` 收紧基线（若某项比基线高会被拒绝，
    除非显式 ``--force``；所以基线不可能被悄悄放松）。

用法::
    python tools/check_exception_debt.py --check
    python tools/check_exception_debt.py --write-baseline
    python tools/check_exception_debt.py --check --baseline PATH
"""

import argparse
import ast
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_BASELINE = os.path.join(ROOT, "tools", "baselines", "exception_debt.json")
SCAN_ROOTS = ("app", "core", "ui", "infrastructure", "plugins")
METRICS = ("broad", "silent")


def _is_broad(handler_type):
    """except 子句是否捕获了过宽的异常类型。"""
    if handler_type is None:  # 裸 except
        return True
    if isinstance(handler_type, ast.Name):
        return handler_type.id in ("Exception", "BaseException")
    if isinstance(handler_type, ast.Tuple):
        return any(_is_broad(elt) for elt in handler_type.elts)
    return False


def count_source(text):
    """返回 (broad, silent)。语法错误向上抛，由调用方记录。"""
    tree = ast.parse(text)
    broad = 0
    silent = 0
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and _is_broad(node.type):
            broad += 1
            if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                silent += 1
    return broad, silent


def iter_source_files():
    for root in SCAN_ROOTS:
        for dirpath, dirnames, filenames in os.walk(os.path.join(ROOT, root)):
            dirnames[:] = [d for d in dirnames if d != "__pycache__"]
            for name in sorted(filenames):
                if name.endswith(".py"):
                    full = os.path.join(dirpath, name)
                    yield os.path.relpath(full, ROOT).replace("\\", "/")


def scan(baseline_path=None):
    """扫描全部源文件，返回 {total:{broad,silent}, files:{path:{broad,silent}}}。"""
    files = {}
    total = {"broad": 0, "silent": 0}
    errors = []
    for rel in iter_source_files():
        path = os.path.join(ROOT, rel)
        try:
            # utf-8-sig：4 个历史文件带 BOM；不处理会静默漏算（基线从 2444→2457）
            with open(path, encoding="utf-8-sig", errors="replace") as f:
                text = f.read()
            broad, silent = count_source(text)
        except SyntaxError as e:
            errors.append("%s: %s" % (rel, e))
            continue
        if broad or silent:
            files[rel] = {"broad": broad, "silent": silent}
        total["broad"] += broad
        total["silent"] += silent
    return {"total": total, "files": files}, errors


def compare(current, baseline):
    """返回问题列表；空 = 通过。只允许下降，不允许任何文件/总量上升。"""
    problems = []
    base_files = baseline.get("files", {}) if isinstance(baseline, dict) else {}
    cur_files = current.get("files", {})
    for rel in sorted(set(base_files) | set(cur_files)):
        cur = cur_files.get(rel, {})
        base = base_files.get(rel, {})
        for metric in METRICS:
            c = int(cur.get(metric, 0) or 0)
            b = int(base.get(metric, 0) or 0)
            if c > b:
                problems.append("%s: %s 新增/上升 %d（%d → %d）" % (rel, metric, c - b, b, c))
    for metric in METRICS:
        c = int(current.get("total", {}).get(metric, 0) or 0)
        b = int(baseline.get("total", {}).get(metric, 0) or 0)
        if c > b:
            problems.append("总量 %s 上升：%d → %d" % (metric, b, c))
    return problems


def load_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def write_baseline(path, current, previous=None, force=False):
    """写出新基线：默认拒绝任何上升（只允许收紧或持平）。"""
    if previous and not force:
        problems = compare(current, previous)
        if problems:
            raise SystemExit(
                "[exception_debt] 拒绝写入：基线会上升（只升不降）。\n  - "
                + "\n  - ".join(problems[:20])
                + ("\n  ...另有 %d 项" % (len(problems) - 20) if len(problems) > 20 else "")
            )
    payload = {
        "_comment": "宽泛异常/静默 pass 债务基线（只降不升）。由 tools/check_exception_debt.py 生成；"
        "数量只能下降或持平。修好一批后用 --write-baseline 收紧，禁止 --force 放松。",
        "measured_at": "2026-12-18",
        "scope": list(SCAN_ROOTS),
        "total": current["total"],
        "files": dict(sorted(current["files"].items())),
    }
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1, sort_keys=False)
        f.write("\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true", help="检查债务未超过基线（CI 用）")
    ap.add_argument("--write-baseline", action="store_true", help="把当前值写为基线（只允许收紧）")
    ap.add_argument("--baseline", default=DEFAULT_BASELINE, help="基线 JSON 路径")
    ap.add_argument("--force", action="store_true", help="仅与 --write-baseline 连用：允许放松基线")
    args = ap.parse_args(argv)

    current, errors = scan()
    total = current["total"]
    print(
        "[exception_debt] broad=%d silent=%d files=%d"
        % (total["broad"], total["silent"], len(current["files"]))
    )
    if errors:
        for e in errors:
            print("[exception_debt] 解析失败：%s" % e)
        return 1

    if args.write_baseline:
        previous = None
        if os.path.isfile(args.baseline):
            try:
                previous = load_json(args.baseline)
            except Exception:
                previous = None
        write_baseline(args.baseline, current, previous, force=args.force)
        print("[exception_debt] 基线已写入：%s" % args.baseline)
        return 0

    if args.check:
        if not os.path.isfile(args.baseline):
            print("[exception_debt] 缺少基线：%s" % args.baseline)
            return 1
        try:
            baseline = load_json(args.baseline)
        except Exception as e:
            print("[exception_debt] 读取基线失败：%s" % e)
            return 1
        problems = compare(current, baseline)
        base_total = baseline.get("total", {})
        for metric in METRICS:
            print(
                "[exception_debt] %s: %d（基线 %s）"
                % (metric, total[metric], base_total.get(metric, "?"))
            )
        if problems:
            for p in problems[:30]:
                print("[exception_debt] FAIL: %s" % p)
            if len(problems) > 30:
                print("[exception_debt] ...另有 %d 项" % (len(problems) - 30))
            return 1
        print("[exception_debt] OK：没有新增债务")
        return 0

    ap.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
