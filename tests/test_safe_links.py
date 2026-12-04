# -*- coding: utf-8 -*-
"""外链协议白名单（v2.26.46 规划项 · 审计 V-6）

覆盖：核心 helper、AI 插件封装、三处第三方内容浏览器改造。
"""

import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(rel):
    with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
        return f.read()


def test_scheme_matrix():
    from core.safe_links import is_external_url_allowed

    assert is_external_url_allowed("https://example.com/a")
    assert is_external_url_allowed("http://127.0.0.1:11434/x")
    for bad in (
        "file:///C:/Windows/win.ini",
        "file://server/share",
        "smb://host/share",
        "ms-msdt:/id",
        "javascript:alert(1)",
        "data:text/html,<script>",
        "mailto:a@b.c",
        "https://",
        "",
        None,
    ):
        assert not is_external_url_allowed(bad), bad


def test_ai_plugin_uses_shared_rule():
    from plugins.ai_assistant.ai_links import external_link_allowed

    assert external_link_allowed("https://example.com")
    assert not external_link_allowed("file:///C:/Windows/win.ini")


def test_untrusted_browsers_block_external_links():
    """三处展示第三方内容的浏览器必须关闭直接外链。"""
    for rel in (
        "ui/plugins_panel.py",
        "ui/plugin_detail.py",
        "plugins/markdown_preview/__init__.py",
    ):
        text = _read(rel)
        assert "setOpenExternalLinks(False)" in text, rel
        assert "open_external_url" in text, rel
