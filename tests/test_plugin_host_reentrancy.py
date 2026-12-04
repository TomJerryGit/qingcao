# -*- coding: utf-8 -*-
"""子进程回调重入时的消息排队（v2.26.45 回归）

旧实现：`read_response` 在等 API 响应期间收到的 `host.callback` 被塞进
events 后丢弃，导致宿主发起的下一次回调永远等不到响应（child request
timeout）。修复后必须进队列并被主循环消费。
"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_host():
    spec = importlib.util.spec_from_file_location(
        "qc_plugin_host", os.path.join(ROOT, "core", "plugin_host.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_deferred_callback_is_not_lost():
    mod = _load_host()
    inbox = mod.DeferredInbox()
    messages = [
        {"method": "host.callback", "id": 41, "params": {"id": 7}},
        {"id": 9, "result": {"ok": True}},
    ]

    def reader():
        return messages.pop(0)

    got = inbox.read_response(reader, 9)
    assert got["id"] == 9

    queued = inbox.pop()
    assert queued is not None
    assert queued.get("method") == "host.callback"
    assert queued.get("id") == 41
    assert inbox.pop() is None


def test_matching_response_returns_immediately():
    mod = _load_host()
    inbox = mod.DeferredInbox()
    assert inbox.read_response(lambda: {"id": 3, "result": 1}, 3)["result"] == 1
    assert inbox.pop() is None
