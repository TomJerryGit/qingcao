# -*- coding: utf-8 -*-
"""更新检查同意（2-2）、子进程窗口补丁（2-8）、仓库卫生（5-6）"""

import importlib.util
import os
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_tool(rel, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, rel))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ------------------------------------------------------------
# 2-2 更新检查必须显式同意
# ------------------------------------------------------------
class _Prefs:
    def __init__(self, data=None):
        self.data = dict(data or {})

    def get(self, key, default=None):
        return self.data.get(key, default)

    def set(self, key, value):
        self.data[key] = value


def test_update_preference_asks_once_and_remembers_yes():
    from core.updater import resolve_update_preference

    prefs = _Prefs()
    calls = []

    def ask():
        calls.append(True)
        return True

    assert resolve_update_preference(prefs, ask) is True
    assert calls == [True]
    assert prefs.get("update_check_asked") is True
    assert prefs.get("check_update") is True

    # 第二次不再询问，直接沿用答案
    assert resolve_update_preference(prefs, lambda: (_ for _ in ()).throw(AssertionError())) is True
    assert len(calls) == 1


def test_update_preference_defaults_to_no_network():
    from core.updater import resolve_update_preference

    prefs = _Prefs()
    # 用户拒绝（或没有询问器）：不得联网
    assert resolve_update_preference(prefs, lambda: False) is False
    assert prefs.get("check_update") is False
    # 再次启动沿用"否"
    assert resolve_update_preference(prefs, lambda: True) is False


def test_preferences_default_check_update_is_off():
    src = open(os.path.join(ROOT, "app", "preferences.py"), encoding="utf-8").read()
    assert '"check_update": False' in src
    assert '"update_check_asked": False' in src


# ------------------------------------------------------------
# 2-8 不再全局替换 subprocess.Popen
# ------------------------------------------------------------
def test_no_global_popen_patch():
    main_src = open(os.path.join(ROOT, "app", "main_run.py"), encoding="utf-8").read()
    assert "install_no_window_default()" not in main_src, "main_run 不应再安装全局 Popen 补丁"

    from core.subprocess_utils import hidden_kwargs, install_no_window_default

    assert install_no_window_default() is False
    kwargs = hidden_kwargs()
    if os.name == "nt":
        assert "creationflags" in kwargs
    else:
        assert kwargs == {}


def test_subprocess_popen_is_not_replaced():
    import subprocess as sp

    before = sp.Popen
    from core.subprocess_utils import install_no_window_default

    install_no_window_default()
    assert sp.Popen is before, "install_no_window_default 不得替换 subprocess.Popen"


# ------------------------------------------------------------
# 5-6 仓库卫生
# ------------------------------------------------------------
def test_find_clutter_detects_junk(tmp_path):
    mod = _load_tool(os.path.join("tools", "check_repo_hygiene.py"), "qc_hygiene")

    (tmp_path / "findstr").write_text("x", encoding="utf-8")
    (tmp_path / "msg.txt").write_text("x", encoding="utf-8")
    (tmp_path / "a.tmp").write_text("x", encoding="utf-8")
    (tmp_path / "VERSION").write_text("1.0", encoding="utf-8")
    (tmp_path / "README.md").write_text("#", encoding="utf-8")
    (tmp_path / ".gitignore").write_text("", encoding="utf-8")

    found = mod.find_clutter(str(tmp_path))
    assert "findstr" in found
    assert "msg.txt" in found
    assert "a.tmp" in found
    assert "VERSION" not in found
    assert "README.md" not in found


def test_untracked_junk_is_gitignored():
    """根目录残留的杂物必须被 .gitignore 覆盖，避免 git add -A 误提交"""
    for name in ("findstr", "msg.txt", ".coverage"):
        if not os.path.exists(os.path.join(ROOT, name)):
            continue
        result = subprocess.run(
            ["git", "check-ignore", name],
            cwd=ROOT,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        assert result.returncode == 0, "%s 未被 .gitignore 覆盖" % name


def test_installer_version_is_gitignored():
    """生成物不该入库：installer_version.iss 由 build_installer.py 生成"""
    ignore = open(os.path.join(ROOT, ".gitignore"), encoding="utf-8").read()
    assert "installer_version.iss" in ignore


def test_sync_module_is_tombstone():
    """app/sync.py 是不安全且未接线的原型，已移除实现（审计）

    该文件允许被彻底删除（`git rm app/sync.py`），删除后本用例自动跳过。
    """
    try:
        import app.sync as sync_mod
    except ImportError:
        return

    for attr in ("SyncManager", "_encrypt_data", "_decrypt_data"):
        assert not hasattr(sync_mod, attr), "app.sync.%s 不应再存在" % attr
