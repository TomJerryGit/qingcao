# -*- coding: utf-8 -*-
"""Lite 默认只开目录树"""


def test_lite_default_panels(qapp, monkeypatch):
    monkeypatch.delenv("QINGCAO_LITE", raising=False)
    from ui.main_window import MainWindow

    w = MainWindow()
    try:
        assert w._default_panels_for_screen() == ("dir_tree",)
    finally:
        w.close()
