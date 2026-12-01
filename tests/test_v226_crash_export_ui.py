# -*- coding: utf-8 -*-
"""崩溃日志导出入口"""


def test_crash_export_action(qapp, tmp_path):
    from PyQt5.QtWidgets import QAction, QFileDialog, QMessageBox

    import core.crash_log as crash_log
    from ui.main_window import MainWindow

    src = tmp_path / "crash_last.log"
    src.write_text("boom", encoding="utf-8")
    dest = tmp_path / "exported.log"
    crash_log.crash_log_path = lambda: str(src)

    w = MainWindow()
    try:
        actions = [a.text() for a in w.findChildren(QAction)]
        assert any("导出崩溃日志" in t for t in actions), actions[:20]
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: (str(dest), ""))
        QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
        w._export_crash_log()
        assert dest.exists() and "boom" in dest.read_text(encoding="utf-8")
    finally:
        w.close()
