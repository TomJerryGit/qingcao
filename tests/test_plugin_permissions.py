# -*- coding: utf-8 -*-
"""P0-3 回归测试：插件权限门控与确认接线

修复前：
    * PluginManager.load_all / _check_and_confirm_permissions
      全仓无调用者 —— 权限确认框永远不会弹出；
    * PluginAPI.grant_permission() 允许插件自我提权；
    * api.win 是公开属性，可直达全权限主 API；
    * get_plugin_data_dir()/save_plugin_config() 是免权限写盘后门。
"""

import pytest


class TestSelfEscalationBlocked:
    """插件不得自我提权"""

    def test_plugin_cannot_grant_itself_permission(self, qapp):
        from app.plugins import PERMISSION_PROCESS, PluginAPI

        api = PluginAPI(None, permissions=[], plugin_name="evil")
        assert api.grant_permission(PERMISSION_PROCESS) is False
        assert api.has_permission(PERMISSION_PROCESS) is False

    def test_host_can_grant(self, qapp):
        from app.plugins import PERMISSION_PROCESS, PluginAPI

        api = PluginAPI(None, permissions=[], plugin_name="good")
        granted = api.grant_permissions_by_host([PERMISSION_PROCESS])
        assert granted == 1
        assert api.has_permission(PERMISSION_PROCESS) is True


class TestHostWindowGated:
    """主窗口访问需要 dialog 权限"""

    def test_without_dialog_permission(self, qapp):
        from app.plugins import PluginAPI

        api = PluginAPI(None, permissions=[], plugin_name="p")
        assert api.get_main_window() is None

    def test_with_dialog_permission(self, qapp):
        from app.plugins import PERMISSION_DIALOG, PluginAPI

        sentinel = object()
        api = PluginAPI(sentinel, permissions=[PERMISSION_DIALOG], plugin_name="p")
        assert api.get_main_window() is sentinel

    def test_win_attribute_is_deprecated_but_works(self, qapp):
        """兼容：api.win 仍可用，但会打印弃用告警"""
        from app.plugins import PluginAPI

        sentinel = object()
        api = PluginAPI(sentinel, permissions=[], plugin_name="p")
        assert api.win is sentinel


class TestFilesystemGateOnDataDir:
    """插件私有数据目录需要 filesystem 权限"""

    def test_data_dir_requires_filesystem(self, qapp):
        from app.plugins import PluginAPI

        api = PluginAPI(None, permissions=[], plugin_name="p")
        assert api.get_plugin_data_dir() == ""

    def test_save_config_requires_filesystem(self, qapp):
        from app.plugins import PluginAPI

        api = PluginAPI(None, permissions=[], plugin_name="p")
        assert api.save_plugin_config({"a": 1}) is False


class TestDocumentedPermissionsExist:
    """README 列出的权限都必须在代码里存在"""

    def test_lsp_and_debugger_defined(self):
        from app.plugins import (
            ALL_PERMISSIONS,
            PERMISSION_DEBUGGER,
            PERMISSION_LSP,
        )

        assert PERMISSION_LSP in ALL_PERMISSIONS
        assert PERMISSION_DEBUGGER in ALL_PERMISSIONS

    def test_allowed_permissions_superset(self):
        from app.plugins import ALL_PERMISSIONS
        from infrastructure.plugin_loader import ALLOWED_PERMISSIONS

        # plugin.json 里能声明的权限必须都能被 API 识别
        missing = (
            set(ALLOWED_PERMISSIONS)
            - set(ALL_PERMISSIONS)
            - {
                "settings",
                "themes",
                "plugins",
            }
        )
        assert missing == set(), "未在 PluginAPI 中定义的权限: %s" % missing


class TestPermissionConfirmationWired:
    """启动路径必须经过权限确认逻辑"""

    def test_load_all_invokes_permission_check(self, qapp, monkeypatch):
        from app.plugin_manager import PluginManager

        pm = PluginManager(main_window=None, plugin_dir="plugins", auto_confirm_dangerous=True)
        checked = []
        original = pm._check_and_confirm_permissions

        def spy(name, display_name, permissions):
            checked.append(name)
            return original(name, display_name, permissions)

        monkeypatch.setattr(pm, "_check_and_confirm_permissions", spy)
        pm.load_all(auto_activate=True)

        assert checked, "PluginManager.load_all 没有调用权限确认"
        assert len(checked) >= 5
        pm.loader.stop_watching()

    def test_loader_watcher_enabled_by_manager(self, qapp):
        """P1-2: manager 创建的 loader 必须开监控"""
        from app.plugin_manager import PluginManager

        pm = PluginManager(main_window=None, plugin_dir="plugins", auto_confirm_dangerous=True)
        assert pm.loader.enable_watcher is True
        assert pm.loader.hot_reload_enabled is True


