# -*- coding: utf-8 -*-
# ruff: noqa: F401, F403, F405
"""会话自动保存 worker（v2.24 从 session.py 拆出）。"""
import threading

from app.session_common import *  # noqa: F401,F403,F405


class SessionAutosaveWorker(QObject):
    """
    会话自动保存工作器。

    修复（审计 4-8）：原来 `save_async()` 只是 `QTimer.singleShot(0, ...)`，
    **仍在 GUI 线程**执行，和它"独立线程"的文档说明不符 —— 大会话
    自动保存照样卡界面，依赖其异步性的调用方也会误判。

    现在拆成两半：
      * GUI 线程：只收集会话数据（要读 QWidget 状态，不能跨线程）；
      * 工作线程：原子写盘 + 更新状态，然后把结果通过信号发回来。
    """

    saved = pyqtSignal(bool)
    error = pyqtSignal(str)

    def __init__(self, session_manager: "SessionManager", parent=None):
        super().__init__(parent)
        self.session_manager = session_manager
        self._thread = None

    def is_running(self) -> bool:
        """上一次异步保存是否仍在进行"""
        return self._thread is not None and self._thread.is_alive()

    def save_async(self, tab_widget, main_window):
        """异步保存（需在 GUI 线程调用）"""
        if self.is_running():
            # 上一轮还没写完：跳过本轮，避免多线程同时写同一个会话文件
            return
        try:
            data = self.session_manager._collect_for_save(tab_widget, main_window)
        except Exception as e:
            self.error.emit(str(e))
            return

        self._thread = threading.Thread(
            target=self._write_in_thread, args=(data,), daemon=True
        )
        self._thread.start()

    def _write_in_thread(self, data):
        try:
            ok = bool(self.session_manager._commit(data))
        except Exception as e:
            self.error.emit(str(e))
            return
        self.saved.emit(ok)


# ============================================================
# 模块测试
# ============================================================
if __name__ == "__main__":
    import sys
    import tempfile

    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QApplication, QMainWindow, QTabWidget

    app = QApplication(sys.argv)

    # 使用临时目录避免污染
    tmp_dir = tempfile.mkdtemp(prefix="qingcao_session_test_")
    session_path = os.path.join(tmp_dir, "session.json")

    print("=" * 60)
    print("SessionManager 测试")
    print("=" * 60)

    manager = SessionManager(filepath=session_path)

    # ========================================================
    # 模拟数据
    # ========================================================
    class FakeEditor:
        def __init__(self, proxy=None):
            self.proxy = proxy

    class FakeProxy:
        def __init__(self, path):
            self.prov = type('P', (), {
                'filepath': path,
                'enc': 'utf-8',
                'document': None,
            })()
            self.document = type('D', (), {
                'filepath': path,
                'encoding': 'utf-8',
            })()
            self.is_modified = False
            self.sc = None

        def get_current_pos(self):
            return 0

    class FakeTabWidget:
        def __init__(self):
            self._tabs = []
            self._current = -1

        def count(self):
            return len(self._tabs)

        def widget(self, i):
            return self._tabs[i]

        def tabText(self, i):
            return f"Tab {i}"

        def currentIndex(self):
            return self._current

        def setCurrentIndex(self, i):
            self._current = i

        def add(self, editor):
            self._tabs.append(editor)

    # ========================================================
    # 测试 1：基本保存/加载
    # ========================================================
    print()
    print("=== 测试 1：保存与加载 ===")

    fake_tabs = FakeTabWidget()
    for path in ["/tmp/a.py", "/tmp/b.py"]:
        fake_tabs.add(FakeEditor(FakeProxy(path)))

    ok = manager.save(fake_tabs)
    print(f"保存结果: {ok}")
    print(f"会话文件存在: {os.path.exists(session_path)}")

    data = manager.load()
    print(f"加载的文件数: {len(data.get('files', []))}")
    print(f"活动标签: {data.get('active_tab')}")

    # ========================================================
    # 测试 2：会话信息
    # ========================================================
    print()
    print("=== 测试 2：会话信息 ===")
    info = manager.get_session_info()
    for k, v in info.items():
        print(f"  {k}: {v}")

    # ========================================================
    # 测试 3：自动备份
    # ========================================================
    print()
    print("=== 测试 3：自动备份 ===")

    # 标记第一个文件为已修改
    fake_tabs.widget(0).proxy.is_modified = True

    count = manager.save_autosave(fake_tabs)
    print(f"自动备份文件数: {count}")
    print(f"备份目录存在: {os.path.isdir(manager.autosave_dir)}")

    # 列出备份
    print()
    print(manager.dump_autosave())

    # ========================================================
    # 测试 4：崩溃恢复检查（不弹对话框）
    # ========================================================
    print()
    print("=== 测试 4：崩溃恢复检查 ===")
    # 用 None 作为 parent 不会弹框（因为没有 QMainWindow）
    print("(跳过实际恢复，仅验证检测逻辑)")

    # 手动检查是否有备份
    backup_exists = os.path.isdir(manager.autosave_dir)
    print(f"检测到备份: {backup_exists}")

    # ========================================================
    # 测试 5：清理
    # ========================================================
    print()
    print("=== 测试 5：清理自动备份 ===")
    manager.clear_autosave()
    print(f"清理后目录存在: {os.path.isdir(manager.autosave_dir)}")

    # ========================================================
    # 测试 6：旧版 API
    # ========================================================
    print()
    print("=== 测试 6：旧版 API ===")
    old_backup_dir = os.path.join(tmp_dir, "autosave_test")
    ok = manager.save_backup(fake_tabs, backup_dir=old_backup_dir)
    print(f"旧版备份: {ok}")
    detected = SessionManager.check_crash_recovery(tmp_dir)
    print(f"检测到备份: {detected}")

    # ========================================================
    # 测试 7：备份列表
    # ========================================================
    print()
    print("=== 测试 7：备份列表 ===")
    backups = manager.list_backups()
    print(f"备份数量: {len(backups)}")

    # ========================================================
    # 测试 8：导出/导入
    # ========================================================
    print()
    print("=== 测试 8：导出/导入 ===")
    export_path = os.path.join(tmp_dir, "exported.json")
    print(f"导出: {manager.export_session(export_path)}")
    print(f"导入: {manager.import_session(export_path)}")

    # ========================================================
    # 打印完整会话
    # ========================================================
    print()
    print("=== 会话内容 ===")
    print(manager.dump())

    # 清理测试目录
    shutil.rmtree(tmp_dir, ignore_errors=True)

    print()
    print("=" * 60)
    print("测试完成")
    print("=" * 60)
    print(repr(manager))
