# -*- coding: utf-8 -*-
"""插件宿主（B0 原型）：在子进程内加载插件，通过 JSON-RPC 调用主进程能力。"""

import argparse
import collections
import importlib.util
import json
import os
import sys

from core.sandbox_rpc import (
    ERROR_LIMIT,
    ERROR_PERMISSION_DENIED,
    ERROR_TIMEOUT,
    RpcError,
    decode,
    encode,
    error,
    notification,
    request,
    response,
)


METHOD_PERMISSIONS = {
    "log": None,
    "get_current_text": "editor_read",
    "get_current_filepath": "editor_read",
    "show_text_dialog": "dialog",
    "set_current_text": "editor_write",
    "show_message": "dialog",
    "add_menu": "dialog",
    "add_status_item": "dialog",
    "get_config": None,
    "set_config": None,
    "register_settings_schema": None,
    "read_file": "filesystem",
    "write_file": "filesystem",
    "register_remote_panel": "dialog",
    "show_remote_panel": "dialog",
    "http_request": "network",
    "register_hover_provider": "editor_read",
    "register_code_action_provider": "editor_write",
    "add_editor_context_menu": None,
    "git_status": "filesystem",
    "git_branch": "filesystem",
    "git_diff": "filesystem",
    "git_log": "filesystem",
    "git_commit": "filesystem",
    "git_push": "filesystem",
    "git_pull": "filesystem",
    "git_switch": "filesystem",
    "git_hunks": "filesystem",
    "git_stage_hunks": "filesystem",
    "ai_http_request": "network",
    "ai_run": "network",
    "ai_reset_history": "network",
    "ai_current_session": "network",
    "ai_set_current_session": "network",
    "ai_apply_result": "editor_write",
    "ai_preview_diff": "editor_read",
    "ai_show_panel": "dialog",
    "debug_start": "debugger",
    "debug_stop": "debugger",
    "debug_continue": "debugger",
    "debug_step": "debugger",
    "debug_set_breakpoints": "debugger",
    "debug_locals": "debugger",
    "debug_stack": "debugger",
    "debug_eval": "debugger",
    "debug_show_panel": "dialog",
    "debug_context": "debugger",
    "remote_ui_poll": "dialog",
    "remote_ui_update": "dialog",
    "remote_ui_dialog": "dialog",
    "update_remote_panel": "dialog",
    "run_command": "process",
    "run_python": "process",
}
HIGH_RISK = {"process", "terminal", "debugger"}


def _modal_active():
    """Windows getaddrinfo 与模态对话框并发可触发 0x8001010d；有模态时拒绝网络。"""
    try:
        from PyQt5.QtWidgets import QApplication

        app = QApplication.instance()
        return app is not None and app.activeModalWidget() is not None
    except Exception:
        return False


