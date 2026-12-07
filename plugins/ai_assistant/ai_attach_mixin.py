# -*- coding: utf-8 -*-
"""AI 对话的多文件附件上下文（v2.26.49 体验迭代）

职责：
  * 附件选择（按钮 / 拖拽）、可移除且可拖动排序的 chip、预算裁剪；
  * "附带当前文件"复选框与 prompt 组装；
  * 发送前摘要（附件 N + 当前文件 + 历史 M 轮 + 字符/token 粗估）；
  * 结果区折叠历史 / 清空显示 / 导出 Markdown；
  * 追问模板快捷按钮。

抽出 mixin 的原因：`ai_result_dialog.py` 有 900 行架构上限。
"""

from PyQt5.QtCore import QMimeData, Qt, QTimer
from PyQt5.QtGui import QDrag
from PyQt5.QtWidgets import (
    QApplication,
    QCheckBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QWidget,
)

from .ai_context import (
    MAX_CURRENT_CHARS,
    MAX_FILES,
    QUICK_PROMPTS,
    apply_quick_prompt,
    build_export_markdown,
    describe,
    elide,
    estimate_tokens,
    fold_text,
    format_attachments,
    format_current_file,
    load_attachment,
    merge_budget,
    move_item,
)


_MIME_ATTACH = "application/x-qc-attach-index"


class _AttachChip(QPushButton):
    """附件 chip：点击移除；按住拖动可排序。"""

    def __init__(self, owner, index, item):
        super().__init__("%s  ✕" % elide(item["name"], 18))
        self._owner = owner
        self._index = index
        self._press_pos = None
        self._dragging = False
        self.setFlat(True)
        self.setToolTip("%s（点击移除，拖动可排序）" % item.get("path", ""))
        self.setStyleSheet(
            "QPushButton { color:#9cdcfe; background:#2d2d2d; border:1px solid #3c3c3c;"
            " border-radius:9px; padding:1px 8px; font-size:11px; }"
            "QPushButton:hover { background:#3c3c3c; }"
        )
        self.clicked.connect(self._on_click)

    def _on_click(self):
        if self._dragging:
            self._dragging = False
            return
        self._owner._remove_attachment(self._index)

    def mousePressEvent(self, event):
        self._press_pos = event.pos()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._press_pos is None:
            return super().mouseMoveEvent(event)
        moved = (event.pos() - self._press_pos).manhattanLength()
        if moved < QApplication.startDragDistance():
            return super().mouseMoveEvent(event)
        self._dragging = True
        drag = QDrag(self)
        mime = QMimeData()
        mime.setData(_MIME_ATTACH, str(self._index).encode("ascii"))
        drag.setMimeData(mime)
        drag.exec_(Qt.MoveAction)


class _AttachBar(QWidget):
    """chip 容器：接受内部拖动并按落点计算目标索引。"""

    def __init__(self, owner):
        super().__init__()
        self._owner = owner
        self._chips = []

    def dragEnterEvent(self, event):
        if event.mimeData().hasFormat(_MIME_ATTACH):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event):
        if event.mimeData().hasFormat(_MIME_ATTACH):
            event.acceptProposedAction()

    def dropEvent(self, event):
        try:
            src = int(bytes(event.mimeData().data(_MIME_ATTACH)).decode("ascii"))
        except Exception:
            return
        x = event.pos().x()
        dst = max(0, len(self._chips) - 1)
        for index, chip in enumerate(self._chips):
            if x < chip.x() + chip.width() // 2:
                dst = index
                break
        self._owner._move_attachment(src, dst)
        event.acceptProposedAction()


