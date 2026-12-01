# -*- coding: utf-8 -*-
"""草稿保留策略"""

import os
import time


def test_cleanup_drafts_retention(tmp_path):
    from core.backup_retention import cleanup_drafts

    old = tmp_path / "old.draft"
    old.write_text("old", encoding="utf-8")
    new = tmp_path / "new.draft"
    new.write_text("new", encoding="utf-8")
    old_time = time.time() - 31 * 86400
    os.utime(old, (old_time, old_time))
    r = cleanup_drafts(str(tmp_path), days=30, max_files=10)
    assert r["removed"] == 1
    assert not old.exists()
    assert new.exists()
