# -*- coding: utf-8 -*-
"""JUnit → GitHub 注解（审计附录 T.2 的诊断链路）"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SAMPLE = """<?xml version="1.0" encoding="utf-8"?>
<testsuites>
  <testsuite name="pytest" tests="3" failures="1" errors="1">
    <testcase classname="tests.test_a" name="test_ok"/>
    <testcase classname="tests.test_a" name="test_bad">
      <failure message="AssertionError: boom">traceback...</failure>
    </testcase>
    <testcase classname="tests.test_b" name="test_err">
      <error message="RuntimeError: qt">traceback...</error>
    </testcase>
  </testsuite>
</testsuites>
"""


def _load_tool():
    path = os.path.join(ROOT, "tools", "junit_to_annotations.py")
    spec = importlib.util.spec_from_file_location("qc_junit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_parses_failures_and_errors():
    mod = _load_tool()
    failures = mod.parse_failures(SAMPLE)
    assert [n for n, _ in failures] == [
        "tests.test_a::test_bad",
        "tests.test_b::test_err",
    ]
    assert "AssertionError" in failures[0][1]


def test_emits_github_annotations():
    mod = _load_tool()
    lines = mod.to_annotations(mod.parse_failures(SAMPLE))
    assert lines[0].startswith("::error title=Linux test failure::tests.test_a::test_bad")
    assert "\n" not in lines[0]


def test_limit_truncates():
    mod = _load_tool()
    assert len(mod.parse_failures(SAMPLE, limit=1)) == 1


def test_missing_file_is_not_fatal(tmp_path, capsys):
    mod = _load_tool()
    missing = str(tmp_path / "nope.xml")
    assert mod.main([missing]) == 0
    assert "未找到" in capsys.readouterr().out
