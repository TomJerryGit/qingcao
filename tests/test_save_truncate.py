# -*- coding: utf-8 -*-
"""P0-1 回归测试：保存后必须截断，不能残留旧字节（数据损坏）

修复前 `LocalFileProvider._save_dirty_blocks` 只按块 seek+write，
从不 truncate。把 55 890 字节的文件删到 12 字节后保存，文件仍是
55 890 字节（新内容 + 旧尾部），重开编辑器会看到"删掉的内容又回来了"。
"""

import os

import pytest


@pytest.fixture()
def provider_cls():
    from core.content_provider import LocalFileProvider

    return LocalFileProvider


def _write(path, text, encoding="utf-8"):
    with open(path, "w", encoding=encoding, newline="") as f:
        f.write(text)


def _read_bytes(path):
    with open(path, "rb") as f:
        return f.read()


class TestSaveTruncates:
    """内容变短时文件必须被截断"""

    def test_shrink_through_document_save(self, qapp, tmp_path):
        """端到端：Document.set_text(短) + save() 后文件等于短内容"""
        from core.document import Document

        p = tmp_path / "demo.py"
        original = "".join("print('line %d')\n" % i for i in range(3000))
        _write(str(p), original)
        assert os.path.getsize(str(p)) == len(original.encode("utf-8"))

        doc = Document()
        try:
            assert doc.open(str(p))
            doc.set_text("print('hi')\n")
            assert doc.save() is True
        finally:
            doc.close()

        raw = _read_bytes(str(p))
        assert raw == b"print('hi')\n", "保存后文件残留旧字节：实际 %d 字节" % len(raw)

    def test_shrink_then_grow_then_shrink(self, qapp, tmp_path):
        """反复变短/变长都必须正确"""
        from core.document import Document

        p = tmp_path / "cycle.txt"
        _write(str(p), "A" * 50000)

        for text in ("short\n", "B" * 70000, "tiny\n"):
            doc = Document()
            try:
                assert doc.open(str(p))
                doc.set_text(text)
                assert doc.save() is True
            finally:
                doc.close()
            assert _read_bytes(str(p)) == text.encode("utf-8")

    def test_provider_save_truncates(self, provider_cls, tmp_path):
        """直接使用 provider：写短块后 save 必须截断"""
        p = tmp_path / "t.txt"
        _write(str(p), "A" * 100000)

        prov = provider_cls()
        try:
            prov.open(str(p))
            assert prov.size == 100000
            prov.write_block(0, b"BBBBBBBBBB")
            prov._total_blocks = 1
            prov._size = 10
            assert prov.save() is True
            assert os.path.getsize(str(p)) == 10
            assert _read_bytes(str(p)) == b"BBBBBBBBBB"
        finally:
            prov.close()

    def test_reopen_reads_short_content(self, qapp, tmp_path):
        """重开后读到的就是短内容，没有旧尾部"""
        from core.document import Document

        p = tmp_path / "reopen.py"
        _write(str(p), "old line\n" * 5000)

        doc = Document()
        try:
            doc.open(str(p))
            doc.set_text("new\n")
            doc.save()
        finally:
            doc.close()

        doc2 = Document()
        try:
            assert doc2.open(str(p))
            assert doc2.get_text() == "new\n"
        finally:
            doc2.close()

    def test_save_as_truncates(self, qapp, tmp_path):
        """另存为到已存在的长文件也必须被完全覆盖"""
        from core.document import Document

        src = tmp_path / "src.txt"
        dst = tmp_path / "dst.txt"
        _write(str(src), "x = 1\n")
        _write(str(dst), "OLDLONG" * 5000)

        doc = Document()
        try:
            doc.open(str(src))
            doc.set_text("short\n")
            assert doc.save(str(dst)) is True
        finally:
            doc.close()

        assert _read_bytes(str(dst)) == b"short\n"

    def test_empty_file_still_savable(self, provider_cls, tmp_path):
        """空文件写入内容后保存"""
        p = tmp_path / "empty.txt"
        p.write_bytes(b"")

        prov = provider_cls()
        try:
            prov.open(str(p))
            prov.write_block(0, b"new\n")
            assert prov.save() is True
            assert _read_bytes(str(p)) == b"new\n"
        finally:
            prov.close()


class TestSaveGrowthAcrossBlocks:
    """内容增长跨块边界时不得截断（P0 回归，见审计报告 P0-1）

    旧实现 `EditorProxy._sync_content_to_provider()` **先写块、后更新**
    `_total_blocks`；而 `write_block()` 会拒绝 `block_id >= _total_blocks`
    的块，返回值又无人检查。于是"2 块 → 3 块"时第 3 块被静默丢弃，
    随后的 `save()` 用 `read_all()` 拼出旧长度，把文件**原子地**覆盖成
    截断版本，`save_file()` 仍返回 True。

    >8 MiB 的文件逐键同步被关闭（`_provider_sync_max_bytes`），保存是唯一
    同步点，因此这条路径对真实用户可达。本用例把该阈值置 0 来等价模拟，
    无需真的创建 8 MiB 文件。
    """

    BLOCK = 64 * 1024

    def test_growth_through_editor_save_keeps_all_bytes(self, qapp, tmp_path):
        from PyQt5.Qsci import QsciScintilla

        from core.document import Document
        from core.editor import EditorProxy

        block = self.BLOCK
        p = tmp_path / "grow.log"
        p.write_bytes(b"a" * (2 * block))

        sc = QsciScintilla()
        sc.setUtf8(True)
        proxy = EditorProxy(sc, Document())
        try:
            assert proxy.open_file(str(p)) is True

            # 等价模拟 >8 MiB 文件：逐键同步整体关闭，保存成为唯一同步点
            proxy._provider_sync_max_bytes = 0

            new_text = "a" * (2 * block) + "b" * (block - 1) + "\n"
            sc.setText(new_text)
            assert proxy.save_file() is True

            expected = new_text.encode("utf-8")
            size = p.stat().st_size
            assert size == len(expected), (
                "保存后文件被截断：实际 %d 字节，期望 %d 字节（P0-1 回归）"
                % (size, len(expected))
            )
            assert _read_bytes(str(p)) == expected
        finally:
            proxy.close()


