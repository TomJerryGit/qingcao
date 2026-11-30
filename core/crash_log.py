# -*- coding: utf-8 -*-
"""本地崩溃日志：Python 异常 + faulthandler，便于用户导出。"""
import atexit
import faulthandler
import io
import os
import sys
import threading
import time
import traceback


_STATE = {"installed": False, "handle": None, "path": ""}


def crash_log_path() -> str:
    if _STATE["path"]:
        return _STATE["path"]
    try:
        from infrastructure.plugin_loader import app_root_dir

        root = app_root_dir()
    except Exception:
        root = os.getcwd()
    return os.path.join(root, "data", "crashes", "crash_last.log")


def _write(header: str) -> None:
    path = _STATE["path"] or crash_log_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with io.open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), header))
    except Exception:
        pass


def write_exception(exc_type, exc, tb) -> None:
    path = _STATE["path"] or crash_log_path()
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with io.open(path, "a", encoding="utf-8", newline="\n") as f:
            f.write("\n===== %s =====\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            f.write("version=%s platform=%s\n" % (
                os.environ.get("QINGCAO_VERSION", ""), sys.platform))
            traceback.print_exception(exc_type, exc, tb, file=f)
    except Exception:
        pass


def install_crash_logging(path: str = "") -> str:
    """安装 Python/线程/致命信号日志；返回日志路径。"""
    path = path or crash_log_path()
    _STATE["path"] = path
    if _STATE["installed"]:
        return path
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        handle = io.open(path, "a", encoding="utf-8", buffering=1)
        _STATE["handle"] = handle
        faulthandler.enable(file=handle, all_threads=True)
    except Exception:
        pass
    try:
        previous = sys.excepthook

        def _hook(exc_type, exc, tb):
            write_exception(exc_type, exc, tb)
            try:
                previous(exc_type, exc, tb)
            except Exception:
                pass

        sys.excepthook = _hook
    except Exception:
        pass
    try:
        previous_thread = getattr(threading, "excepthook", None)

        def _thread_hook(args):
            write_exception(args.exc_type, args.exc_value, args.exc_traceback)
            if previous_thread is not None:
                try:
                    previous_thread(args)
                except Exception:
                    pass

        threading.excepthook = _thread_hook
    except Exception:
        pass
    _STATE["installed"] = True
    _write("crash logging installed")
    return path


def export_crash_log(dest: str) -> bool:
    src = _STATE["path"] or crash_log_path()
    if not os.path.isfile(src):
        return False
    try:
        os.makedirs(os.path.dirname(dest) or ".", exist_ok=True)
        with io.open(src, "rb") as r, io.open(dest, "wb") as w:
            w.write(r.read())
        return True
    except Exception:
        return False


@atexit.register
def _close():
    try:
        if _STATE["handle"] is not None:
            _STATE["handle"].close()
    except Exception:
        pass
