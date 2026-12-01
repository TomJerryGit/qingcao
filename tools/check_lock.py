# -*- coding: utf-8 -*-
"""校验 requirements-lock.txt 与 requirements.txt 是否一致（审计 5-4）

用法:
    python tools/check_lock.py [--verbose]

规则:
  1. requirements.txt 里的**每一个直接依赖**都必须在 lock 中出现；
  2. lock 中必须是 `name==version` 的精确版本；
  3. 该版本必须满足 requirements.txt 的版本区间；
  4. lock 里允许有 requirements.txt 之外的行（传递依赖/历史残留），
     但会以提示形式列出来，方便清理。

退出码：0 一致；1 有漂移。
"""

import argparse
import os
import re
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REQ_FILE = os.path.join(ROOT, "requirements.txt")
LOCK_FILE = os.path.join(ROOT, "requirements-lock.txt")

_NAME_RE = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)")


def _norm(name: str) -> str:
    return (name or "").strip().lower().replace("_", "-")


def _strip_marker(line: str) -> str:
    return line.split(";", 1)[0].strip()


def parse_requirements(text: str) -> list:
    """返回 [(name, specifier_text, raw)]；跳过注释/空行/选项/`-r`"""
    out = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        line = _strip_marker(line)
        if not line:
            continue
        m = _NAME_RE.match(line)
        if not m:
            continue
        name = m.group(1)
        rest = line[len(name) :].strip()
        # 去掉 extras（[foo]）后再取版本约束
        if rest.startswith("["):
            close = rest.find("]")
            if close != -1:
                rest = rest[close + 1 :].strip()
        out.append((name, rest, raw.strip()))
    return out


def _logical_lines(text: str) -> list:
    """把 `\\` 续行合并成逻辑行（pip-compile --generate-hashes 的输出格式）"""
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


def parse_lock(text: str) -> dict:
    """返回 {normalized_name: version}；无法解析的行忽略

    兼容 `pip-compile --generate-hashes` 产物：`--hash=...` 与 `\\` 续行
    会被剔除，只取 `==` 后面的版本号。
    """
    out = {}
    for raw in _logical_lines(text):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        line = _strip_marker(line)
        if "==" not in line:
            continue
        name, version = line.split("==", 1)
        name = _norm(name.split("[")[0])
        version = version.strip().split()[0] if version.strip() else ""
        if name and version:
            out[name] = version
    return out


def parse_lock_hashes(text: str) -> dict:
    """返回 {normalized_name: hash 个数}（没有 hash 的为 0）"""
    out = {}
    for raw in _logical_lines(text):
        line = raw.strip()
        if not line or line.startswith("#") or line.startswith("-"):
            continue
        if "==" not in line:
            continue
        name = _norm(line.split("==", 1)[0].split("[")[0])
        out[name] = len(re.findall(r"--hash=[A-Za-z0-9]+:", line))
    return out


def check_lock(requirements_text: str, lock_text: str, require_hashes: bool = False) -> list:
    """返回问题列表（空表示一致）

    `require_hashes=True` 时额外要求每个直接依赖都带 `--hash=`，
    用于在 `pip-compile --generate-hashes` 之后把"可复现安装"锁死。
    """
    problems = []
    lock = parse_lock(lock_text)
    if not lock:
        return ["requirements-lock.txt 中没有任何 `name==version` 行"]
    hashes = parse_lock_hashes(lock_text) if require_hashes else {}

    try:
        from packaging.specifiers import SpecifierSet
        from packaging.version import Version
    except Exception:  # pragma: no cover - 打包环境缺失时降级
        SpecifierSet = None
        Version = None

    for name, spec_text, raw in parse_requirements(requirements_text):
        key = _norm(name)
        if key not in lock:
            problems.append("依赖 %r 未出现在 requirements-lock.txt 中" % name)
            continue
        version = lock[key]
        if require_hashes and not hashes.get(key):
            problems.append(
                "依赖 %r 在 requirements-lock.txt 中没有 `--hash=`（无法复现安装）" % name
            )
        if not spec_text:
            continue
        if SpecifierSet is None:
            continue
        try:
            spec = SpecifierSet(spec_text)
            if not spec.contains(Version(version), prereleases=True):
                problems.append(
                    "依赖 %r 锁定为 %s，不满足 %r（来源: %s）" % (name, version, spec_text, raw)
                )
        except Exception as e:
            problems.append("依赖 %r 的版本约束无法解析: %s" % (name, e))

    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--verbose", action="store_true")
    ap.add_argument(
        "--require-hashes",
        action="store_true",
        help="要求每个直接依赖都带 --hash=（用于 pip-compile --generate-hashes 之后）",
    )
    args = ap.parse_args(argv)

    if not os.path.isfile(REQ_FILE):
        print("[check_lock] 缺少 requirements.txt")
        return 1
    if not os.path.isfile(LOCK_FILE):
        print("[check_lock] 缺少 requirements-lock.txt")
        return 1

    with open(REQ_FILE, encoding="utf-8") as f:
        req_text = f.read()
    with open(LOCK_FILE, encoding="utf-8") as f:
        lock_text = f.read()

    problems = check_lock(req_text, lock_text, require_hashes=args.require_hashes)
    if problems:
        print("[check_lock] 发现 %d 处不一致:" % len(problems))
        for p in problems:
            print("  - " + p)
        print("[check_lock] 请更新 requirements-lock.txt（保持精确版本）")
        return 1

    if args.verbose:
        locked = parse_lock(lock_text)
        direct = {_norm(n) for n, _, _ in parse_requirements(req_text)}
        extra = sorted(set(locked) - direct)
        print("[check_lock] OK，%d 个直接依赖全部锁定" % len(direct))
        if extra:
            print(
                "[check_lock] 提示：lock 中另有 %d 个非直接依赖: %s"
                % (len(extra), ", ".join(extra))
            )
    else:
        print("[check_lock] OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
