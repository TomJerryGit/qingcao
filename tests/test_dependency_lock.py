# -*- coding: utf-8 -*-
"""依赖锁一致性（审计 5-4）"""

import importlib.util
import os
import subprocess
import sys


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "check_lock.py")


def _load_tool():
    spec = importlib.util.spec_from_file_location("qc_check_lock", TOOL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_lock_file_is_consistent():
    """仓库里的 requirements-lock.txt 必须与 requirements.txt 一致"""
    out = subprocess.run(
        [sys.executable, TOOL],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=120,
    )
    assert out.returncode == 0, out.stdout + out.stderr
    assert "OK" in out.stdout


def test_check_lock_detects_missing_dependency():
    mod = _load_tool()
    problems = mod.check_lock(
        "requests>=2.0\nmissing-pkg>=1.0\n",
        "requests==2.1.0\n",
    )
    assert any("missing-pkg" in p for p in problems), problems


def test_check_lock_detects_unsatisfied_version():
    mod = _load_tool()
    problems = mod.check_lock("requests>=99.0\n", "requests==2.1.0\n")
    assert any("不满足" in p for p in problems), problems


def test_check_lock_accepts_consistent_input():
    mod = _load_tool()
    assert mod.check_lock("requests>=2.0,<3\n", "requests==2.34.2\n") == []


def test_parse_lock_handles_hash_continuations():
    """pip-compile --generate-hashes 的 `\\` 续行 + --hash 行要能解析"""
    mod = _load_tool()
    lock = "requests==2.34.2 \\\n    --hash=sha256:aaa \\\n    --hash=sha256:bbb\npsutil==7.2.2\n"
    versions = mod.parse_lock(lock)
    assert versions["requests"] == "2.34.2"
    assert versions["psutil"] == "7.2.2"

    hashes = mod.parse_lock_hashes(lock)
    assert hashes["requests"] == 2
    assert hashes["psutil"] == 0


def test_require_hashes_reports_missing():
    mod = _load_tool()
    problems = mod.check_lock("requests>=2.0\n", "requests==2.34.2\n", require_hashes=True)
    assert any("--hash" in p for p in problems), problems


def test_require_hashes_accepts_present():
    mod = _load_tool()
    lock = "requests==2.34.2 \\\n    --hash=sha256:abc\n"
    assert mod.check_lock("requests>=2.0\n", lock, require_hashes=True) == []


def _load_gen():
    path = os.path.join(ROOT, "tools", "gen_lock_hashes.py")
    spec = importlib.util.spec_from_file_location("qc_gen_lock", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_gen_hash_parse_and_render_roundtrip():
    """补 hash 工具：解析 → 注入 → 渲染 → 再解析 应保持一致"""
    mod = _load_gen()
    text = (
        "# -*- coding: utf-8 -*-\n"
        "# 注释行原样保留\n"
        "requests==2.34.2\n"
        'pywinpty==3.1.2 ; sys_platform == "win32"\n'
    )
    entries = mod.parse_entries(text)
    assert mod.missing_hashes(entries) == ["requests==2.34.2", "pywinpty==3.1.2"]

    filled = mod.fill_hashes(entries, fetcher=lambda n, v, i: ["aa", "bb"])
    assert filled == 2

    out = mod.render_entries(entries)
    assert "# 注释行原样保留" in out
    assert "requests==2.34.2 \\" in out
    assert "    --hash=sha256:aa" in out
    assert 'pywinpty==3.1.2 ; sys_platform == "win32" \\' in out

    again = mod.parse_entries(out)
    assert mod.missing_hashes(again) == []
    assert again[2]["hashes"] == ["aa", "bb"]


def test_gen_hash_skips_failed_fetch():
    """取不到 hash 时保持原样，不写入空哈希"""
    mod = _load_gen()
    entries = mod.parse_entries("requests==2.34.2\n")
    assert mod.fill_hashes(entries, fetcher=lambda n, v, i: []) == 0
    assert mod.render_entries(entries) == "requests==2.34.2\n"


def test_strip_hashes_produces_auditable_pins():
    """pip-audit 不认 --hash：剥离后应是纯版本清单且版本不变"""
    mod = _load_gen()
    lock = (
        "# -*- coding: utf-8 -*-\n"
        "requests==2.34.2 \\\n"
        "    --hash=sha256:aaa \\\n"
        "    --hash=sha256:bbb\n"
        'pywinpty==3.1.2 ; sys_platform == "win32" \\\n'
        "    --hash=sha256:ccc\n"
    )
    stripped = mod.strip_hashes(lock)
    assert "--hash" not in stripped
    assert "\\" not in stripped
    assert "requests==2.34.2" in stripped
    assert 'pywinpty==3.1.2 ; sys_platform == "win32"' in stripped
    assert stripped.startswith("# -*- coding: utf-8 -*-")

    # 剥离前后版本一致
    plain = dict(line.split("==", 1) for line in stripped.splitlines() if "==" in line)
    assert plain["requests"] == "2.34.2"
