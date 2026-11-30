# -*- coding: utf-8 -*-
"""草稿备份保留策略：避免 backup/drafts 无限增长。"""
import os
import time


def _root():
    try:
        from infrastructure.plugin_loader import app_root_dir

        return app_root_dir()
    except Exception:
        return os.getcwd()


def cleanup_drafts(draft_dir: str = "", days: int = 30, max_files: int = 200) -> dict:
    """删除过期草稿，并在数量超限时删除最旧文件。"""
    path = draft_dir or os.path.join(_root(), "backup", "drafts")
    removed = 0
    if not os.path.isdir(path):
        return {"removed": 0, "kept": 0, "dir": path}
    files = []
    cutoff = time.time() - days * 86400
    try:
        for name in os.listdir(path):
            fp = os.path.join(path, name)
            if not os.path.isfile(fp) or not name.endswith(".draft"):
                continue
            try:
                st = os.stat(fp)
            except OSError:
                continue
            if st.st_mtime < cutoff:
                try:
                    os.remove(fp)
                    removed += 1
                    continue
                except OSError:
                    pass
            files.append((st.st_mtime, fp))
    except OSError:
        pass
    files.sort()
    if len(files) > max_files:
        for _, fp in files[: len(files) - max_files]:
            try:
                os.remove(fp)
                removed += 1
            except OSError:
                pass
    return {"removed": removed, "kept": len(files), "dir": path}
