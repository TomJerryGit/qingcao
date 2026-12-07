# -*- coding: utf-8 -*-
"""大文件打开路径的定向剖析（性能专项）

复刻 tools/bench_optimization.py 的窗口与打开流程，但只测「打开文件」，
用 cProfile 找出 10 MB 文本 / 2 MB Python 的耗时热点。

用法：
    python tools/profile_open.py            # 两种用例
    python tools/profile_open.py --only 10mb
"""

import argparse
import cProfile
import io
import os
import pstats
import sys
import tempfile
import time


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)
sys.path.insert(0, ROOT)
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication, QMessageBox  # noqa: E402


app = QApplication.instance() or QApplication([])
QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.Yes)
QMessageBox.warning = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.information = staticmethod(lambda *a, **k: QMessageBox.Ok)
QMessageBox.critical = staticmethod(lambda *a, **k: QMessageBox.Ok)


def _make_window():
    from ui.main_window import MainWindow

    win = MainWindow()
    win.apply_startup_theme()
    app.processEvents()
    return win


def _pump(predicate, timeout=60.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        app.processEvents()
        if predicate():
            return True
        time.sleep(0.005)
    return predicate()


def _open_and_wait(win, path, expect_lines):
    """与 bench_optimization 相同的等待语义：等 _load_cursor 追上 _load_total。"""
    pr = win.tabs.open_file(path)
    widget = win.tabs.widget(0)
    proxy = getattr(widget, "proxy", None) if widget is not None else None
    total = getattr(proxy, "_load_total", 0) if proxy is not None else 0

    def done():
        cur = getattr(proxy, "_load_cursor", 0)
        return not total or cur >= total

    _pump(done, 180)
    print(
        "[wait] total=%s cursor=%s lines=%s"
        % (
            getattr(proxy, "_load_total", "?"),
            getattr(proxy, "_load_cursor", "?"),
            pr.sc.lines() if pr is not None and pr.sc is not None else "?",
        )
    )
    return pr


def _profile(win, path, expect_lines, label):
    prof = cProfile.Profile()
    start = time.perf_counter()
    prof.enable()
    pr = _open_and_wait(win, path, expect_lines)
    prof.disable()
    elapsed = time.perf_counter() - start
    lines = pr.sc.lines() if pr is not None and pr.sc is not None else -1
    print("\n=== %s === %.3f s, lines=%s (expect %s)" % (label, elapsed, lines, expect_lines))
    for sort_key in ("cumulative", "tottime"):
        print("\n--- sorted by %s ---" % sort_key)
        pstats.Stats(prof).sort_stats(sort_key).print_stats(22)
    out = os.path.join(tempfile.gettempdir(), "qc_profile_%s.prof" % label)
    prof.dump_stats(out)
    print("\nraw profile: %s" % out)
    return elapsed


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", choices=["10mb", "py2mb", "1mb"], default="")
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="qc_prof_")
    try:
        big = os.path.join(tmp, "big.txt")
        with open(big, "wb") as f:
            f.write(b"hello world 12345\n" * 580_000)
        big_py = os.path.join(tmp, "big.py")
        with open(big_py, "wb") as f:
            for i in range(60_000):
                f.write(("def f_%d(x):\n    return x + %d  # comment\n\n" % (i, i)).encode())
        mid = os.path.join(tmp, "mid.txt")
        with open(mid, "wb") as f:
            f.write(b"hello world 12345\n" * 55_000)

        win = _make_window()
        try:
            # 预热：让首轮插件加载 / 面板创建 / 会话恢复的一次性成本不计入测量
            warm = os.path.join(tmp, "warm.txt")
            with open(warm, "wb") as f:
                f.write(b"hello world 12345\n" * 10)
            _open_and_wait(win, warm, 11)
            while win.tabs.count():
                win.tabs.close_tab(0)
            app.processEvents()

            cases = [("10mb", big, 580_001), ("py2mb", big_py, 240_001), ("1mb", mid, 55_001)]
            for name, path, expect in cases:
                if args.only and args.only != name:
                    continue
                while win.tabs.count():
                    win.tabs.close_tab(0)
                app.processEvents()
                _profile(win, path, expect, name)
        finally:
            try:
                win.close()
            except Exception:
                pass
    finally:
        import shutil

        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
