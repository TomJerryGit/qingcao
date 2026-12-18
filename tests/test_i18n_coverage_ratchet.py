# -*- coding: utf-8 -*-
"""i18n 真实覆盖率底线（整库模板 / 重点 UI，只升不降）的回归测试。"""

import importlib.util
import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
COVERAGE = os.path.join(ROOT, "tools", "i18n_coverage.py")
BASELINE = os.path.join(ROOT, "tools", "i18n_baseline.json")
LANGS = ("en_US", "zh_TW", "ja_JP", "ko_KR")


def _load():
    spec = importlib.util.spec_from_file_location("qc_i18n_ratchet", COVERAGE)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _run(monkeypatch, mod, *args):
    monkeypatch.setattr(mod, "menu_runtime_coverage", lambda: (158, 151, 95.6))
    old = sys.argv
    sys.argv = ["i18n_coverage.py"] + list(args)
    try:
        return mod.main()
    finally:
        sys.argv = old


def test_baseline_has_real_thresholds_for_all_languages():
    with open(BASELINE, encoding="utf-8") as f:
        baseline = json.load(f)
    for lang in LANGS:
        entry = baseline[lang]
        assert isinstance(entry.get("min_template"), (int, float))
        assert isinstance(entry.get("min_ui"), (int, float))
        assert 0 < entry["min_template"] <= 100
        assert 0 < entry["min_ui"] <= 100


def test_check_passes_at_baseline_for_all_languages(monkeypatch):
    mod = _load()
    for lang in LANGS:
        args = ["--check", "--min-corpus", "100"]
        if lang != "en_US":
            args += ["--lang", lang]
        assert _run(monkeypatch, mod, *args) == 0, lang


def test_check_fails_when_real_ratio_below_floor(monkeypatch):
    mod = _load()
    # en_US 当前约 14.07% / 41.33%：把任意一项抬到 99 都必须失败。
    assert _run(monkeypatch, mod, "--check", "--min-template", "99") == 1
    assert _run(monkeypatch, mod, "--check", "--min-ui", "99") == 1


def test_check_requires_baseline_entry(monkeypatch, tmp_path):
    mod = _load()
    empty = tmp_path / "empty_baseline.json"
    empty.write_text("{}", encoding="utf-8")
    assert _run(monkeypatch, mod, "--check", "--min-corpus", "0", "--baseline", str(empty)) == 1
