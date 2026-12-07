# -*- coding: utf-8 -*-
"""AI 对话附加文件上下文（多文件）

⚠ 不要在模块顶层 import 插件包：pytest 在**收集阶段**就会导入测试模块，
那时 conftest 的 QSettings 隔离 fixture 还没生效，插件包会绑定真实注册表，
导致后续插件设置类测试出现顺序相关失败（实测 `assert 'true' is True`）。
这里用 autouse fixture 在测试运行时再导入并注入模块级名字。
"""

import os

import pytest


MAX_FILE_CHARS = None
describe = None
format_attachments = None
load_attachment = None
merge_budget = None


@pytest.fixture(autouse=True)
def _lazy_ai_context_imports():
    global MAX_FILE_CHARS, describe, format_attachments, load_attachment, merge_budget
    from plugins.ai_assistant import ai_context as ctx

    MAX_FILE_CHARS = ctx.MAX_FILE_CHARS
    describe = ctx.describe
    format_attachments = ctx.format_attachments
    load_attachment = ctx.load_attachment
    merge_budget = ctx.merge_budget
    yield


def _write(tmp_path, name, text):
    p = os.path.join(str(tmp_path), name)
    with open(p, "w", encoding="utf-8") as f:
        f.write(text)
    return p


def test_load_attachment_reads_and_reports(tmp_path):
    p = _write(tmp_path, "a.py", "print('hi')\n")
    item = load_attachment(p)
    assert item["error"] == ""
    assert item["name"] == "a.py"
    assert "print('hi')" in item["text"]
    assert item["chars"] == len(item["text"])
    assert item["truncated"] is False


def test_load_attachment_truncates(tmp_path):
    p = _write(tmp_path, "big.txt", "x" * (MAX_FILE_CHARS + 100))
    item = load_attachment(p)
    assert item["truncated"] is True
    assert item["chars"] == MAX_FILE_CHARS


def test_load_attachment_missing_file_returns_error(tmp_path):
    item = load_attachment(os.path.join(str(tmp_path), "nope.py"))
    assert item["text"] == ""
    assert item["error"]


def test_merge_budget_drops_overflow():
    items = [
        {"text": "a" * 60_000, "chars": 60_000, "name": "a"},
        {"text": "b" * 60_000, "chars": 60_000, "name": "b"},
        {"text": "c" * 60_000, "chars": 60_000, "name": "c"},
        {"text": "d" * 60_000, "chars": 60_000, "name": "d"},
    ]
    kept = merge_budget(items, max_total=150_000)
    assert [i["name"] for i in kept] == ["a", "b"]


def test_format_attachments_and_describe(tmp_path):
    p1 = _write(tmp_path, "one.py", "def f():\n    return 1\n")
    p2 = _write(tmp_path, "two.md", "# 标题\n内容\n")
    items = [load_attachment(p1), load_attachment(p2)]
    text = format_attachments(items)
    assert "参考文件" in text
    assert "one.py" in text and "two.md" in text
    assert "def f():" in text
    line = describe(items)
    assert "2 个文件" in line
    assert "one.py" in line and "two.md" in line


def test_empty_attachments_render_nothing():
    assert format_attachments([]) == ""
    assert describe([]) == ""


def test_elide_and_format_current_file():
    from plugins.ai_assistant.ai_context import elide, format_current_file

    assert elide("short.py", 20) == "short.py"
    long_name = "a" * 40 + ".py"
    out = elide(long_name, 20)
    assert len(out) <= 21 and out.endswith(".py")

    block = format_current_file("x.py", "print(1)\n")
    assert "当前文件 x.py" in block
    assert "print(1)" in block
    assert format_current_file("x.py", "") == ""

    huge = format_current_file("big.py", "y" * 30_000)
    assert "（已截断）" in huge
    assert len(huge) < 30_000


def test_follow_prompt_includes_current_file_and_dedupes():
    from plugins.ai_assistant.ai_attach_mixin import AttachmentMixin

    class _Dlg(AttachmentMixin):
        pass

    dlg = _Dlg()
    dlg._init_attachments()
    dlg._code_context = "orig code"
    dlg.include_doc_check = None  # 视为"勾选"
    dlg._doc_text_provider = lambda: ("current body", "C:\\proj\\a.py")
    prompt = dlg._build_follow_prompt("请解释")
    assert "当前文件 a.py" in prompt
    assert "current body" in prompt
    assert "orig code" in prompt
    assert prompt.rstrip().endswith("请解释")

    # 当前文件与最初分析代码相同 → 不重复附上
    dlg._doc_text_provider = lambda: ("orig code", "C:\\proj\\a.py")
    prompt2 = dlg._build_follow_prompt("q")
    assert "当前文件" not in prompt2


