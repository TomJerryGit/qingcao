# -*- coding: utf-8 -*-
"""输入路径（typing_2000）的定向剖析

复刻 tools/bench_optimization.py 的输入测量：向单行文本插入 2000 个字符，
用 cProfile 找每次插入的热点。

用法：python tools/profile_typing.py
"""

import cProfile
import os
import pstats
import sys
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

try:
    from PyQt5.QtGui import QFontDatabase  # noqa: E402

    for _p in (r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\msyh.ttc"):
        if os.path.exists(_p):
            QFontDatabase.addApplicationFont(_p)
except Exception:
    pass


def _pump(seconds=0.5):
    deadline = time.time() + seconds
    while time.time() < deadline:
        app.processEvents()
        time.sleep(0.005)


def main():
    from ui.main_window import MainWindow

    win = MainWindow()
    win.apply_startup_theme()
    _pump(0.8)

    ed = win.tabs.add_tab("bench.txt")
    proxy = ed.proxy
    proxy.set_text("x" * 100 + "\n")
    app.processEvents()

    N = 2000

    # 预热 200 次，让一次性初始化（撤销栈/样式缓存）不进剖析
    for i in range(200):
        proxy.sc.insertAt("a", 0, i)
    app.processEvents()

    prof = cProfile.Profile()
    start = time.perf_counter()
    prof.enable()
    for i in range(N):
        proxy.sc.insertAt("a", 0, i)
    prof.disable()
    elapsed = time.perf_counter() - start

    print("\n=== typing_2000 === %.4f s（%.1f µs/字符）" % (elapsed, elapsed / N * 1e6))
    for sort_key in ("cumulative", "tottime"):
        print("\n--- sorted by %s ---" % sort_key)
        pstats.Stats(prof).sort_stats(sort_key).print_stats(20)

    out = os.path.join(__import__("tempfile").gettempdir(), "qc_profile_typing.prof")
    prof.dump_stats(out)
    print("\nraw profile: %s" % out)

    try:
        win.close()
    except Exception:
        pass


if __name__ == "__main__":
    main()
