# -*- coding: utf-8 -*-
"""v2.25 沙箱 B1.5：隔离插件接到窗口菜单/状态栏"""

import threading
import time

from PyQt5.QtCore import QObject, QThread, pyqtSignal
from PyQt5.QtWidgets import QApplication, QMainWindow, QMessageBox


def _pump(qapp, cond, timeout=20):
    deadline = time.time() + timeout
    while time.time() < deadline:
        qapp.processEvents()
        time.sleep(0.05)
        if cond():
            return True
    return False


def test_window_host_api_menu_status(tmp_path, monkeypatch, qapp):
    from core.plugin_supervisor import PluginProcess
    from ui.isolated_plugins import WindowHostAPI

    d = tmp_path / "ui_plugin"
    d.mkdir()
    (d / "plugin.json").write_text(
        '{"name": "ui_plugin", "version": "1.0.0", "permissions": ["dialog"]}', encoding="utf-8"
    )
    (d / "__init__.py").write_text(
        """
class Plugin:
    def on_activate(self):
        self.api.add_menu("工具/隔离测试/运行", self.run)
        self.api.add_status_item("隔离就绪")
    def run(self):
        self.api.show_message("隔离", "callback-ok")
    def on_deactivate(self):
        pass
""",
        encoding="utf-8",
    )
    win = QMainWindow()
    api = WindowHostAPI(win)
    proc = PluginProcess(str(d), api, timeout=15)
    api.host = proc
    captured = {}
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: captured.setdefault("msg", a))
    try:
        proc.start()
        assert _pump(qapp, lambda: bool(api.menus) and bool(api.status_items))
        texts = [a.text() for a in win.menuBar().actions()]
        assert any(t.replace("&", "") == "工具" for t in texts)
        menu = next(
            a.menu() for a in win.menuBar().actions() if a.text().replace("&", "") == "工具"
        )
        sub = next(a.menu() for a in menu.actions() if a.text().replace("&", "") == "隔离测试")
        action = next(a for a in sub.actions() if a.text() == "运行")
        action.trigger()
        assert _pump(qapp, lambda: bool(captured.get("msg")))
        assert "callback-ok" in str(captured.get("msg"))
        assert api.status_items
    finally:
        proc.stop()
        for _ in range(5):
            qapp.processEvents()
        win.close()


def test_demo_isolated_with_window_host(qapp, monkeypatch):
    """真实 demo 插件经 PluginProcess + QMainWindow 宿主菜单/状态栏。"""
    from app.plugin_isolation import isolated_plugin_names
    from ui.isolated_plugins import IsolatedPluginHost

    monkeypatch.setenv("QINGCAO_PLUGIN_ISOLATION", "demo")
    assert "demo" in isolated_plugin_names()

    win = QMainWindow()
    host = IsolatedPluginHost(win)
    captured = {}
    monkeypatch.setattr(QMessageBox, "information", lambda *a, **k: captured.setdefault("msg", a))
    try:
        host.start({"demo"})
        assert "demo" in host.runtimes
        assert _pump(qapp, lambda: bool(host.api.menus) and bool(host.api.status_items)), (
            "demo 菜单/状态项未注册"
        )
        for cid in host.api.menus:
            host.invoke(cid)
            break
        assert _pump(qapp, lambda: bool(captured.get("msg"))), "demo 回调未执行"
    finally:
        host.stop_all()
        for _ in range(5):
            qapp.processEvents()
        win.close()


def test_manager_excludes_isolated_plugins():
    src = open("app/plugin_manager.py", encoding="utf-8").read()
    assert "isolated_plugin_names" in src


