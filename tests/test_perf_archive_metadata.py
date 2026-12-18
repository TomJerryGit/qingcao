# -*- coding: utf-8 -*-
"""2026-12-18：性能数据带版本/提交元数据并可写入历史留档。"""

import importlib.util
import json
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "perf_trend_report.py")


def _load():
    spec = importlib.util.spec_from_file_location("qc_perf_meta", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_record_propagates_version_commit_timestamp(tmp_path, monkeypatch):
    mod = _load()
    latest = tmp_path / "latest.json"
    latest.write_text(
        json.dumps(
            {
                "version": "9.9.9",
                "commit": "abc123",
                "timestamp": "2026-12-18T10:00:00+08:00",
                "results": {"open_1mb": 0.1},
            }
        ),
        encoding="utf-8",
    )
    hist = tmp_path / "history.jsonl"
    monkeypatch.setenv("QINGCAO_PERF_HISTORY", str(hist))
    ok, msg = mod.record(str(latest))
    assert ok, msg
    rows = mod.load_history()
    assert rows[0]["version"] == "9.9.9"
    assert rows[0]["commit"] == "abc123"
    assert rows[0]["ts"] == "2026-12-18T10:00:00+08:00"
    assert rows[0]["results"] == {"open_1mb": 0.1}


def test_bench_output_contains_metadata_fields():
    src = open(os.path.join(ROOT, "tools", "bench_optimization.py"), encoding="utf-8").read()
    assert "def _collect_meta(" in src
    for field in ('"version": version', '"commit": commit', '"timestamp":', '"platform":'):
        assert field in src, field
    assert 'payload["results"] = RESULTS' in src