class CapabilityBroker:
    """主进程侧：按 manifest 权限校验并转发到宿主 API。"""

    NETWORK_MAX_PER_MIN = 60
    NETWORK_MAX_BYTES = 1024 * 1024

    def __init__(self, permissions, host_api, allow_high_risk=False, policy=None, trusted=False):
        self.permissions = set(permissions or [])
        self.host_api = host_api
        self.allow_high_risk = allow_high_risk
        self.trusted = bool(trusted)
        self.policy = policy
        self._net_times = []
        self.network_denials = []

    def dispatch(self, name, args):
        perm = METHOD_PERMISSIONS.get(name)
        if name not in METHOD_PERMISSIONS:
            raise RpcError(-32601, "unknown api: %s" % name)
        if perm and perm not in self.permissions:
            raise RpcError(ERROR_PERMISSION_DENIED, "permission denied: %s" % perm)
        if perm in HIGH_RISK:
            if not self.trusted:
                raise RpcError(
                    ERROR_PERMISSION_DENIED, "high-risk api requires trusted plugin: %s" % name
                )
            if not self.allow_high_risk:
                raise RpcError(ERROR_PERMISSION_DENIED, "high-risk api disabled: %s" % name)
        if name in ("read_file", "write_file"):
            path = (args or [None])[0]
            if self.policy is None or not self.policy.check_path(path):
                raise RpcError(ERROR_PERMISSION_DENIED, "path denied: %s" % path)
        if name == "http_request":
            return self._http_request(*(args or []))
        try:
            return getattr(self.host_api, name)(*(args or []))
        except RpcError:
            raise
        except Exception as e:
            raise RpcError(-32000, "host api failed: %s" % e)

    def _http_request(self, url, method="GET", headers=None, data=None, timeout=10):
        import time
        import urllib.parse
        import urllib.request

        try:
            parsed = urllib.parse.urlparse(str(url))
        except Exception:
            parsed = None
        host = (parsed.hostname or "") if parsed else ""
        if (
            parsed is None
            or parsed.scheme not in ("http", "https")
            or self.policy is None
            or not self.policy.check_host(host)
        ):
            self.network_denials.append({"url": str(url), "reason": "host", "host": host})
            raise RpcError(ERROR_PERMISSION_DENIED, "domain denied: %s" % host)
        if _modal_active():
            self.network_denials.append({"url": str(url), "reason": "modal"})
            raise RpcError(-32000, "network deferred: modal dialog active")
        now = time.time()
        self._net_times = [t for t in self._net_times if now - t < 60]
        if len(self._net_times) >= self.NETWORK_MAX_PER_MIN:
            self.network_denials.append({"url": str(url), "reason": "rate"})
            raise RpcError(ERROR_LIMIT, "network rate limit exceeded")
        self._net_times.append(now)
        body = None
        if data is not None:
            body = data.encode("utf-8") if isinstance(data, str) else data
        req = urllib.request.Request(
            str(url), data=body, method=str(method or "GET").upper(), headers=dict(headers or {})
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read(self.NETWORK_MAX_BYTES + 1)
                truncated = len(raw) > self.NETWORK_MAX_BYTES
                return {
                    "status": getattr(resp, "status", 200),
                    "headers": dict(getattr(resp, "headers", {}).items()),
                    "body": raw[: self.NETWORK_MAX_BYTES].decode("utf-8", "replace"),
                    "truncated": truncated,
                }
        except Exception as e:
            self.network_denials.append({"url": str(url), "reason": "error", "error": str(e)})
            raise RpcError(-32000, "network error: %s" % e)


class RemoteAPI:
    """子进程侧：插件看到的受限 API。"""

    is_isolated = True

    def __init__(self, write, read_response):
        self._write = write
        self._next_id = 1
        self._read_response = read_response
        self._callbacks = {}
        self.plugin_name = ""

    def _call(self, name, *args):
        req_id = self._next_id
        self._next_id += 1
        self._write(request("api.call", {"name": name, "args": list(args)}, req_id))
        msg = self._read_response(req_id)
        if "error" in msg:
            raise RpcError(
                msg["error"].get("code", -32000), msg["error"].get("message", "rpc error")
            )
        return msg.get("result")

    def log(self, message, level="info"):
        """日志走通知通道（不阻塞、不污染 RPC 响应）。"""
        try:
            self._write(notification("plugin.log", {"level": level, "message": str(message)}))
        except Exception:
            pass

    def get_current_filepath(self):
        return self._call("get_current_filepath")

    def show_text_dialog(self, title, text, width=600, height=400):
        return self._call("show_text_dialog", title, text, width, height)

    def get_current_text(self):
        return self._call("get_current_text") or ""

    def set_current_text(self, text):
        return self._call("set_current_text", text)

    def show_message(self, title, text):
        return self._call("show_message", title, text)

    def add_menu(self, path, callback, **kwargs):
        cb_id = len(self._callbacks)
        self._callbacks[cb_id] = callback
        # B1.5：shortcut 等宿主侧属性暂不透传
        return self._call("add_menu", path, cb_id)

    def subscribe(self, event, handler=None):
        """B1.5：事件订阅尚未跨进程（B2 实现事件桥）。"""
        self.log("[sandbox] subscribe(%s) not bridged yet" % event, "warning")
        return True

    def current_editor(self):
        return None

    def get_main_window(self):
        return None

    def show_status(self, text, timeout=0, level="info"):
        return self.log(text, level)

    def _new_callback(self, fn):
        cb_id = len(self._callbacks)
        self._callbacks[cb_id] = fn
        return cb_id

    def register_hover_provider(self, provider, language_ids=None, **kw):
        return self._call(
            "register_hover_provider",
            self._new_callback(provider),
            language_ids or [],
            self.plugin_name,
        )

    def register_code_action_provider(self, provider, language_ids=None, **kw):
        return self._call(
            "register_code_action_provider",
            self._new_callback(provider),
            language_ids or [],
            self.plugin_name,
        )

    def register_completion_provider(self, provider, language_ids=None, **kw):
        self.log("[sandbox] completion provider not bridged yet", "warning")
        return True

    def register_command(self, *args, **kwargs):
        return True

    def register_shortcut(self, *args, **kwargs):
        return True

    def add_toolbar_action(self, *args, **kwargs):
        return True

    def register_symbol_provider(self, provider, language_ids=None, **kw):
        # B2.2：符号 provider 暂未跨进程（大纲保持本地）
        return True

    def add_editor_context_menu(self, label, callback=None, **kw):
        if callback is None:
            return False
        return self._call(
            "add_editor_context_menu", label, self._new_callback(callback), self.plugin_name
        )

    def clear_diagnostics(self):
        return True

    def publish_diagnostics(self, items):
        return 0

    def add_status_item(self, text):
        return self._call("add_status_item", text)

    def set_config(self, key, value):
        return self._call("set_config", key, value, self.plugin_name)

    def get_config(self, key, default=None):
        return self._call("get_config", key, default, self.plugin_name)

    def register_settings_schema(self, schema):
        return self._call("register_settings_schema", schema, self.plugin_name)

    def register_remote_panel(self, title, fields, refresh, kind="fields"):
        cb_id = len(self._callbacks)
        self._callbacks[cb_id] = refresh
        return self._call("register_remote_panel", title, fields, cb_id, kind)

    def show_remote_panel(self, panel_id=0):
        return self._call("show_remote_panel", panel_id)

    def http_request(self, url, method="GET", headers=None, data=None, timeout=10):
        return self._call("http_request", url, method, headers or {}, data, timeout)

    def debug_start(self, script, args=None):
        return self._call("debug_start", script, args or [])

    def debug_stop(self):
        return self._call("debug_stop")

    def debug_continue(self):
        return self._call("debug_continue")

    def debug_step(self, kind="over"):
        return self._call("debug_step", kind)

    def debug_set_breakpoints(self, files):
        return self._call("debug_set_breakpoints", files or {})

    def debug_locals(self):
        return self._call("debug_locals")

    def debug_stack(self):
        return self._call("debug_stack")

    def debug_eval(self, expr):
        return self._call("debug_eval", expr)

    def debug_show_panel(self):
        return self._call("debug_show_panel")

    def debug_context(self):
        return self._call("debug_context")

    def poll_remote_ui_events(self):
        return self._call("remote_ui_poll")

    def update_remote_controls(self, panel_id, controls):
        return self._call("remote_ui_update", int(panel_id), controls)

    def show_remote_ui_dialog(self, title, controls):
        return self._call("remote_ui_dialog", str(title), controls)

    def update_remote_panel(self, panel_id, text):
        return self._call("update_remote_panel", int(panel_id), str(text))

    def ai_run(self, prompt, system="", max_tokens=None, stream=False,
               use_history=False, session="default"):
        return self._call("ai_run", prompt, system, max_tokens,
                          bool(stream), bool(use_history), str(session))

    def ai_reset_history(self, session="default"):
        return self._call("ai_reset_history", str(session))

    def ai_preview_diff(self, text):
        return self._call("ai_preview_diff", str(text))

    def ai_apply_result(self, text, mode="insert"):
        return self._call("ai_apply_result", str(text), str(mode))

    def ai_current_session(self):
        return self._call("ai_current_session")

    def ai_set_current_session(self, session):
        return self._call("ai_set_current_session", str(session))

    def ai_show_panel(self):
        return self._call("ai_show_panel")

    def ai_http_request(self, url, headers=None, json_data=None, timeout=60):
        return self._call("ai_http_request", url, headers or {}, json_data, timeout)

    def git_status(self, filepath):
        return self._call("git_status", filepath)

    def git_branch(self, filepath):
        return self._call("git_branch", filepath)

    def git_diff(self, filepath, staged=False):
        return self._call("git_diff", filepath, staged)

    def git_log(self, filepath, limit=30):
        return self._call("git_log", filepath, limit)

    def git_commit(self, filepath, message):
        return self._call("git_commit", filepath, message)

    def git_push(self, filepath):
        return self._call("git_push", filepath)

    def git_pull(self, filepath):
        return self._call("git_pull", filepath)

    def git_hunks(self, filepath):
        return self._call("git_hunks", filepath)

    def git_stage_hunks(self, filepath, indices):
        return self._call("git_stage_hunks", filepath, list(indices))

    def git_switch(self, filepath, name, create=False):
        return self._call("git_switch", filepath, name, bool(create))

    def read_file(self, path):
        return self._call("read_file", path)

    def write_file(self, path, text):
        return self._call("write_file", path, text)


def load_plugin(plugin_dir):
    init = os.path.join(plugin_dir, "__init__.py")
    if not os.path.isfile(init):
        raise RuntimeError("插件缺少 __init__.py: %s" % plugin_dir)
    spec = importlib.util.spec_from_file_location(
        "qc_isolated_plugin",
        init,
        submodule_search_locations=[plugin_dir],
    )
    mod = importlib.util.module_from_spec(spec)
    # 相对导入需要包名已注册（否则 from .x import y 失败）
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    cls = getattr(mod, "Plugin", None)
    if cls is None:
        raise RuntimeError("插件缺少 Plugin 类")
    return cls()


def _readline(stream):
    line = stream.readline()
    if not line:
        raise EOFError("host closed stdin")
    return decode(line)


class DeferredInbox:
    """读 stdin 等响应时，把无关消息排队而不是丢弃（v2.26.45）

    背景：插件回调内发起 api 调用会重入读 stdin。旧实现把期间收到的
    `host.callback` 塞进 events 后再无人处理 —— 回调丢失，宿主等 15s 超时。
    并发/负载高时稳定复现（隔离调试器 e2e）。
    """

    def __init__(self):
        self.queue = collections.deque()

    def read_response(self, reader, req_id):
        while True:
            msg = reader()
            if msg.get("id") == req_id:
                return msg
            self.queue.append(msg)

    def pop(self):
        return self.queue.popleft() if self.queue else None


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("plugin_dir")
    args = ap.parse_args(argv)
    # 协议流必须固定 UTF-8：Windows 默认 GBK 会把菜单/文档里的中文
    # 写成 GBK，父进程按 UTF-8 读取后得到 U+FFFD，隔离插件菜单全部乱码。
    for stream in (sys.stdin, sys.stdout):
        try:
            stream.reconfigure(encoding="utf-8", errors="strict")
        except (AttributeError, ValueError):
            pass
    real_out = sys.stdout
    sys.stdout = sys.stderr  # 插件 print 不得污染协议流

    def write(obj):
        real_out.write(encode(obj))
        real_out.flush()

    pending = {}
    events = []
    inbox = DeferredInbox()

    def read_response(req_id):
        # 修复（v2.26.45）：插件回调内发起 api 调用时，本函数会继续读 stdin
        # 直到拿到匹配响应；期间宿主发来的其他消息（尤其是下一条
        # host.callback）原先只是塞进 events 就再没人处理 —— 回调会丢失，
        # 宿主侧表现为 "child request timeout"（并发/负载高时必现）。
        # 现在由 DeferredInbox 暂存，主循环优先消费。
        return inbox.read_response(lambda: _readline(sys.stdin), req_id)

    manifest_path = os.path.join(args.plugin_dir, "plugin.json")
    manifest = {}
    try:
        manifest = json.load(open(manifest_path, encoding="utf-8"))
    except Exception:
        pass
    write(
        request(
            "host.hello",
            {
                "name": manifest.get("name", os.path.basename(args.plugin_dir)),
                "version": manifest.get("version", "0.0.0"),
                "permissions": manifest.get("permissions", []),
            },
            0,
        )
    )
    # 等待 host.ready（响应父进程 id=0 的 hello）
    while True:
        msg = _readline(sys.stdin)
        if msg.get("method") == "host.ready":
            break
    plugin = load_plugin(args.plugin_dir)
    api = RemoteAPI(write, read_response)
    api.plugin_name = manifest.get("name", os.path.basename(args.plugin_dir))
    plugin.api = api
    plugin.on_activate()
    write(notification("host.activated"))
    while True:
        # 优先处理 read_response 期间被暂存的消息（避免宿主回调丢失）
        msg = inbox.pop()
        if msg is None:
            try:
                msg = _readline(sys.stdin)
            except EOFError:
                break
        method = msg.get("method")
        if method == "host.shutdown":
            break
        if method == "host.callback":
            req_id = msg.get("id")
            params = msg.get("params") or {}
            cb = api._callbacks.get(params.get("id"))
            try:
                result = cb(*(params.get("args") or [])) if cb else None
                if isinstance(result, list):
                    out = []
                    for item in result:
                        if isinstance(item, dict) and callable(item.get("callback")):
                            item = dict(item)
                            item["action_id"] = api._new_callback(item["callback"])
                            item["callback"] = None
                        out.append(item)
                    result = out
                write(response(req_id, result))
            except Exception as e:
                write(error(req_id, -32000, str(e)))
    try:
        plugin.on_deactivate()
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
