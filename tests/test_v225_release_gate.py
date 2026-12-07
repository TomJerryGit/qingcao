# -*- coding: utf-8 -*-
"""v2.25 CI：发布前置门禁"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    spec = importlib.util.spec_from_file_location(
        "qc_release_gate", os.path.join(ROOT, "tools", "ci_release_gate.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_evaluate_states():
    mod = _load()
    assert mod.evaluate(None)[0] is None
    assert mod.evaluate({"status": "queued"})[0] is None
    assert mod.evaluate({"status": "completed", "conclusion": "success"})[0] is True
    ok, state, _ = mod.evaluate({"status": "completed", "conclusion": "failure"})
    assert ok is False and state == "failure"


def test_wait_all_uses_latest(monkeypatch):
    mod = _load()
    runs = {
        "test.yml": {"status": "completed", "conclusion": "success", "id": 1},
        "security.yml": {"status": "completed", "conclusion": "success", "id": 2},
        "lint.yml": {"status": "completed", "conclusion": "failure", "id": 3},
    }
    monkeypatch.setattr(mod, "workflow_latest", lambda repo, wf, sha, token=None: runs[wf])
    assert mod.wait_all("o/r", "sha", None, 1, 0, tuple(runs)) is False
    runs["lint.yml"] = {"status": "completed", "conclusion": "success", "id": 4}
    assert mod.wait_all("o/r", "sha", None, 1, 0, tuple(runs)) is True


def test_release_workflow_is_self_contained():
    text = open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8").read()
    assert "ci_release_gate.py" not in text
    assert "needs: gates" not in text
    assert "Run tests" in text
    assert "release_verify.py" in text


def test_release_workflow_cleans_stale_generated_files():
    """审计 W-1：自托管 runner 的 reset --hard 不清 gitignored 生成物。

    旧 installer_version.iss 会让版本校验误判；旧 ZIP 会被 ensure_package 复用。
    """
    text = open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8").read()
    assert "installer_version.iss" in text
    assert "generate_version_iss" in text
    assert "QingCaoEditor-v*-windows.zip*" in text
    assert "QingCaoEditor_Setup_v*.exe" in text


def test_release_publish_has_timeout_and_unbuffered_log():
    """审计 Z-1：发布步骤必须有硬超时，且输出不缓冲（否则卡住时无日志可看）。"""
    text = open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8").read()
    assert "WaitForExit(900000)" in text
    assert "PYTHONUNBUFFERED" in text
    assert "-u" in text
    # Z-5：发布成功后步骤必须显式 exit 0（避免 $LASTEXITCODE 继承导致假失败）
    assert "RELEASE_OK" in text
    assert "exit 0" in text


def test_release_job_timeout_is_bounded():
    """审计 Z-2：job 超时不能是两小时（卡住太久），应 ≤60 分钟。"""
    text = open(os.path.join(ROOT, ".github", "workflows", "release.yml"), encoding="utf-8").read()
    import re

    m = re.search(r"timeout-minutes:\s*(\d+)", text)
    assert m, "未设置 timeout-minutes"
    assert int(m.group(1)) <= 60


def test_fallback_alternative_success(monkeypatch):
    mod = _load()
    runs = {
        "test.yml": {"status": "completed", "conclusion": "failure", "id": 1},
        "security.yml": {"status": "completed", "conclusion": "success", "id": 2},
        "lint.yml": {"status": "completed", "conclusion": "success", "id": 3},
        "test-fallback.yml": {"status": "completed", "conclusion": "success", "id": 4},
    }

    def fake_latest(repo, wf, sha, token=None):
        return runs.get(wf)

    monkeypatch.setattr(mod, "workflow_latest", fake_latest)
    assert (
        mod.wait_all(
            "o/r", "sha", None, 1, 0, ("test.yml", "security.yml", "lint.yml"), "test-fallback.yml"
        )
        is True
    )


def test_api_error_does_not_crash(monkeypatch):
    mod = _load()

    def boom(repo, wf, sha, token=None):
        raise RuntimeError("rate limited")

    monkeypatch.setattr(mod, "workflow_latest", boom)
    # 不应抛异常；等待窗口为 0 时返回 False
    assert (
        mod.wait_all(
            "o/r", "sha", None, 0, 0, ("test.yml", "security.yml", "lint.yml"), "test-fallback.yml"
        )
        is False
    )


def test_fallback_failure_waits_for_timeout(monkeypatch):
    mod = _load()
    runs = {
        "test.yml": None,
        "security.yml": {"status": "completed", "conclusion": "success", "id": 2},
        "lint.yml": {"status": "completed", "conclusion": "success", "id": 3},
        "test-fallback.yml": {"status": "completed", "conclusion": "failure", "id": 4},
    }
    monkeypatch.setattr(mod, "workflow_latest", lambda repo, wf, sha, token=None: runs.get(wf))
    assert (
        mod.wait_all(
            "o/r", "sha", None, 0, 0, ("test.yml", "security.yml", "lint.yml"), "test-fallback.yml"
        )
        is False
    )
