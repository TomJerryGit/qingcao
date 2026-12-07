# -*- coding: utf-8 -*-
"""LSP 安装器探测缓存（性能专项：打开大文件时 LSP 面板反复起子进程）"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    spec = importlib.util.spec_from_file_location(
        "qc_lsp_installer", os.path.join(ROOT, "core", "lsp_installer.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_server_info_caches_subprocess_probe(monkeypatch):
    mod = _load()
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)

        class R:
            returncode = 0
            stdout = "v1.0.0"
            stderr = ""

        return R()

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    inst = mod.LspInstaller()
    lang = inst.list_languages()[0]
    first = inst.get_server_info(lang)
    n_first = len(calls)
    second = inst.get_server_info(lang)
    assert len(calls) == n_first, "第二次查询不应再起子进程"
    assert first["language"] == second["language"]
    # 返回副本，改一个不影响缓存
    second["version"] = "tampered"
    assert inst.get_server_info(lang)["version"] != "tampered"


def test_clear_cache_forces_reprobe(monkeypatch):
    mod = _load()
    calls = []

    def fake_run(cmd, **kwargs):
        calls.append(cmd)

        class R:
            returncode = 0
            stdout = "v1"
            stderr = ""

        return R()

    monkeypatch.setattr(mod.subprocess, "run", fake_run)
    inst = mod.LspInstaller()
    lang = inst.list_languages()[0]
    inst.get_server_info(lang)
    n = len(calls)
    inst.clear_cache()
    inst.get_server_info(lang)
    assert len(calls) > n


def test_extension_map_never_spawns_process(monkeypatch):
    mod = _load()
    calls = []
    monkeypatch.setattr(mod.subprocess, "run", lambda *a, **k: calls.append(a))

    inst = mod.LspInstaller()
    mapping = inst.extension_map()
    assert calls == []
    assert mapping, "扩展名映射不应为空"
    assert all(isinstance(v, list) for v in mapping.values())
