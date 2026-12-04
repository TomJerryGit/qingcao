# -*- coding: utf-8 -*-
"""AI 结果里的外部链接只允许 http/https（v2.26.45 · 审计 V-1）"""

from PyQt5.QtCore import QUrl


def test_external_link_scheme_matrix():
    from plugins.ai_assistant.ai_result_dialog import external_link_allowed

    assert external_link_allowed("https://example.com/doc")
    assert external_link_allowed("http://127.0.0.1:11434/api")
    for bad in (
        "file:///C:/Windows/win.ini",
        "file://server/share/x",
        "smb://host/share",
        "ms-msdt:/id",
        "javascript:alert(1)",
        "data:text/html,<script>",
        "",
        "not a url",
    ):
        assert not external_link_allowed(bad), bad


def test_dialog_blocks_non_http_and_opens_http(qapp, monkeypatch):
    from PyQt5.QtGui import QDesktopServices

    import plugins.ai_assistant.ai_result_dialog as mod

    opened = []
    monkeypatch.setattr(QDesktopServices, "openUrl", lambda url: opened.append(url.toString()))

    dlg = mod.AIResultDialog("链接安全测试", None)
    assert dlg.browser.openExternalLinks() is False

    dlg._on_external_link(QUrl("file:///C:/Windows/win.ini"))
    assert opened == []
    assert "拦截" in dlg.status_label.text()

    dlg._on_external_link(QUrl("https://example.com/ok"))
    assert opened == ["https://example.com/ok"]
    dlg.deleteLater()
