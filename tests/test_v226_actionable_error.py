# -*- coding: utf-8 -*-
"""可操作错误提示"""


def test_suggestions():
    from ui.actionable_error import format_detail, suggestions_for

    assert any("路径" in s for s in suggestions_for(FileNotFoundError()))
    assert any("只读" in s or "占用" in s for s in suggestions_for(PermissionError()))
    assert any("pip install" in s for s in suggestions_for(ModuleNotFoundError()))


def test_detail_contains_traceback():
    from ui.actionable_error import format_detail

    try:
        raise ValueError("boom")
    except ValueError as e:
        text = format_detail(e)
    assert "ValueError" in text and "boom" in text
