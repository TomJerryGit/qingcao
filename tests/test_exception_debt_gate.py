# -*- coding: utf-8 -*-
"""宽泛异常 / 静默 pass 债务基线门禁的回归测试。"""

import importlib.util
import json
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "check_exception_debt.py")
BASELINE = os.path.join(ROOT, "tools", "baselines", "exception_debt.json")


def _load():
    spec = importlib.util.spec_from_file_location("qc_exc_debt", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_count_source_rules():
    mod = _load()
    assert mod.count_source("try:\n    pass\nexcept Exception:\n    pass\n") == (1, 1)
    assert mod.count_source("try:\n    pass\nexcept ValueError:\n    pass\n") == (0, 0)
    assert mod.count_source("try:\n    pass\nexcept (ValueError, Exception):\n    pass\n") == (
        1,
        1,
    )
    assert mod.count_source("try:\n    pass\nexcept:\n    pass\n") == (1, 1)
    # 有日志/恢复动作的宽泛 except 只计 broad，不计 silent
    assert mod.count_source("try:\n    pass\nexcept Exception:\n    log()\n") == (1, 0)


def test_baseline_file_and_current_scan_are_consistent():
    mod = _load()
    current, errors = mod.scan()
    assert not errors
    with open(BASELINE, encoding="utf-8") as f:
        baseline = json.load(f)
    assert baseline["total"]["broad"] >= current["total"]["broad"]
    assert baseline["total"]["silent"] >= current["total"]["silent"]
    assert mod.compare(current, baseline) == []


def test_check_passes_on_current_tree():
    mod = _load()
    assert mod.main(["--check"]) == 0


def test_compare_flags_new_file_and_increase():
    mod = _load()
    baseline = {
        "total": {"broad": 1, "silent": 1},
        "files": {"a.py": {"broad": 1, "silent": 1}},
    }
    same = {"total": {"broad": 1, "silent": 1}, "files": {"a.py": {"broad": 1, "silent": 1}}}
    assert mod.compare(same, baseline) == []
    increased = {
        "total": {"broad": 2, "silent": 1},
        "files": {"a.py": {"broad": 2, "silent": 1}},
    }
    assert mod.compare(increased, baseline)
    new_file = {
        "total": {"broad": 2, "silent": 1},
        "files": {
            "a.py": {"broad": 1, "silent": 1},
            "new.py": {"broad": 1, "silent": 0},
        },
    }
    assert mod.compare(new_file, baseline)
