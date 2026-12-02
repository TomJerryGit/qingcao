# -*- coding: utf-8 -*-
"""工作流门禁纪律检查（审计附录 T）

规则：`continue-on-error: true` 必须同时写明「原因」与「移除条件」，
否则容错会退化成永久绿。本模块用合成 YAML 校验检测逻辑，不依赖仓库现状。
"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_tool():
    path = os.path.join(ROOT, "tools", "check_workflow_gates.py")
    spec = importlib.util.spec_from_file_location("qc_workflow_gates", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_missing_reason_is_reported():
    mod = _load_tool()
    text = "      - name: X\n        continue-on-error: true\n"
    problems = mod.violations(text)
    assert problems and problems[0][1] == ["原因", "移除条件"]


def test_documented_tolerance_passes():
    mod = _load_tool()
    text = (
        "      - name: Upload\n"
        "        # 原因：仅上传诊断，不影响结论\n"
        "        # 移除条件：官方提供开关后删除\n"
        "        continue-on-error: true\n"
    )
    assert mod.violations(text) == []


def test_window_finds_comment_above_step():
    """注释常写在步骤上方（隔了几行）也应被识别"""
    mod = _load_tool()
    text = (
        "  job:\n"
        "    # 原因：spike 平台\n"
        "    # 移除条件：转正后删除\n"
        "    steps:\n"
        "      - name: A\n"
        "        run: echo hi\n"
        "      - name: B\n"
        "        continue-on-error: true\n"
    )
    assert mod.violations(text) == []


def test_repo_workflows_are_clean():
    """仓库内所有工作流都必须满足纪律要求"""
    mod = _load_tool()
    assert mod.scan_dir() == []