class AttachmentMixin:
    """给 AIResultDialog 提供附件 / 发送摘要 / 结果区控制。"""

    # ---------- 初始化与控件 ----------
    def _init_attachments(self):
        self._attachments = []
        try:
            self.setAcceptDrops(True)
        except Exception:
            pass

    def _create_attach_button(self, row):
        self.attach_btn = QPushButton("📎")
        self.attach_btn.setToolTip(
            "附加参考文件（最多 %d 个、单文件 5 万字符，只读上下文）\n也可直接把文件拖进窗口" % MAX_FILES
        )
        self.attach_btn.clicked.connect(self._on_attach_files)
        self.attach_btn.setEnabled(False)
        row.addWidget(self.attach_btn)

    def _create_include_check(self, row):
        self.include_doc_check = QCheckBox("附带当前文件")
        self.include_doc_check.setChecked(True)
        self.include_doc_check.setToolTip("追问时自动带上当前编辑器全文（超过 2 万字符会截断）")
        self.include_doc_check.toggled.connect(self._schedule_send_hint)
        row.addWidget(self.include_doc_check)

    def _create_attach_bar(self, layout):
        self.attach_bar = _AttachBar(self)
        self._attach_layout = QHBoxLayout(self.attach_bar)
        self._attach_layout.setContentsMargins(2, 0, 2, 0)
        self._attach_layout.setSpacing(4)
        self._attach_layout.addStretch(1)
        self.attach_bar.setVisible(False)
        layout.addWidget(self.attach_bar)

    def _create_quick_templates(self, layout):
        row = QHBoxLayout()
        label = QLabel("模板：")
        label.setStyleSheet("color:#888; font-size:11px; padding-left:4px;")
        row.addWidget(label)
        for text in QUICK_PROMPTS:
            btn = QPushButton(text)
            btn.setFlat(True)
            btn.setCursor(Qt.PointingHandCursor)
            btn.setStyleSheet(
                "QPushButton { color:#9cdcfe; background:transparent; border:none; font-size:11px; }"
                "QPushButton:hover { text-decoration:underline; }"
            )
            btn.clicked.connect(lambda _=False, t=text: self._apply_quick_prompt(t))
            row.addWidget(btn)
        row.addStretch(1)
        layout.addLayout(row)

    def _apply_quick_prompt(self, text):
        edit = getattr(self, "follow_edit", None)
        if edit is None:
            return
        edit.setText(apply_quick_prompt(edit.text(), text))
        edit.setFocus()
        self._schedule_send_hint()

    def _create_send_hint(self, layout):
        self.send_hint_label = QLabel("")
        self.send_hint_label.setWordWrap(True)
        self.send_hint_label.setStyleSheet("color: #888; font-size: 11px; padding: 0 4px;")
        layout.addWidget(self.send_hint_label)
        self._hint_timer = QTimer(self)
        self._hint_timer.setSingleShot(True)
        self._hint_timer.setInterval(250)
        self._hint_timer.timeout.connect(self._update_send_hint)
        edit = getattr(self, "follow_edit", None)
        if edit is not None:
            edit.textChanged.connect(self._schedule_send_hint)
        multi = getattr(self, "multi_turn_check", None)
        if multi is not None:
            multi.toggled.connect(self._schedule_send_hint)
        self._update_send_hint()

    def _create_result_controls(self, btn_layout):
        self.fold_btn = QPushButton("🗂 折叠历史")
        self.fold_btn.setCheckable(True)
        self.fold_btn.setToolTip("只显示最近 2 段结果，便于阅读长对话")
        self.fold_btn.toggled.connect(self._render_result)
        btn_layout.addWidget(self.fold_btn)

        self.clear_view_btn = QPushButton("🧹 清空显示")
        self.clear_view_btn.setToolTip("只清空窗口显示，不影响对话上下文")
        self.clear_view_btn.clicked.connect(self._on_clear_view)
        btn_layout.addWidget(self.clear_view_btn)

        self.export_btn = QPushButton("💾 导出")
        self.export_btn.setToolTip("把当前对话导出为 Markdown")
        self.export_btn.clicked.connect(self._on_export_markdown)
        btn_layout.addWidget(self.export_btn)

    # ---------- 附件管理 ----------
    def _add_attachment_paths(self, paths):
        existing = {i["path"] for i in self._attachments}
        failed = []
        for path in paths:
            if len(self._attachments) >= MAX_FILES:
                failed.append("%s（已达上限 %d 个）" % (path, MAX_FILES))
                continue
            if path in existing:
                continue
            item = load_attachment(path)
            if item.get("error"):
                failed.append("%s（%s）" % (item["name"], item["error"]))
                continue
            self._attachments.append(item)
            existing.add(path)
        self._refresh_attach_label()
        if failed:
            QMessageBox.warning(self, "部分文件未附加", "\n".join(failed))

    def _on_attach_files(self):
        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "附加参考文件",
            "",
            "文本文件 (*.py *.txt *.md *.json *.c *.cpp *.h *.js *.ts *.html *.css);;所有文件 (*)",
        )
        if paths:
            self._add_attachment_paths(paths)

    def _refresh_attach_label(self):
        layout = getattr(self, "_attach_layout", None)
        bar = getattr(self, "attach_bar", None)
        if layout is not None and bar is not None:
            while layout.count():
                item = layout.takeAt(0)
                widget = item.widget()
                if widget is not None:
                    widget.deleteLater()
            chips = []
            for index, item in enumerate(self._attachments):
                chip = _AttachChip(self, index, item)
                chips.append(chip)
                layout.addWidget(chip)
            layout.addStretch(1)
            bar._chips = chips
            bar.setVisible(bool(self._attachments))
        self._schedule_send_hint()

    def _remove_attachment(self, index):
        try:
            del self._attachments[index]
        except Exception:
            return
        self._refresh_attach_label()

    def _move_attachment(self, src, dst):
        new = move_item(self._attachments, src, dst)
        if new == self._attachments:
            return
        self._attachments = new
        self._refresh_attach_label()

    def _clear_attachments(self):
        self._attachments = []
        try:
            self._refresh_attach_label()
        except Exception:
            pass

    # ---------- 拖拽 ----------
    def dragEnterEvent(self, event):
        md = event.mimeData() if event is not None else None
        try:
            if md is not None and md.hasUrls() and any(u.isLocalFile() for u in md.urls()):
                event.acceptProposedAction()
                return
        except Exception:
            pass
        event.ignore()

    def dropEvent(self, event):
        paths = []
        try:
            paths = [u.toLocalFile() for u in event.mimeData().urls() if u.isLocalFile()]
        except Exception:
            paths = []
        if paths:
            self._add_attachment_paths(paths)
            event.acceptProposedAction()

    # ---------- prompt 组装 ----------
    def _build_follow_prompt(self, question: str) -> str:
        parts = []
        attachments = format_attachments(merge_budget(getattr(self, "_attachments", [])))
        if attachments:
            parts.append(attachments)
        if self._include_current_file():
            block = self._current_file_block()
            if block:
                parts.append(block)
        code = getattr(self, "_code_context", "") or ""
        if code.strip():
            parts.append("最初分析的代码：\n```\n%s\n```" % code)
        parts.append(question)
        return "\n\n".join(parts)

    def _include_current_file(self):
        check = getattr(self, "include_doc_check", None)
        try:
            return bool(check.isChecked()) if check is not None else True
        except Exception:
            return True

    def _current_file_block(self):
        provider = getattr(self, "_doc_text_provider", None)
        if not callable(provider):
            return ""
        try:
            text, filepath = provider()
        except Exception:
            return ""
        text = (text or "").strip()
        if not text:
            return ""
        if text == (getattr(self, "_code_context", "") or "").strip():
            return ""
        path = str(filepath or "").replace("\\", "/")
        name = elide(path.rsplit("/", 1)[-1] or "当前文件", 24)
        return format_current_file(name, text)

    # ---------- 发送摘要 ----------
    def _schedule_send_hint(self, *_args):
        timer = getattr(self, "_hint_timer", None)
        if timer is not None:
            timer.start()

    def _update_send_hint(self):
        label = getattr(self, "send_hint_label", None)
        if label is None:
            return
        att = merge_budget(getattr(self, "_attachments", []))
        att_chars = sum(i["chars"] for i in att)
        doc_on = False
        doc_chars = 0
        if self._include_current_file():
            size_provider = getattr(self, "_doc_size_provider", None)
            if callable(size_provider):
                try:
                    size, _path = size_provider()
                    doc_on = bool(size)
                    doc_chars = min(int(size or 0), MAX_CURRENT_CHARS)
                except Exception:
                    doc_on = False
            else:
                doc_on = callable(getattr(self, "_doc_text_provider", None))
        code_chars = len(getattr(self, "_code_context", "") or "")
        question = getattr(self, "follow_edit", None)
        q_chars = len(question.text()) if question is not None else 0
        rounds = 0
        hist_chars = 0
        multi = getattr(self, "multi_turn_check", None)
        use_hist = True if multi is None else bool(multi.isChecked())
        client = getattr(self, "_client", None)
        hist = getattr(client, "_history", None) if client is not None else None
        if use_hist and isinstance(hist, list):
            rounds = len(hist) // 2
            for msg in hist:
                try:
                    hist_chars += len(str(msg.get("content", "")))
                except Exception:
                    continue
        total = att_chars + doc_chars + code_chars + q_chars + hist_chars
        parts = [
            "附件 %d 个" % len(att),
            "当前文件 %s" % ("✓" if doc_on else "—"),
            "历史 %d 轮" % rounds,
        ]
        label.setText(
            "将发送：%s · 约 %s 字符（≈%s tokens）"
            % (" · ".join(parts), format(total, ","), format(estimate_tokens(total), ","))
        )

    # ---------- 结果区 ----------
    def _render_result(self, *_args):
        text = getattr(self, "_result_text", "") or ""
        fold = getattr(self, "fold_btn", None)
        if fold is not None:
            try:
                if fold.isChecked():
                    text = fold_text(text, 2)
            except Exception:
                pass
        try:
            if text:
                self.browser.setMarkdown(text)
            else:
                self.browser.clear()
        except Exception:
            self.browser.setPlainText(text)

    def _on_clear_view(self):
        self._result_text = ""
        self._chunk_buf = ""
        self._chunk_start = None
        try:
            self.browser.clear()
        except Exception:
            pass
        for name in ("copy_btn", "replace_btn", "insert_btn", "diff_btn"):
            btn = getattr(self, name, None)
            if btn is not None:
                btn.setEnabled(False)

    # ---------- 导出 ----------
    def _write_export(self, path):
        import datetime

        md = build_export_markdown(
            title=getattr(self, "_action_title", "") or "AI 对话",
            body=getattr(self, "_result_text", "") or "",
            attachments=getattr(self, "_attachments", []),
            code_context=getattr(self, "_code_context", "") or "",
            created=datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        )
        with open(path, "w", encoding="utf-8") as f:
            f.write(md)
        return path

    def _on_export_markdown(self):
        body = getattr(self, "_result_text", "") or ""
        if not body.strip():
            QMessageBox.information(self, "无可导出内容", "当前会话为空。")
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "导出对话", "ai-conversation.md", "Markdown (*.md);;所有文件 (*)"
        )
        if not path:
            return
        if not path.lower().endswith(".md"):
            path += ".md"
        try:
            self._write_export(path)
        except Exception as e:  # noqa: BLE001 - 导出失败用弹窗反馈
            QMessageBox.warning(self, "导出失败", str(e))
            return
        try:
            self.status_label.setText("已导出：%s" % path)
        except Exception:
            pass
