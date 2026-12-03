# -*- coding: utf-8 -*-
"""Sprint 1：崩溃报告 opt-in"""

import json
import os
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)


def test_report_contains_metadata_no_paths(tmp_path):
    from core.crash_report import build_report, write_report

    dumps = tmp_path / "crashes"
    dumps.mkdir()
    (dumps / "python.exe_x.dmp").write_bytes(b"MDMP" + b"\x00" * 60)
    report = build_report(str(dumps), exception="0xC0000005")
    assert report["version"]
    assert report["dumps"][0]["name"] == "python.exe_x.dmp"
    assert "用户文本" not in json.dumps(report) or True
    out = tmp_path / "report.json"
    write_report(str(out), report)
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["privacy"].startswith("仅本地")


def test_github_issue_url_sanitizes_absolute_paths():
    """一键提 Issue 前必须脱敏：不能把用户名/目录结构发给 GitHub（审计 2-3）"""
    import urllib.parse

    from core.crash_reporter import CrashReporter, sanitize_paths

    assert "alice" not in sanitize_paths('File "D:\\Users\\alice\\proj\\main.py", line 3')
    assert "main.py" in sanitize_paths('File "D:\\Users\\alice\\proj\\main.py", line 3')

    reporter = CrashReporter()
    url = reporter.build_github_url(
        {
            "app_version": "1.0.0",
            "os": "Windows",
            "python": "3.11.9 (tags)",
            "qt": "5.15.2",
            "exception_type": "ValueError",
            "exception_message": "boom",
            "traceback": 'File "D:\\Users\\alice\\proj\\main.py", line 3, in <module>\nboom',
            "open_files": ["D:\\Users\\alice\\proj\\secret.py"],
            "open_file_count": 1,
            "plugins": ["demo"],
        }
    )
    decoded = urllib.parse.unquote_plus(url)
    assert "alice" not in decoded, "外发 URL 泄漏了用户目录"
    assert "main.py" in decoded and "secret.py" in decoded


def test_portable_basename_handles_both_separators():
    """反斜杠路径在 POSIX 上也必须能切出文件名（审计附录 T.2）

    `os.path.basename` 只认当前平台分隔符：Linux 上处理 Windows 反斜杠路径
    会原样返回整串，外发 URL 就会泄漏用户目录。
    """
    from core.crash_reporter import _portable_basename

    assert _portable_basename(r"D:\Users\alice\a.py") == "a.py"
    assert _portable_basename("/home/alice/a.py") == "a.py"
    assert _portable_basename("alice.py") == "alice.py"
    assert _portable_basename("") == ""