class TestSaveSafetyGuards:
    """保存前的数据完整性保护（3-2 外部修改 / 3-1 编码丢失）"""

    def _open_proxy(self, path):
        from PyQt5.Qsci import QsciScintilla

        from core.document import Document
        from core.editor import EditorProxy

        sc = QsciScintilla()
        sc.setUtf8(True)
        proxy = EditorProxy(sc, Document())
        assert proxy.open_file(str(path)) is True
        return proxy

    def test_save_blocked_after_external_change(self, qapp, tmp_path):
        """磁盘文件被外部改写后，普通保存必须被拒绝且不覆盖（3-2）"""
        import time

        p = tmp_path / "ext.txt"
        p.write_text("original\n", encoding="utf-8")
        proxy = self._open_proxy(p)
        try:
            proxy.sc.setText("my edit\n")

            time.sleep(0.02)  # 确保 mtime 可见变化
            p.write_text("external change\n", encoding="utf-8")

            assert proxy.has_external_change() is True
            assert proxy.save_file() is False, "外部已修改时不应静默覆盖"
            assert p.read_text(encoding="utf-8") == "external change\n"

            # 用户确认覆盖后才允许写
            assert proxy.save_file(force=True) is True
            assert p.read_text(encoding="utf-8") == "my edit\n"
        finally:
            proxy.close()

    def test_save_blocked_when_decode_was_lossy(self, qapp, tmp_path):
        """打开时解码就有损（含非法字节），保存不得把 U+FFFD 写回（3-1）"""
        p = tmp_path / "bad.txt"
        p.write_bytes(b"abc\xff\n")
        proxy = self._open_proxy(p)
        try:
            provider = proxy.document.provider
            provider._lossy_decode = True  # 等价于打开时检出非法字节
            proxy.sc.setText("changed\n")

            before = p.read_bytes()
            assert proxy.text_not_encodable() is True
            assert proxy.save_file() is False
            assert p.read_bytes() == before, "被阻止的保存不应改动磁盘"

            # 用户确认后才允许按替换字符写
            assert proxy.save_file(allow_lossy_encoding=True) is True
            assert p.read_bytes() == b"changed\n"
        finally:
            proxy.close()

    def test_provider_can_encode_detects_unrepresentable_chars(self, tmp_path):
        """编码无法表示新输入字符时必须能被检出（3-1）"""
        from core.content_provider_local import LocalFileProvider

        p = tmp_path / "latin.txt"
        p.write_bytes("café\n".encode("latin-1"))

        prov = LocalFileProvider()
        assert prov.open(str(p), encoding="latin-1", detect_encoding=False) is True
        try:
            assert prov.can_encode("café") is True
            assert prov.can_encode("中文") is False
            assert prov._lossy_decode is False
        finally:
            prov.close()

    def test_save_trim_clears_stale_undo(self, qapp, tmp_path, monkeypatch):
        """保存时程序性裁剪行尾空白后，撤销历史必须清空（审计 3-6）

        否则既有撤销命令的绝对位置全部偏移，保存后按 Ctrl+Z
        会得到错乱文本、再保存就落盘。
        """
        p = tmp_path / "trail.txt"
        p.write_text("a\n", encoding="utf-8")
        proxy = self._open_proxy(p)

        # 审计 3-5 之后裁剪默认关闭，这里显式开启以覆盖该代码路径
        class _Prefs:
            def get(self, key, default=None):
                if key in ("trim_trailing_whitespace", "insert_final_newline"):
                    return True
                return default

        monkeypatch.setattr(proxy, "_prefs", lambda: _Prefs())
        try:
            sc = proxy.sc
            sc.setText("a   \nb   \n")
            sc.SendScintilla(sc.SCI_INSERTTEXT, len(sc.text()), b"c\n")
            assert proxy.undo_manager.can_undo() is True

            assert proxy.save_file() is True
            assert sc.text() == "a\nb\nc\n", "保存应裁掉行尾空白"
            assert proxy.undo_manager.can_undo() is False, "程序性改动后撤销历史应清空"
        finally:
            proxy.close()

    def test_save_keeps_bytes_by_default(self, qapp, tmp_path):
        """默认保存不得改写字节：不裁行尾空白、不补末尾换行（审计 3-5）"""
        p = tmp_path / "keep.txt"
        p.write_bytes(b"a   \nb")
        proxy = self._open_proxy(p)
        try:
            proxy.sc.setText("a   \nb\nc")
            assert proxy.save_file() is True
            assert p.read_bytes() == b"a   \nb\nc", "默认保存不应裁剪空白或补换行"
        finally:
            proxy.close()


def test_trim_defaults_are_off():
    """两项"保存时改写字节"的默认值必须是关闭（审计 3-5）"""
    from app.preferences import DEFAULTS

    assert DEFAULTS["trim_trailing_whitespace"] is False
    assert DEFAULTS["insert_final_newline"] is False
