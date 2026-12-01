# -*- coding: utf-8 -*-
"""崩溃日志写入/导出"""

import os


def test_crash_log_write_and_export(tmp_path):
    from core.crash_log import export_crash_log, install_crash_logging, write_exception

    path = tmp_path / "crash.log"
    install_crash_logging(str(path))
    try:
        raise ValueError("boom")
    except ValueError:
        import sys

        write_exception(*sys.exc_info())
    assert path.exists()
    text = path.read_text(encoding="utf-8")
    assert "ValueError" in text and "boom" in text
    dest = tmp_path / "exported.log"
    assert export_crash_log(str(dest)) is True
    assert "boom" in dest.read_text(encoding="utf-8")
