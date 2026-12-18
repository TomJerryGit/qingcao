# -*- coding: utf-8 -*-
"""2026-12-18：main() 752 行拆分为启动阶段 helper 的回归锁定。"""

import ast
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAIN_RUN = os.path.join(ROOT, "app", "main_run.py")

HELPERS = [
    "_parse_cli",
    "_bootstrap_runtime",
    "_create_application",
    "_create_splash",
    "_check_crash_recovery",
    "_create_main_window",
    "_prepare_window",
    "_show_main_window",
    "_close_splash",
    "_deferred_init",
    "_schedule_deferred_init",
    "_write_plugin_report",
    "_start_plugin_report_timer",
    "_run_event_loop",
    "_shutdown",
]


def _tree():
    return ast.parse(open(MAIN_RUN, encoding="utf-8").read())


def test_main_is_small_and_helpers_exist():
    src = open(MAIN_RUN, encoding="utf-8").read()
    tree = ast.parse(src)
    funcs = {n.name: n for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert all(name in funcs for name in HELPERS)
    main = funcs["main"]
    assert main.end_lineno - main.lineno + 1 <= 120, "main() 必须保持为薄编排层"
    assert len(src.splitlines()) < 800, "文件行数预算（<800）"


def test_parse_cli_returns_exit_code_for_help_and_version(monkeypatch, capsys):
    import app.main_run as mr

    args, code = mr._parse_cli(["prog", "--version"])
    assert args is None and code == 0
    args, code = mr._parse_cli(["prog", "--help"])
    assert args is None and code == 0
    args, code = mr._parse_cli(["prog", "--no-splash", "a.py"])
    assert code is None
    assert args["no_splash"] is True and args["files"] == ["a.py"]


def test_main_orchestration_order_and_exit_code(monkeypatch):
    import app.main_run as mr

    calls = []

    class _Log:
        pass

    log = _Log()
    app = object()
    window = object()
    args = {
        "new_window": False,
        "help": False,
        "version": False,
        "no_splash": False,
        "files": [],
        "project": None,
    }

    def record(name, value=None):
        calls.append(name)
        return value

    monkeypatch.setattr(mr, "_parse_cli", lambda argv: (args, None))
    monkeypatch.setattr(mr, "_bootstrap_runtime", lambda: record("bootstrap", log))
    monkeypatch.setattr(mr, "_create_application", lambda a, l: record("application", (app, None)))
    monkeypatch.setattr(mr, "_create_splash", lambda a, x, l: record("splash", (None, 0.0)))
    monkeypatch.setattr(mr, "_check_crash_recovery", lambda a, s, l: record("recovery", None))
    monkeypatch.setattr(mr, "_create_main_window", lambda l: record("window", window))
    monkeypatch.setattr(mr, "_prepare_window", lambda *a: record("prepare"))
    monkeypatch.setattr(mr, "_show_main_window", lambda *a: record("show"))
    monkeypatch.setattr(mr, "_close_splash", lambda *a: record("close_splash"))
    monkeypatch.setattr(mr, "_schedule_deferred_init", lambda *a: record("schedule"))
    monkeypatch.setattr(
        mr, "_start_plugin_report_timer", lambda *a: record("report_timer", object())
    )
    monkeypatch.setattr(mr, "_run_event_loop", lambda a, l: record("loop", 7))
    monkeypatch.setattr(mr, "_shutdown", lambda *a: record("shutdown"))

    assert mr.main() == 7
    assert calls == [
        "bootstrap",
        "application",
        "splash",
        "recovery",
        "window",
        "prepare",
        "show",
        "close_splash",
        "schedule",
        "report_timer",
        "loop",
        "shutdown",
    ]


def test_main_returns_early_when_window_creation_fails(monkeypatch):
    import app.main_run as mr

    calls = []
    args = {
        "new_window": False,
        "help": False,
        "version": False,
        "no_splash": False,
        "files": [],
        "project": None,
    }
    monkeypatch.setattr(mr, "_parse_cli", lambda argv: (args, None))
    monkeypatch.setattr(mr, "_bootstrap_runtime", lambda: object())
    monkeypatch.setattr(mr, "_create_application", lambda a, l: (object(), None))
    monkeypatch.setattr(mr, "_create_splash", lambda a, x, l: (None, 0.0))
    monkeypatch.setattr(mr, "_check_crash_recovery", lambda a, s, l: None)
    monkeypatch.setattr(mr, "_create_main_window", lambda l: None)
    monkeypatch.setattr(mr, "_prepare_window", lambda *a: calls.append("prepare"))

    assert mr.main() == 1
    assert calls == []
