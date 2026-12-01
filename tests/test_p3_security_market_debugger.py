# -*- coding: utf-8 -*-
"""v2.15.x P3：沙箱 RPC 审计 + 市场签名校验 + 调试器求值 RPC 校验"""

import hashlib
import hmac
import importlib.util
import os
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_tool():
    path = os.path.join(ROOT, "tools", "audit_sandbox_rpc.py")
    spec = importlib.util.spec_from_file_location("qc_rpc_audit", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_sandbox_rpc_audit_strict_pass():
    out = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tools", "audit_sandbox_rpc.py"), "--strict"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "审计通过" in out.stdout


def test_audit_sets_detects_mismatch():
    mod = _load_tool()
    r = mod.audit_sets({"a", "b"}, {"a"}, {"a"})
    assert r["missing_handler"] == ["b"]
    assert r["ok"] is False
    r2 = mod.audit_sets({"a"}, {"a", "x"}, {"a"})
    assert r2["unlisted_handler"] == ["x"]
    assert r2["ok"] is False


def test_market_signature_verification(monkeypatch):
    from ui.plugin_store import plugin_bytes_sha256, verify_plugin_signature

    data = b"plugin-bytes"
    h = plugin_bytes_sha256(data)
    assert verify_plugin_signature(data, h)[0] is True
    assert verify_plugin_signature(data, "0" * 64)[0] is False

    monkeypatch.setenv("QINGCAO_PLUGIN_SIGNING_KEY", "secret")
    sig = hmac.new(b"secret", h.encode("ascii"), hashlib.sha256).hexdigest()
    ok, msg = verify_plugin_signature(data, h, sig)
    assert ok is True, msg
    assert verify_plugin_signature(data, h, "bad")[0] is False

    monkeypatch.delenv("QINGCAO_PLUGIN_SIGNING_KEY", raising=False)
    ok, msg = verify_plugin_signature(data, h, sig)
    assert ok is False and "签名密钥" in msg


def test_install_plugin_uses_signature_check():
    src = open(os.path.join(ROOT, "ui", "plugin_client.py"), encoding="utf-8").read()
    assert "verify_plugin_signature(" in src
    assert "signature: str" in src


def test_debugger_eval_rpc_validation():
    from plugins.python_debugger.session import validate_eval_expression

    ok, val = validate_eval_expression("x + 1")
    assert ok and val == "x + 1"
    ok, msg = validate_eval_expression("")
    assert not ok and "空" in msg
    ok, msg = validate_eval_expression("a" * 4001)
    assert not ok and "过长" in msg
    src = open(
        os.path.join(ROOT, "plugins", "python_debugger", "session.py"), encoding="utf-8"
    ).read()
    assert "validate_eval_expression" in src


# ---------------------------------------------------------------------------
# 远端注册表输入校验（P1-1 / P1-2 回归）
#
# 注册表 JSON 是可编辑的不可信数据：`name` 参与安装路径拼接，
# `dependencies` 直接进 `pip install`。两者都必须白名单化。
# ---------------------------------------------------------------------------
def _bare_client():
    """绕过 __init__ 构造：这些用例只测纯逻辑，避免 mkdir 副作用"""
    from ui.plugin_client import PluginStoreClient

    return object.__new__(PluginStoreClient)


def test_plugin_name_whitelist():
    from ui.plugin_client import is_safe_plugin_name

    for bad in ("", "..", "../evil", "..\\..\\Startup\\qc", "a/b", "C:evil", "a b", ".hidden"):
        assert not is_safe_plugin_name(bad), "应拒绝非法插件名: %r" % (bad,)
    for good in ("my_plugin", "plugin-1", "A1", "a" * 64):
        assert is_safe_plugin_name(good), "不应拒绝合法插件名: %r" % (good,)


def test_dependency_whitelist_rejects_pip_options_and_urls():
    from ui.plugin_client import is_safe_dependency

    for bad in (
        "--index-url http://evil/simple",
        "https://evil/pkg.tar.gz",
        "-e .",
        "--trusted-host evil",
        "pkg --hash=sha256:aa",
        "",
    ):
        assert not is_safe_dependency(bad), "应拒绝依赖声明: %r" % (bad,)
    for good in (
        "requests",
        "requests>=2.0",
        "PyQt5==5.15.11",
        "charset-normalizer==3.2.0",
        "pkg[extra]",
        "pkg[extra]>=1.0,<2",
    ):
        assert is_safe_dependency(good), "不应拒绝依赖声明: %r" % (good,)


def test_unsafe_zip_members_detected():
    from ui.plugin_client import unsafe_zip_member

    for bad in ("../evil.txt", "/abs.txt", "C:/evil.txt", "a/../../evil", "..\\evil"):
        assert unsafe_zip_member(bad), "应判为危险成员: %r" % (bad,)
    for good in ("pkg/__init__.py", "plugin.json", "a/b/c.txt"):
        assert not unsafe_zip_member(good), "不应判为危险成员: %r" % (good,)


def test_install_rejects_unsafe_plugin_name():
    """名字不合法时必须在下载/落盘之前拒绝（不能触网、不能建目录）"""
    from ui.plugin_client import PluginInfo

    client = _bare_client()
    info = PluginInfo(name="..\\..\\Startup\\qc", download_url="https://example.invalid/x.zip")
    ok, msg = client.install_plugin(info)
    assert ok is False
    assert "插件名不合法" in msg


def test_extract_rejects_traversal_zip(tmp_path):
    """压缩包含 `../` 成员时必须整体拒绝，且不得在目标之外落任何文件"""
    import io
    import zipfile

    from ui.plugin_client import PLUGIN_TYPE_PLUGIN

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("payload.txt", "pwned")
        zf.writestr("../escape.txt", "pwned")

    target = tmp_path / "plugins"
    target.mkdir()
    ok, msg = _bare_client()._extract_plugin(
        buf.getvalue(), str(target), "safe_plugin", PLUGIN_TYPE_PLUGIN
    )
    assert ok is False
    assert "非法路径" in msg
    assert not (tmp_path / "escape.txt").exists(), "压缩包内容逃逸到了目标目录之外"


def test_extract_moves_only_named_dir_into_target(tmp_path):
    """正常的单顶层目录压缩包仍应能安装到 plugins/<name>/ 下"""
    import io
    import zipfile

    from ui.plugin_client import PLUGIN_TYPE_PLUGIN

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("payload/__init__.py", "x = 1\n")

    target = tmp_path / "plugins"
    target.mkdir()
    ok, msg = _bare_client()._extract_plugin(
        buf.getvalue(), str(target), "safe_plugin", PLUGIN_TYPE_PLUGIN
    )
    assert ok is True, msg
    assert (target / "safe_plugin" / "__init__.py").exists()


def _fake_zip_bytes():
    import io
    import zipfile

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as zf:
        zf.writestr("payload/__init__.py", "x = 1\n")
    return buf.getvalue()


def test_install_refuses_unverified_package_by_default():
    """无 hash/签名的包不得静默安装（P1-3 回归）"""
    from ui.plugin_client import PluginInfo

    client = _bare_client()
    client._download_bytes = lambda url: _fake_zip_bytes()
    info = PluginInfo(name="safe_plugin", download_url="https://example.invalid/x.zip")

    ok, msg = client.install_plugin(info)
    assert ok is False
    assert "无法校验完整性" in msg


def test_install_allows_unverified_only_with_explicit_opt_in(tmp_path):
    """调用方显式确认（allow_unverified=True）后仍可安装"""
    from ui.plugin_client import PluginInfo

    plugins = tmp_path / "plugins"
    plugins.mkdir()
    client = _bare_client()
    client._download_bytes = lambda url: _fake_zip_bytes()
    client.plugins_dir = str(plugins)
    client.themes_dir = str(tmp_path / "themes")
    info = PluginInfo(name="safe_plugin", download_url="https://example.invalid/x.zip")

    ok, msg = client.install_plugin(info, allow_unverified=True)
    assert ok is True, msg
    assert (plugins / "safe_plugin" / "__init__.py").exists()


def test_install_gate_rejects_incompatible_plugin(monkeypatch):
    """兼容性门控必须真的执行（此前整段写在 docstring 里，从未运行）"""
    import ui.plugin_store as store_mod

    shown = []

    class _MsgBox:
        @staticmethod
        def warning(parent, title, text):
            shown.append((title, text))

    monkeypatch.setattr(store_mod, "QMessageBox", _MsgBox)
    monkeypatch.setattr(
        store_mod, "check_plugin_compatibility", lambda info: (False, "需要 app>=9.9")
    )

    # 门控在方法第一个分支就返回，不触碰实例状态，故用桩对象调用即可
    store_mod.PluginStoreDialog._on_install(object(), store_mod.PluginInfo(name="x"))

    assert shown, "不兼容时应当弹出警告"
    assert "不兼容" in shown[0][0]


def test_registry_token_not_sent_to_third_party_hosts():
    """自建注册表的 Bearer Token 只能发给同源地址（P1-5 回归）"""
    from ui.plugin_client import PluginStoreClient

    client = object.__new__(PluginStoreClient)
    client.registry_url = "https://reg.example.com/registry.json"
    client.registry_token = "secret-token"

    same = client._registry_headers("https://reg.example.com/registry.json")
    assert same.get("Authorization") == "Bearer secret-token"

    for other in (
        "https://cdn.jsdelivr.net/gh/qingcao-editor/plugins-registry@main/registry.json",
        "https://raw.githubusercontent.com/qingcao-editor/plugins-registry/main/registry.json",
        "https://gitee.com/qingcao-editor/plugins-registry/raw/main/registry.json",
    ):
        assert client._registry_headers(other) == {}, "Token 泄漏到了第三方域: %s" % other


def test_registry_tls_cannot_be_disabled(monkeypatch):
    """注册表下发可执行代码，TLS 校验不允许被关闭（审计 2-7）"""
    from ui.plugin_client import resolve_registry_tls

    # 即使显式要求关闭，也必须仍然返回 True（并且只打印告警）
    monkeypatch.setenv("QINGCAO_REGISTRY_VERIFY_TLS", "0")
    assert resolve_registry_tls() is True

    monkeypatch.delenv("QINGCAO_REGISTRY_VERIFY_TLS", raising=False)
    assert resolve_registry_tls() is True