def test_wordcount_remote_panel(qapp, monkeypatch):
    from ui.isolated_plugins import IsolatedPluginHost

    monkeypatch.setenv("QINGCAO_PLUGIN_ISOLATION", "demo")
    win = QMainWindow()
    host = IsolatedPluginHost(win)
    try:
        host.start({"wordcount"})
        assert "wordcount" in host.runtimes
        assert _pump(qapp, lambda: bool(host.api.remote_panels)), "远程面板未注册"
        pid, rec = next(iter(host.api.remote_panels.items()))
        assert rec["dock"].windowTitle() == "字数统计"
        # 菜单回调：显示面板
        for cid in host.api.menus:
            host.invoke(cid)
            break
        assert _pump(qapp, lambda: not rec["dock"].isHidden())
        # 等定时刷新（1s）填充统计值
        assert _pump(qapp, lambda: any(lbl.text() != "-" for lbl in rec["values"].values()))
    finally:
        host.stop_all()
        for _ in range(5):
            qapp.processEvents()
        win.close()


def test_todo_markdown_remote_panels(qapp, monkeypatch):
    from ui.isolated_plugins import IsolatedPluginHost

    monkeypatch.setenv("QINGCAO_PLUGIN_ISOLATION", "demo")
    for name in ("todo_panel", "markdown_preview", "logtail"):
        win = QMainWindow()
        host = IsolatedPluginHost(win)
        try:
            host.start({name})
            assert name in host.runtimes, name + " 未隔离激活"
            assert _pump(qapp, lambda: bool(host.api.menus)), name + " 无菜单"
            for cid in host.api.menus:
                host.invoke(cid)
                break
            assert _pump(qapp, lambda: bool(host.api.remote_panels)), name + " 未注册远程面板"
        finally:
            host.stop_all()
            win.close()


# ---------------------------------------------------------------------------
# 并发回归（4-1 不阻塞 GUI / 4-2 reader 线程不碰 QWidget）
# ---------------------------------------------------------------------------
class _FakeTabs(QObject):
    currentChanged = pyqtSignal()

    def __init__(self):
        super().__init__()
        self.offthread_access = False

    def currentWidget(self):
        app = QApplication.instance()
        if app is not None and QThread.currentThread() is not app.thread():
            self.offthread_access = True
        return None


class _FakeWindow(QObject):
    def __init__(self):
        super().__init__()
        self.tabs = _FakeTabs()


def test_get_current_filepath_does_not_touch_widgets_from_worker(qapp):
    """子进程 reader 线程调用时不得访问 QTabWidget（4-2 回归）"""
    from ui.isolated_plugins import WindowHostAPI

    win = _FakeWindow()
    api = WindowHostAPI(win)

    done = threading.Event()

    def _worker():
        api.get_current_filepath()
        done.set()

    threading.Thread(target=_worker, daemon=True).start()
    assert done.wait(2.0), "worker 线程未返回"
    assert win.tabs.offthread_access is False, "worker 线程访问了 QWidget"


def test_menu_invoke_does_not_block_gui_thread(qapp):
    """菜单回调等待子进程时不得冻结 GUI 线程（4-1 回归）"""
    from ui.isolated_plugins import WindowHostAPI

    class _SlowHost:
        def __init__(self):
            self.called = threading.Event()

        def invoke_callback(self, callback_id, *args):
            time.sleep(0.3)
            self.called.set()
            return "ok"

    api = WindowHostAPI(_FakeWindow(), host=_SlowHost())
    started = time.time()
    api.invoke(1)
    elapsed = time.time() - started

    assert elapsed < 0.1, "GUI 线程被阻塞了 %.2fs" % elapsed
    assert api.host.called.wait(3.0), "回调没有被执行"


def test_stop_all_sets_stopping_guard(qapp):
    """审计 Y-1：停止后远程面板定时器回调应直接返回，避免访问销毁中的控件。"""
    from ui.isolated_plugins import IsolatedPluginHost

    win = QMainWindow()
    host = IsolatedPluginHost(win)
    assert host._stopping is False

    class _Timer:
        def __init__(self):
            self.stopped = False

        def stop(self):
            self.stopped = True

    timer = _Timer()
    host.api.remote_panels["p1"] = {"timer": timer}
    host.stop_all()
    assert host._stopping is True
    assert timer.stopped is True
    assert host.api.remote_panels == {}
    win.close()
