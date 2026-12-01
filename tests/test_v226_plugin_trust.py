# -*- coding: utf-8 -*-
"""Lite 默认不加载第三方插件"""


def test_third_party_policy(monkeypatch):
    import importlib

    from core import feature_policy as fp

    monkeypatch.delenv("QINGCAO_LITE", raising=False)
    importlib.reload(fp)
    assert fp.allow_third_party_plugins() is False
    monkeypatch.setenv("QINGCAO_LITE", "0")
    importlib.reload(fp)
    assert fp.allow_third_party_plugins() is True
