# -*- coding: utf-8 -*-
"""依赖锁一致性（审计 5-4）"""

import importlib.util
import os
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "check_lock.py")


def _load_tool():
    spec = importlib.util.spec_from_file_location("qc_check_lock", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_lock_file_is_consistent():
    """仓库里的 requirements-lock.txt 必须与 requirements.txt 一致"""
    out = subprocess.run(
        [sys.executable, TOOL],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout


def test_check_lock_detects_missing_dependency():
    mod = _load_tool()
    problems = mod.check_lock(
        "requests>=2.0\nmissing-pkg>=1.0\n",
        "requests==2.1.0\n",
    )
    assert any("missing-pkg" in p for p in problems), problems


def test_check_lock_detects_unsatisfied_version():
    mod = _load_tool()
    problems = mod.check_lock("requests>=99.0\n", "requests==2.1.0\n")
    assert any("不满足" in p for p in problems), problems


def test_check_lock_accepts_consistent_input():
    mod = _load_tool()
    assert mod.check_lock("requests>=2.0,<3\n", "requests==2.34.2\n") == []
