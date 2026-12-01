# -*- coding: utf-8 -*-
"""草稿文件路径与读取（从 document_core 抽出，用于控制单文件规模）

`Document` 上的同名方法只是薄封装，保留对外 API（`Document._draft_dir()`
/ `read_draft()` / `list_drafts()`），便于测试与既有调用点继续使用。
"""

import hashlib
import os
from typing import Optional


# 未命名文档序号（进程内递增）：保证每个未命名标签的草稿文件名唯一。
# 原先固定 `untitled_0`，同时开多个未命名标签会互相覆盖草稿。
UNTITLED_SEQ = iter(range(1, 1 << 30))


def draft_dir() -> str:
    """草稿目录（**绝对路径**，全模块唯一来源）

    缺陷背景（已核实）：原先 `_save_draft` 与 `delete_draft` 各自拼一份
    相对路径 `<仓库>/backup/drafts`，而 `main.py` 的 ensure_directories
    建的是 `<DATA_DIR>/drafts`（即 `data/drafts`）—— 两套路径互不相认。
    改为统一走应用根目录。
    """
    try:
        from infrastructure.plugin_loader import app_root_dir

        base = app_root_dir()
    except Exception:  # pragma: no cover
        base = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, "backup", "drafts")


def draft_name(filepath: Optional[str]) -> str:
    """由文件路径推导草稿文件名（无路径时返回空串）"""
    if not filepath:
        return ""
    return hashlib.md5(filepath.encode("utf-8")).hexdigest()[:16] + ".draft"


def read_draft(path: str):
    """读取草稿文件，返回 (原文路径, 正文)；无法解析时返回 (None, None)

    格式（由 `Document._save_draft` 写入）::

        # QingCao Draft
        # Original: <路径或 (未命名)>
        # Saved: <ISO 时间>
        # Encoding: <编码>
        # ---
        <正文>
    """
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            head = [f.readline() for _ in range(5)]
            text = f.read()
    except Exception:
        return None, None

    if not head or not head[0].startswith("# QingCao Draft"):
        return None, None

    original = ""
    for line in head[1:4]:
        if line.startswith("# Original:"):
            original = line.split(":", 1)[1].strip()
    if original == "(未命名)":
        original = ""
    return original, text


def list_drafts(directory: Optional[str] = None) -> list:
    """列出所有草稿，返回 [(路径, 原文路径, 正文, mtime)]（按时间倒序）

    `directory` 允许调用方传入（`Document.list_drafts` 会传入
    `cls._draft_dir()`，这样测试 monkeypatch 目录仍然生效）。
    """
    out = []
    d = directory or draft_dir()
    if not os.path.isdir(d):
        return out
    for name in os.listdir(d):
        if not name.endswith(".draft"):
            continue
        p = os.path.join(d, name)
        original, text = read_draft(p)
        if text is None:
            continue
        try:
            mt = os.path.getmtime(p)
        except OSError:
            mt = 0.0
        out.append((p, original or "", text, mt))
    out.sort(key=lambda item: item[3], reverse=True)
    return out
