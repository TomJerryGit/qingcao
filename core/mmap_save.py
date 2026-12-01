# -*- coding: utf-8 -*-
"""mmap 增量保存（v2.19 M1）：等长字节替换 + 区间级 journal 备份/恢复

默认关闭（灰度）：
    环境变量 QINGCAO_MMAP_SAVE=1 或 QSettings("QingCao","Editor")
    .mmap_incremental_save = true 时启用；
    QINGCAO_MMAP_SAVE_MIN_MB 可覆盖最小文件阈值（默认 10MB，测试用）。
"""

import hashlib
import io
import os
import struct
import time


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_MIN_MB = 10.0
JOURNAL_REL = os.path.join("data", "edit_journal")
MAGIC = b"QCJ1"        # 旧格式：无原路径，已不再写入（仅兼容读取）
MAGIC2 = b"QCJ2"       # 新格式：头部带原文件绝对路径
_CHUNK = 1 << 16


def min_bytes():
    try:
        mb = float(os.environ.get("QINGCAO_MMAP_SAVE_MIN_MB", DEFAULT_MIN_MB))
    except Exception:
        mb = DEFAULT_MIN_MB
    return int(max(0.0, mb) * 1024 * 1024)


def enabled():
    raw = os.environ.get("QINGCAO_MMAP_SAVE", "")
    if raw.strip().lower() in ("1", "true", "yes", "on"):
        return True
    try:
        from PyQt5.QtCore import QSettings

        return bool(QSettings("QingCao", "Editor").value("mmap_incremental_save", False, type=bool))
    except Exception:
        return False


def journal_dir():
    return os.environ.get("QINGCAO_EDIT_JOURNAL_DIR") or os.path.join(ROOT, JOURNAL_REL)


def diff_spans(old: bytes, new: bytes, chunk: int = _CHUNK):
    """返回 [(start, end)] 差异区间（按 64KB 块比较，避免逐字节循环）"""
    if old == new:
        return []
    spans = []
    n = len(old)
    pos = 0
    while pos < n:
        end = min(pos + chunk, n)
        if old[pos:end] != new[pos:end]:
            # 在块内找首/尾差异，减少 Python 循环
            lo = pos
            hi = end
            a = old
            b = new
            while lo < hi and a[lo] == b[lo]:
                lo += 1
            while hi > lo and a[hi - 1] == b[hi - 1]:
                hi -= 1
            spans.append((lo, hi))
        pos = end
    return spans


def plan_incremental_save(old: bytes, new: bytes, min_size: int = None):
    """规划等长补丁：返回 spans 或 None（行结构必须不变）"""
    if min_size is None:
        min_size = min_bytes()
    if len(old) != len(new) or len(old) < min_size:
        return None
    if old.count(b"\n") != new.count(b"\n"):
        return None
    spans = diff_spans(old, new)
    for start, end in spans:
        old_seg = old[start:end]
        new_seg = new[start:end]
        # 允许跨行差异，但换行符位置必须完全一致（行结构不变）
        if old_seg.count(b"\n") != new_seg.count(b"\n"):
            return None
        if [i for i, b in enumerate(old_seg) if b == 10] != [
            i for i, b in enumerate(new_seg) if b == 10
        ]:
            return None
    return spans


def can_incremental_save(old: bytes, new: bytes, min_size: int = None) -> bool:
    return plan_incremental_save(old, new, min_size) is not None


def _write_journal(path: str, old: bytes, spans) -> str:
    """只记录差异区间的旧字节（小 journal，崩溃可恢复）

    修复（审计 2-5）：文件名里同时带上一段路径哈希（避免不同目录下的
    同名文件互相覆盖），并在**头部写入原文件绝对路径** ——
    旧实现恢复时只按 basename 拼 `ROOT`，会把内容写回仓库根目录，
    甚至覆盖 `main.py` 这类同名文件。
    """
    d = journal_dir()
    os.makedirs(d, exist_ok=True)
    target = os.path.abspath(path)
    digest = hashlib.sha1(target.encode("utf-8", "replace")).hexdigest()[:8]
    jpath = os.path.join(
        d, "%s.%s.%d.journal" % (os.path.basename(target), digest, int(time.time() * 1000))
    )
    head = target.encode("utf-8", "replace")
    buf = bytearray()
    buf += MAGIC2
    buf += struct.pack("<I", len(head))
    buf += head
    buf += struct.pack("<I", len(spans))
    for start, end in spans:
        buf += struct.pack("<QI", start, end - start)
        buf += old[start:end]
    with io.open(jpath, "wb") as f:
        f.write(buf)
        f.flush()
        os.fsync(f.fileno())
    return jpath


def _read_journal(jpath: str):
    """返回 (原文件路径 or None, records or None)

    * `QCJ2`：带原路径，records 为区间备份；
    * `QCJ1`：旧格式，无原路径（返回 None 路径，恢复时只跳过）；
    * 其它：返回 (None, None)（旧版全文 journal）。
    """
    data = io.open(jpath, "rb").read()
    if data.startswith(MAGIC2):
        pos = len(MAGIC2)
        (plen,) = struct.unpack_from("<I", data, pos)
        pos += 4
        target = data[pos : pos + plen].decode("utf-8", "replace")
        pos += plen
    elif data.startswith(MAGIC):
        target = None
        pos = len(MAGIC)
    else:
        return None, None

    (count,) = struct.unpack_from("<I", data, pos)
    pos += 4
    records = []
    for _ in range(count):
        start, length = struct.unpack_from("<QI", data, pos)
        pos += 12
        records.append((start, data[pos : pos + length]))
        pos += length
    return target, records