def test_fold_text_keeps_last_sections():
    from plugins.ai_assistant.ai_context import fold_text

    text = "A\n\n---\n\nB\n\n---\n\nC\n\n---\n\nD"
    folded = fold_text(text, keep_sections=2)
    assert "已折叠更早的 2 段" in folded
    assert folded.rstrip().endswith("D")
    assert "B" not in folded.split("已折叠")[0]

    assert fold_text("only one") == "only one"
    assert fold_text(text, keep_sections=10) == text


def test_estimate_tokens_rounds():
    from plugins.ai_assistant.ai_context import estimate_tokens

    assert estimate_tokens(0) == 0
    assert estimate_tokens(2) == 1
    assert estimate_tokens(201) == 100


def test_quick_prompts_and_apply():
    from plugins.ai_assistant.ai_context import QUICK_PROMPTS, apply_quick_prompt

    assert QUICK_PROMPTS and all(isinstance(p, str) and p for p in QUICK_PROMPTS)
    assert apply_quick_prompt("", "更简洁") == "更简洁"
    assert apply_quick_prompt("已有问题", "加注释") == "已有问题\n加注释"
    # 重复点击同一模板不重复追加
    assert apply_quick_prompt("已有问题\n加注释", "加注释") == "已有问题\n加注释"


def test_build_export_markdown():
    from plugins.ai_assistant.ai_context import build_export_markdown

    items = [{"name": "a.py", "truncated": False}, {"name": "b.md", "truncated": True}]
    md = build_export_markdown(
        "解释函数",
        "正文内容",
        attachments=items,
        code_context="def f(): pass",
        created="2026-12-07",
    )
    assert md.startswith("# 解释函数")
    assert "2026-12-07" in md
    assert "a.py" in md and "b.md（截断）" in md
    assert "13 字符" in md
    assert "正文内容" in md


def test_move_item_reorder():
    from plugins.ai_assistant.ai_context import move_item

    assert move_item(["a", "b", "c"], 0, 2) == ["b", "c", "a"]
    assert move_item(["a", "b", "c"], 2, 0) == ["c", "a", "b"]
    assert move_item(["a", "b"], 5, 0) == ["a", "b"]


def test_dialog_attach_chips_hint_fold_clear(qapp, tmp_path):
    """对话框冒烟：附件 chip、排序、发送摘要、模板、折叠、清空、导出。"""
    from plugins.ai_assistant import AIResultDialog

    p1 = tmp_path / "a.py"
    p1.write_text("print('a')\n", encoding="utf-8")
    p2 = tmp_path / "b.py"
    p2.write_text("print('b')\n", encoding="utf-8")

    dlg = AIResultDialog("t", None, True, None)
    dlg._add_attachment_paths([str(p1), str(p2)])
    dlg._update_send_hint()
    assert [i["name"] for i in dlg._attachments] == ["a.py", "b.py"]
    assert "附件 2 个" in dlg.send_hint_label.text()

    # 拖动排序：把 a 移到 b 之后
    dlg._move_attachment(0, 1)
    assert [i["name"] for i in dlg._attachments] == ["b.py", "a.py"]

    dlg._remove_attachment(0)
    dlg._update_send_hint()
    assert [i["name"] for i in dlg._attachments] == ["a.py"]
    assert "附件 1 个" in dlg.send_hint_label.text()

    # 模板快捷按钮填充
    dlg._apply_quick_prompt("请更简洁一些")
    assert dlg.follow_edit.text() == "请更简洁一些"
    dlg._apply_quick_prompt("请补充单元测试")
    assert "请更简洁一些" in dlg.follow_edit.text()
    assert "请补充单元测试" in dlg.follow_edit.text()

    dlg._result_text = "A\n\n---\n\nB\n\n---\n\nC"
    dlg.fold_btn.setChecked(True)
    assert "已折叠更早的 1 段" in dlg.browser.toPlainText()
    dlg.fold_btn.setChecked(False)

    # 导出 Markdown
    out = tmp_path / "conv.md"
    dlg._write_export(str(out))
    text = out.read_text(encoding="utf-8")
    assert text.startswith("# t") or text.startswith("# ")
    assert "a.py" in text
    assert "C" in text

    dlg._on_clear_view()
    assert dlg._result_text == ""
    assert dlg.browser.toPlainText().strip() == ""
    dlg.deleteLater()