class TestBuiltinPluginsDeclareDialog:
    """内置面板类插件必须声明它们用到的 dialog 权限"""

    @pytest.mark.parametrize(
        "plugin",
        [
            "logtail",
            "markdown_preview",
            "todo_panel",
            "wordcount",
        ],
    )
    def test_dialog_declared(self, plugin):
        import json
        import os

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        manifest = os.path.join(root, "plugins", plugin, "plugin.json")
        with open(manifest, encoding="utf-8") as f:
            data = json.load(f)
        assert "dialog" in data.get("permissions", []), (
            "%s 使用了主窗口却没有声明 dialog 权限" % plugin
        )

    def test_plugins_do_not_use_deprecated_win(self):
        """内置插件不应再直接读 api.win"""
        import glob
        import os

        root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        offenders = []
        for path in glob.glob(os.path.join(root, "plugins", "*", "*.py")):
            with open(path, encoding="utf-8", errors="replace") as f:
                if "self.api.win" in f.read():
                    offenders.append(os.path.relpath(path, root))
        assert offenders == [], "仍在使用弃用 api.win: %s" % offenders


def test_permission_confirmation_invalidated_when_permissions_grow():
    """插件更新后新增危险权限必须重新确认（P1-6 回归）

    修复前确认状态只按插件名记录：用户批准过 `editor_read` 的插件，
    在市场更新后声明 `process` 也会被自动放行。
    """
    from app.plugin_manager import PluginConfig

    cfg = object.__new__(PluginConfig)
    cfg.permission_confirmed = {"demo_plugin"}
    cfg.permission_fingerprints = {}
    cfg.save = lambda: None

    # 旧配置没有指纹：首次检查承认当前集合，并补记指纹（迁移）
    assert cfg.is_permission_confirmed("demo_plugin", ["editor_read"]) is True
    # 同一集合仍视为已确认（顺序不影响）
    assert cfg.is_permission_confirmed("demo_plugin", ["editor_read"]) is True
    # 集合扩大（新增 process）→ 必须重新确认
    assert cfg.is_permission_confirmed("demo_plugin", ["editor_read", "process"]) is False
    # 未确认的插件名仍然拒绝
    assert cfg.is_permission_confirmed("other_plugin", ["editor_read"]) is False


def test_set_permission_confirmed_records_fingerprint():
    from app.plugin_manager import PluginConfig

    cfg = object.__new__(PluginConfig)
    cfg.permission_confirmed = set()
    cfg.permission_fingerprints = {}
    cfg.save = lambda: None

    cfg.set_permission_confirmed("p", True, ["editor_read", "process"])
    assert cfg.is_permission_confirmed("p", ["editor_read", "process"]) is True
    assert cfg.is_permission_confirmed("p", ["editor_read"]) is False

    cfg.set_permission_confirmed("p", False)
    assert cfg.is_permission_confirmed("p") is False
    assert "p" not in cfg.permission_fingerprints


def test_withhold_dangerous_permissions():
    """回退加载路径必须扣留危险权限（审计 2-1）"""
    from ui.mixins.plugins_ui_mixin import withhold_dangerous_permissions

    safe, denied = withhold_dangerous_permissions(
        ["editor_read", "network", "process", "dialog", "terminal", "debugger"]
    )
    assert safe == ["editor_read", "dialog"]
    assert denied == ["debugger", "network", "process", "terminal"]


def test_fallback_withheld_permissions_warns_user(qapp, monkeypatch):
    """回退路径扣留权限后必须弹窗告知，而不是只在控制台 print（审计 2-1）"""
    from PyQt5.QtWidgets import QMainWindow

    import ui.mixins.plugins_ui_mixin as mod

    shown = []
    monkeypatch.setattr(
        mod.QMessageBox,
        "warning",
        staticmethod(lambda *args, **kwargs: shown.append(args)),
    )

    win = QMainWindow()
    mod.PluginsUIMixin._warn_withheld_permissions(win, [("demo", ["network"])])

    assert shown == [], "弹窗应延后到事件循环，避免嵌在加载回调栈里"
    qapp.processEvents()
    assert shown, "扣留权限后必须告知用户"
    assert "demo" in str(shown[0]) and "network" in str(shown[0])
