# -*- coding: utf-8 -*-
"""`tools/push_release.py` 的纯逻辑（v2.26.46 之后的一键推送工具）"""

import importlib.util
import os

import pytest


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    spec = importlib.util.spec_from_file_location(
        "qc_push_release", os.path.join(ROOT, "tools", "push_release.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_read_version_matches_version_file():
    mod = _load()
    expected = open(os.path.join(ROOT, "VERSION"), encoding="utf-8").read().strip()
    assert mod.read_version() == expected


@pytest.mark.parametrize(
    "url, expected",
    [
        ("git@github.com:TomJerryGit/qingcao.git", "TomJerryGit/qingcao"),
        ("https://github.com/TomJerryGit/qingcao.git", "TomJerryGit/qingcao"),
        ("https://github.com/TomJerryGit/qingcao", "TomJerryGit/qingcao"),
    ],
)
def test_repo_slug_parses_common_urls(monkeypatch, url, expected):
    mod = _load()

    class _Proc:
        stdout = url + "\n"
        returncode = 0

    monkeypatch.setattr(mod, "git", lambda *a, **k: _Proc())
    assert mod.repo_slug() == expected


def test_validate_tag_aborts_when_remote_tag_exists(monkeypatch):
    mod = _load()
    monkeypatch.setattr(mod, "tag_sha", lambda tag, remote=False: "abc1234" if remote else "")
    with pytest.raises(mod.CmdError):
        mod.validate_tag_request("v9.9.9", move=False)
    # 允许移动时不报错
    mod.validate_tag_request("v9.9.9", move=True)


def test_validate_tag_allows_new_tag(monkeypatch):
    mod = _load()
    monkeypatch.setattr(mod, "tag_sha", lambda tag, remote=False: "")
    mod.validate_tag_request("v9.9.9", move=False)
