# -*- coding: utf-8 -*-
"""工作区信任与 IPC 消息校验（审计 2-4 / 2-6）"""

import os


def test_workspace_key_is_stable_and_path_independent_of_case(tmp_path):
    from core.project_tasks import workspace_key

    a = workspace_key(str(tmp_path))
    b = workspace_key(str(tmp_path) + os.sep)
    assert a == b, "同一工作区的不同写法应得到同一个标识"
    assert a == workspace_key(str(tmp_path))
    assert len(a) == 16


def test_workspace_trust_roundtrip(tmp_path):
    from core.project_tasks import is_workspace_trusted, mark_workspace_trusted

    root = str(tmp_path / "proj")
    try:
        mark_workspace_trusted(root, False)
        assert is_workspace_trusted(root) is False

        mark_workspace_trusted(root, True)
        assert is_workspace_trusted(root) is True
    finally:
        # 清理注册表里的测试键
        mark_workspace_trusted(root, False)


def test_describe_task_shows_full_command():
    from core.project_tasks import ProjectTask, describe_task

    task = ProjectTask(
        {"label": "构建", "command": "python", "args": ["-m", "pytest"], "cwd": "sub"}
    )
    line = describe_task(task)
    assert line.startswith("python -m pytest")
    assert "cwd: sub" in line


def test_validate_message_accepts_valid_and_rejects_malformed():
    from infrastructure.instance_broadcast import (
        MAX_PATH_CHARS,
        make_payload,
        validate_message,
    )

    assert validate_message(make_payload("file_saved", "/tmp/a.py", 1.0, 123))
    assert validate_message({"type": "hello", "pid": 1, "v": 1})
    assert validate_message({"type": "focus_request", "path": "", "mtime": 0.0, "pid": 1})

    # 未知类型 / 类型错误 / 超长路径 / 非法 pid 一律拒绝
    assert not validate_message({"type": "rm -rf", "pid": 1})
    assert not validate_message({"type": "file_saved", "path": 42, "pid": 1})
    assert not validate_message(
        {"type": "file_saved", "path": "x" * (MAX_PATH_CHARS + 1), "pid": 1}
    )
    assert not validate_message({"type": "file_saved", "path": "a", "pid": "1"})
    assert not validate_message({"type": "file_saved", "path": "a", "mtime": "abc"})
    assert not validate_message(["not", "a", "dict"])
    assert not validate_message("not a dict")


def test_dispatch_ignores_oversized_and_unknown_messages(qapp):
    """分发前必须过滤畸形/超长消息（审计 2-4）"""
    from infrastructure.instance_broadcast import MAX_MESSAGE_BYTES, InstanceBroadcaster

    hub = InstanceBroadcaster(server_name="qingcao-test-validator")
    fired = []
    hub.focus_requested.connect(lambda: fired.append(True))

    hub._dispatch('{"type": "focus_request"}')
    assert fired, "合法消息应被分发"

    hub._dispatch('{"type": "unknown_type"}')
    hub._dispatch("x" * (MAX_MESSAGE_BYTES + 10))
    hub._dispatch("not json at all")
    assert len(fired) == 1, "畸形/超长/未知类型消息不得触发分发"


def test_readme_documents_optional_isolation():
    """README 不再声称"无进程隔离"（审计 5-8）"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    with open(os.path.join(root, "README.md"), encoding="utf-8") as f:
        src = f.read()
    assert "无进程隔离" not in src
    assert "IsolatedPluginHost" in src or "子进程" in src
