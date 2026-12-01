# -*- coding: utf-8 -*-
"""会话异步保存必须真的在工作线程写盘（审计 4-8）"""

import json
import os
import time


class _FakeDoc:
    def __init__(self, path):
        self.filepath = path
        self.encoding = "utf-8"


class _FakeProxy:
    def __init__(self, path):
        self.document = _FakeDoc(path)
        self.is_modified = False
        self.sc = None

    def get_current_pos(self):
        return 0


class _FakeEditor:
    def __init__(self, path):
        self.proxy = _FakeProxy(path)


class _FakeTabs:
    def __init__(self, paths):
        self._tabs = [_FakeEditor(p) for p in paths]
        self._current = 0

    def count(self):
        return len(self._tabs)

    def widget(self, i):
        return self._tabs[i]

    def tabText(self, i):
        return os.path.basename(self._tabs[i].proxy.document.filepath)

    def currentIndex(self):
        return self._current


def test_save_async_writes_from_worker_thread(qapp, tmp_path):
    from app.session import SessionAutosaveWorker, SessionManager

    session_file = tmp_path / "session.json"
    manager = SessionManager(filepath=str(session_file))
    worker = SessionAutosaveWorker(manager)

    results = []
    errors = []
    worker.saved.connect(lambda ok: results.append(ok))
    worker.error.connect(lambda msg: errors.append(msg))

    tabs = _FakeTabs(["/tmp/a.py", "/tmp/b.py"])
    worker.save_async(tabs, None)

    deadline = time.time() + 5
    while time.time() < deadline and not results and not errors:
        qapp.processEvents()
        time.sleep(0.02)

    assert not errors, errors
    assert results == [True], "异步保存应通过 saved 信号回报成功"

    data = json.loads(session_file.read_text(encoding="utf-8"))
    assert len(data.get("files", [])) == 2
    assert data.get("saved_at")


def test_save_async_skips_when_previous_write_still_running(qapp, tmp_path, monkeypatch):
    """上一轮未写完时跳过本轮，避免两个线程同时写同一会话文件"""
    from app.session import SessionAutosaveWorker, SessionManager

    manager = SessionManager(filepath=str(tmp_path / "session.json"))
    worker = SessionAutosaveWorker(manager)

    class _Alive:
        def is_alive(self):
            return True

    worker._thread = _Alive()
    results = []
    worker.saved.connect(lambda ok: results.append(ok))
    worker.save_async(_FakeTabs(["/tmp/a.py"]), None)

    assert worker.is_running() is True
    assert results == [], "上一次写盘未结束时应直接跳过"
