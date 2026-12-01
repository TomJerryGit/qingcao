# -*- coding: utf-8 -*-
# ruff: noqa: F401, F403, F405
"""从 core/editor.py 拆出的 save 职责（v2.23 D1）。"""

from core.editor_common import *  # noqa: F401,F403
from core.editor_common import (  # noqa: F401
    _EOL_SPLIT_RE,
    _normalize_bytes,
    _trim_trailing_ws_keep_eol,
)


class EditorSaveMixin:
    def _draft_text(self) -> str:
        """供 `Document._save_draft` 取草稿正文（屏幕上的真实内容）"""
        try:
            return self.sc.text()
        except Exception:
            return ""

    def has_external_change(self) -> bool:
        """磁盘上的文件是否已被其它程序修改（相对上次读取/保存）。

        用于保存前拦截"静默覆盖别人的修改"。检查本身是 fail-safe 的
        （见 `LocalFileProvider.check_external_change`）。
        """
        provider = getattr(self.document, "provider", None)
        if provider is None or not hasattr(provider, "check_external_change"):
            return False
        try:
            return bool(provider.check_external_change())
        except Exception:
            return False

    def text_not_encodable(self) -> bool:
        """当前内容是否无法用文件编码无损表示。

        两种情况都会在保存时损坏原文件：
        * 打开时解码就产生了 U+FFFD（`_lossy_decode`）——写回即覆盖原字节；
        * 用户输入了当前编码无法表示的字符——`encode(errors='replace')`
          会把它写成 `?`。
        """
        provider = getattr(self.document, "provider", None)
        if provider is None:
            return False
        try:
            if getattr(provider, "_lossy_decode", False):
                return True
            if hasattr(provider, "can_encode"):
                return not provider.can_encode(self.sc.text())
        except Exception:
            return False
        return False

    def save_file(self, filepath: Optional[str] = None, force: bool = False,
                  allow_lossy_encoding: bool = False) -> bool:
        """
        保存文件。

        参数:
            filepath: 另存为路径
            force: 跳过"外部已修改"检查（用户已确认覆盖）
            allow_lossy_encoding: 允许以 `?` 替代无法表示的字符（用户已确认）

        返回:
            是否成功
        """
        try:
            # 获取文本
            text = self.sc.text()

            # 应用偏好设置：清理行尾空白和末尾换行
            # P8: 统一走 Preferences（原先裸 QSettings("QingCao","Editor")
            #     绕过了偏好层，默认值可能与 DEFAULTS 不一致）
            #
            # 审计 3-5：这两项默认**关闭** —— 普通保存不应改写用户文件的
            # 字节（裁掉 Markdown 行尾双空格、给无末尾换行的文件补一个）。
            prefs = self._prefs()
            trim_ws = False
            final_newline = False
            if prefs is not None:
                trim_ws = bool(prefs.get("trim_trailing_whitespace", False))
                final_newline = bool(prefs.get("insert_final_newline", False))

            if trim_ws:
                # ★ 修复（混合场景压测实测发现）：
                #   原实现 `[l.rstrip() for l in text.splitlines()]` +
                #   `'\n'.join(...)` 会**把每一行的行尾符统一改成 LF**：
                #     * `splitlines()` 把 CRLF / CR / LF 全部切开；
                #     * `'\n'.join()` 又全部用 LF 拼回。
                #   于是"打开一个混合换行（或 CRLF）文件、改一个字、保存"
                #   之后，**整个文件的行尾风格被悄悄改写**（实测
                #   `b'a\r\nb\nc\rd\r\n'` → `b'a\nb\nc\nd\n'`）。
                #   文本内容没错，但这是用户没要求的格式变更：
                #   git diff 会显示全文件改动，CRLF 项目会被整体污染。
                #
                #   现在只裁剪**行尾空白**，原样保留每行的行尾符号。
                text = _trim_trailing_ws_keep_eol(text)

            if final_newline:
                if text and not text.endswith(("\n", "\r")):
                    # 用文件当前的行尾风格补最后一个换行，避免造出混合换行
                    try:
                        eol = (
                            self.document.provider._eol if self.document.provider else "\n"
                        ) or "\n"
                    except Exception:
                        eol = "\n"
                    text += eol

            # ---- 保存前保护（数据完整性） ----
            provider = getattr(self.document, "provider", None)
            # 1) 外部修改：不静默覆盖别人写入的内容（另存为不受此限）
            if not filepath and not force and self.has_external_change():
                print("[EditorProxy] 保存中止：文件已被外部程序修改，等待用户选择覆盖/重载")
                return False
            # 2) 编码：不把无法表示的字符静默写成 '?' / U+FFFD
            if provider is not None and not allow_lossy_encoding:
                if getattr(provider, "_lossy_decode", False):
                    print("[EditorProxy] 保存中止：文件在当前编码下含非法字节（保存会丢原字节）")
                    return False
                if hasattr(provider, "can_encode") and not provider.can_encode(text):
                    print("[EditorProxy] 保存中止：当前编码无法表示部分字符（保存会写成 '?'）")
                    return False

            # 设置回编辑器（保持一致性）
            if text != self.sc.text():
                # 抑制 SCN_MODIFIED：否则这次**程序性**替换会被记成一次编辑，
                # 撤销命令的绝对位置随之偏移（审计 3-6）。
                prev_restoring = getattr(self, "_restoring", False)
                self._restoring = True
                try:
                    self.sc.setText(text)
                finally:
                    self._restoring = prev_restoring

                # 裁剪行尾空白 / 补末尾换行改变了缓冲区，既有撤销命令的
                # 绝对位置已失效。与其留一个会写出错乱内容的 Ctrl+Z，
                # 不如像"重载"一样清空撤销历史。
                try:
                    if getattr(self, "undo_manager", None) is not None:
                        self.undo_manager.clear()
                except Exception:
                    pass
                try:
                    from PyQt5.Qsci import QsciScintilla as _Qsci

                    self.sc.SendScintilla(_Qsci.SCI_EMPTYUNDOBUFFER)
                except Exception:
                    pass

            # 更新提供者内容（失败则拒绝写盘，避免把截断内容覆盖原文件）
            if not self._sync_content_to_provider(text):
                print("[EditorProxy] 保存中止：同步到 provider 失败，未写盘")
                return False

            # 保存
            success = self.document.save(filepath)

            if success:
                self._modified = False
                self.sc.setModified(False)

                # 注：另存为时 LSP URI 的更新由 `Document.filepath_changed`
                # 信号统一驱动（见 `_on_document_filepath_changed`），
                # 不在这里手动补 —— 这样无论从哪个入口保存都一致。

                # P0-2: 通知语言服务器已保存
                #
                # 修复（P0-7，实测确认）：这里原本**连着写了两遍**同一行
                # `self._notify_lsp_saved(filepath)`（连注释一起复制），
                # 于是每次 Ctrl+S 都会向语言服务器发**两次 didSave**。
                # 服务器可能因此重复触发保存钩子/重复诊断。
                self._notify_lsp_saved(filepath)

                # 删除草稿
                try:
                    self.document.delete_draft()
                except Exception:
                    pass

                self.modified_changed.emit(False)

                # 多实例（P0）：广播本次保存，让其它实例重载
                try:
                    from infrastructure.instance_broadcast import notify_file_saved

                    notify_file_saved(self.document.filepath or "")
                except Exception:
                    pass

                # 发射事件
                try:
                    bus.emit_event(
                        FileSavedEvent(
                            path=self.document.filepath or "",
                            size=self.document.meta.size,
                        )
                    )
                except Exception:
                    pass

            return success

        except Exception as e:
            print(f"[EditorProxy] 保存失败: {e}")
            import traceback

            traceback.print_exc()
            return False

    def _sync_content_to_provider(self, text: str) -> bool:
        """将编辑器内容同步到提供者。

        返回是否全部块写入成功。调用方（保存路径）必须检查返回值：
        旧的实现先写块、后更新 `_total_blocks`，而 `write_block` 会拒绝
        `block_id >= _total_blocks` 的块 —— 内容增长跨过块边界时新块被
        静默丢弃，随后的 `save()` 用 `read_all()` 把文件**截断**成旧长度并
        覆盖原文件，函数却仍返回成功。顺序必须与
        `core/document_core.py::_replace_full_content`（A5 修复）一致。
        """
        if not self.document.provider:
            return True

        provider = self.document.provider
        encoded = provider.encode(text)
        new_size = len(encoded)
        block_size = provider.block_size
        total_blocks = max(1, (new_size + block_size - 1) // block_size)

        # 清空旧脏块
        provider.clear_dirty()

        # 关键：先更新元数据，再写块。
        # write_block 会校验 `block_id < self._total_blocks`；元数据仍是旧值
        # 时（例如内容从 1 块变长到 2 块）新块会被**静默拒绝**。
        if hasattr(provider, "_total_blocks"):
            provider._total_blocks = total_blocks
        if hasattr(provider, "_size"):
            provider._size = new_size

        # 写入所有块（单块=小文件常见路径，直接写 block 0，省循环开销）
        failed = []
        if total_blocks == 1:
            if not provider.write_block(0, encoded):
                failed.append(0)
        else:
            for bid in range(total_blocks):
                start = bid * block_size
                end = min(start + block_size, new_size)
                if not provider.write_block(bid, encoded[start:end]):
                    failed.append(bid)

        if failed:
            # 不要静默成功：失败时清掉缓存，让下一次同步重试，
            # 保存路径会因此拒绝写盘，而不是写出截断文件。
            self._last_synced_text = None
            print(
                "[EditorProxy] 同步到 provider 失败，块被拒绝: %s（内容 %d 字节 / %d 块）"
                % (failed[:8], new_size, total_blocks)
            )
            return False

        self._last_synced_text = text
        return True
