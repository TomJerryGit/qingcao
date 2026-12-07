# -*- coding: utf-8 -*-
"""AI 对话的附加文件上下文（v2.26.49 体验迭代）

设计要点：
  * 只做"读文件 + 裁剪 + 拼进 prompt"，不保存、不上传；
  * 明确上限，避免把整仓库塞进 prompt 烧 token 或撑爆请求；
  * 失败（编码/权限/不存在）不抛异常，返回带 error 的条目并跳过。
"""

import os


MAX_FILES = 5
MAX_FILE_CHARS = 50_000
MAX_TOTAL_CHARS = 200_000


def load_attachment(path, limit=MAX_FILE_CHARS):
    """读取一个文件作为上下文。

    返回 {"name", "path", "text", "truncated", "chars", "error"}；
    失败时 text 为空、error 有说明（调用方只跳过即可）。
    """
    item = {
        "name": os.path.basename(str(path)),
        "path": str(path),
        "text": "",
        "truncated": False,
        "chars": 0,
        "error": "",
    }
    try:
        with open(path, "rb") as f:
            raw = f.read(limit * 4 + 4)  # 留出多字节余量（按字符截断已足够）
        text = raw.decode("utf-8", "replace")
    except Exception as e:  # noqa: BLE001 - 读不到就返回错误，不中断对话
        item["error"] = "%s: %s" % (type(e).__name__, e)
        return item
    if len(text) > limit:
        text = text[:limit]
        item["truncated"] = True
    item["text"] = text
    item["chars"] = len(text)
    return item


def merge_budget(items, max_total=MAX_TOTAL_CHARS):
    """按总字符数上限裁剪（超出时从后面的文件开始整体丢弃）。"""
    out = []
    used = 0
    for item in items:
        if not item.get("text"):
            continue
        if used + item["chars"] > max_total:
            break
        out.append(item)
        used += item["chars"]
    return out


def format_attachments(items):
    """把附件拼成 prompt 片段；没有可用附件时返回空串。"""
    usable = [i for i in items if i.get("text")]
    if not usable:
        return ""
    parts = ["以下是用户附加的参考文件（只读上下文，不要修改）："]
    for i in usable:
        note = "（已截断）" if i.get("truncated") else ""
        parts.append("### %s%s\n```\n%s\n```" % (i["name"], note, i["text"]))
    return "\n\n".join(parts)


def describe(items):
    """给 UI 用的一行描述。"""
    usable = [i for i in items if i.get("text")]
    if not usable:
        return ""
    names = []
    for i in usable[:MAX_FILES]:
        names.append(i["name"] + ("（截断）" if i.get("truncated") else ""))
    total = sum(i["chars"] for i in usable)
    return "已附加 %d 个文件（%d 字符）：%s" % (len(usable), total, "、".join(names))


MAX_CURRENT_CHARS = 20_000


def elide(name, limit=20):
    """文件名过长时保留头尾（UI chip 用）。"""
    text = str(name or "")
    if len(text) <= limit:
        return text
    head = max(4, limit // 2 - 1)
    tail = max(3, limit - head - 1)
    return text[:head] + "…" + text[-tail:]


def format_current_file(name, text, limit=MAX_CURRENT_CHARS):
    """把"当前文件"拼成 prompt 片段（自动截断）。"""
    body = (text or "").strip()
    if not body:
        return ""
    note = ""
    if len(body) > limit:
        body = body[:limit]
        note = "（已截断）"
    return "当前文件 %s%s：\n```\n%s\n```" % (name, note, body)


def fold_text(text, keep_sections=2):
    """折叠历史：只保留最后 N 段（用 `---` 分段），并提示折叠了多少段。"""
    body = text or ""
    parts = body.split("\n\n---\n\n")
    if len(parts) <= keep_sections:
        return body
    hidden = len(parts) - keep_sections
    kept = "\n\n---\n\n".join(parts[-keep_sections:])
    return "…（已折叠更早的 %d 段；取消勾选「折叠历史」可展开）…\n\n" % hidden + kept


def estimate_tokens(chars):
    """粗估 token 数（中英混合按 2 字符 ≈ 1 token，仅用于提示）。"""
    return max(0, round((chars or 0) / 2.0))


# 追问模板（点击填入输入框，用户可再编辑后发送）
QUICK_PROMPTS = [
    "请更简洁一些",
    "请加中文注释",
    "请补充单元测试",
    "请解释这样改的原因",
    "请给出一个使用示例",
]


def apply_quick_prompt(current, template):
    """模板按钮的填充语义：已有内容则追加，避免覆盖用户输入。"""
    text = (template or "").strip()
    if not text:
        return current or ""
    base = (current or "").strip()
    if not base:
        return text
    if base.endswith(text):
        return base
    return base + "\n" + text


def build_export_markdown(title, body, attachments=None, code_context=None, created=""):
    """把一次 AI 会话导出为 Markdown（标题 + 元信息 + 正文 + 附件清单）。"""
    lines = ["# %s" % (title or "AI 对话"), ""]
    if created:
        lines.append("- 导出时间：%s" % created)
    items = [i for i in (attachments or []) if i.get("name")]
    if items:
        names = "、".join(
            "%s%s" % (i["name"], "（截断）" if i.get("truncated") else "") for i in items
        )
        lines.append("- 附加参考文件：%s" % names)
    code = (code_context or "").strip()
    if code:
        lines.append("- 最初分析代码：%d 字符" % len(code))
    lines += ["", "---", "", body or "（无内容）", ""]
    return "\n".join(lines)


def move_item(items, src, dst):
    """把列表元素从 src 移到 dst（越界时原样返回）。"""
    data = list(items)
    if src == dst or not data:
        return data
    if not (0 <= src < len(data)) or not (0 <= dst < len(data)):
        return data
    item = data.pop(src)
    data.insert(dst, item)
    return data
