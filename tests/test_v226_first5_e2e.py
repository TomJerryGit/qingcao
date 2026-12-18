# -*- coding: utf-8 -*-
"""首次启动 5 分钟流程 E2E（向导 → 示例 → 状态提示）"""

import os
import time


def test_first_run_to_sample(qapp, monkeypatch, tmp_path):
    monkeypatch.setenv("QINGCAO_SAMPLES_DIR", str(tmp_path))
    from ui.first_run_wizard import FirstRunWizard, apply_wizard_selections
    from ui.main_window import MainWindow

    w = MainWindow()
    wizard = FirstRunWizard(w)
    try:
        t0 = time.time()
        assert wizard.sample_page.kind.currentData() == "python"
        path = apply_wizard_selections(w, wizard)
        elapsed = time.time() - t0
        assert path and os.path.isfile(path)
        assert path.endswith("sample.py")
        assert w.tabs.count() >= 1
        text = w.status_bar.currentMessage() if hasattr(w.status_bar, "currentMessage") else ""
        assert "5 分钟" in text or "F5" in text
        assert elapsed < 60
    finally:
        wizard.close()
        w.close()