def _restore_records(target: str, records):
    with io.open(target, "r+b") as f:
        for start, old_bytes in records:
            f.seek(start)
            f.write(old_bytes)
        f.flush()
        os.fsync(f.fileno())


def _apply_patch(path: str, new: bytes, spans):
    import mmap

    with io.open(path, "r+b") as f:
        mm = mmap.mmap(f.fileno(), 0)
        try:
            for start, end in spans:
                mm[start:end] = new[start:end]
            mm.flush()
        finally:
            mm.close()


def _verify_patch(path: str, new: bytes, spans) -> bool:
    size = os.path.getsize(path)
    if size != len(new):
        return False
    with io.open(path, "rb") as f:
        for start, end in spans:
            f.seek(start)
            if f.read(end - start) != new[start:end]:
                return False
    return True


_EVAL_FILE = None


def _eval_path():
    # 不缓存：测试/多环境会切换 QINGCAO_MMAP_EVAL_FILE
    return os.environ.get("QINGCAO_MMAP_EVAL_FILE") or os.path.join(ROOT, "data", "mmap_eval.jsonl")


def _record(event, **fields):
    """本地评估埋点（JSONL，不上传；QINGCAO_MMAP_EVAL=0 关闭）"""
    if os.environ.get("QINGCAO_MMAP_EVAL", "1") == "0":
        return
    try:
        import json
        import time

        path = _eval_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        rec = {"ts": time.time(), "event": event}
        rec.update(fields)
        with io.open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except Exception:
        pass


def maybe_incremental_save(target: str, new_bytes: bytes, clear_dirty=None):
    """尝试 mmap 增量保存。

    返回 True  → 已增量保存（调用方跳过全量写盘）
    返回 None  → 不满足条件/失败，调用方回退全量保存
    """
    if not enabled() or not target or not os.path.isfile(target):
        return None
    try:
        old = io.open(target, "rb").read()
    except Exception:
        return None
    spans = plan_incremental_save(old, new_bytes)
    if spans is None:
        _record("ineligible", size=len(old), target=str(target))
        return None
    if not spans:
        _record("noop", size=len(old), target=str(target))
        try:
            if clear_dirty:
                clear_dirty()
        except Exception:
            pass
        return True
    import time as _time

    _t0 = _time.perf_counter()
    jpath = _write_journal(target, old, spans)
    try:
        _apply_patch(target, new_bytes, spans)
        if not _verify_patch(target, new_bytes, spans):
            raise OSError("mmap 校验失败")
        try:
            if clear_dirty:
                clear_dirty()
        except Exception:
            pass
        try:
            os.remove(jpath)
        except Exception:
            pass
        _record(
            "success",
            size=len(old),
            target=str(target),
            spans=len(spans),
            changed=sum(e - s for s, e in spans),
            elapsed_ms=round((_time.perf_counter() - _t0) * 1000, 2),
        )
        return True
    except Exception as e:
        _record("fallback", size=len(old), target=str(target), error=str(e)[:200])
        print(f"[mmap-save] 增量保存失败，回退全量: {e}")
        try:
            _tgt, records = _read_journal(jpath)
            if records:
                _restore_records(target, records)
            else:
                with io.open(target, "wb") as f:
                    f.write(old)
        except Exception as restore_err:
            print(f"[mmap-save] journal 恢复失败: {restore_err}")
        try:
            os.remove(jpath)
        except Exception:
            pass
        return None


def pending_journals():
    d = journal_dir()
    if not os.path.isdir(d):
        return []
    return [os.path.join(d, n) for n in sorted(os.listdir(d)) if n.endswith(".journal")]


def recover_journal(journal_path: str, repo_root: str = None):
    """从 journal 恢复原文件

    修复（审计 2-5）：目标路径取自 journal 头部记录的**原绝对路径**。
    旧格式没有路径信息时**不再猜测**到 `ROOT` —— 那会把内容写回仓库根，
    甚至覆盖 `main.py` 一类同名文件；现在只跳过并保留 journal。
    """
    target, records = _read_journal(journal_path)
    if records is None:
        print(f"[mmap-save] 恢复跳过（旧版全文 journal，无原路径）: {journal_path}")
        return False
    if not target:
        print(f"[mmap-save] 恢复跳过（journal 未记录原路径）: {journal_path}")
        return False
    if not os.path.isfile(target):
        print(f"[mmap-save] 恢复跳过（目标不存在）: {target}")
        return False
    try:
        _restore_records(target, records)
    except Exception as e:
        print(f"[mmap-save] 恢复失败 {target}: {e}")
        return False
    os.remove(journal_path)
    _record("recovery", target=target)
    print(f"[mmap-save] 已从 journal 恢复: {target}")
    return True


def recover_pending_journals(repo_root: str = None):
    done = 0
    for jp in pending_journals():
        try:
            if recover_journal(jp, repo_root):
                done += 1
        except Exception as e:
            print(f"[mmap-save] 恢复失败 {jp}: {e}")
    return done
