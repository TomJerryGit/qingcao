# -*- coding: utf-8 -*-
"""2026-12-18 GPLv3 合规分发（方案 B）的回归测试。"""

import json
import os
import zipfile


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _read(name):
    with open(os.path.join(ROOT, name), encoding="utf-8-sig") as f:
        return f.read()


def test_license_files_exist_with_expected_text():
    from tools import check_release_licenses as cl

    for name in cl.REQUIRED_LICENSE_FILES:
        p = os.path.join(ROOT, name)
        assert os.path.isfile(p), name
        assert os.path.getsize(p) > 500, name

    gpl = _read("COPYING")
    assert "GNU GENERAL PUBLIC LICENSE" in gpl
    assert "Version 3, 29 June 2007" in gpl
    assert "TERMS AND CONDITIONS" in gpl

    lgpl = _read("COPYING.LESSER")
    assert "GNU LESSER GENERAL PUBLIC LICENSE" in lgpl
    assert "Version 3, 29 June 2007" in lgpl

    dist = _read("LICENSE_DISTRIBUTION.txt")
    assert "GNU GPL v3" in dist
    assert "COPYING" in dist and "COPYING.LESSER" in dist
    assert "THIRD_PARTY_NOTICES.md" in dist
    assert "-source.zip" in dist


def test_readme_and_installer_reference_license_files():
    readme = _read("README.md")
    for name in (
        "LICENSE",
        "COPYING",
        "COPYING.LESSER",
        "LICENSE_DISTRIBUTION.txt",
        "THIRD_PARTY_NOTICES.md",
    ):
        assert name in readme, name
    assert "GNU GPL v3" in readme

    iss = _read("installer.iss")
    assert "LicenseFile=LICENSE_DISTRIBUTION.txt" in iss

    build = _read("build.py")
    assert "LICENSE_BUNDLE_FILES" in build
    for name in ("COPYING.LESSER", "THIRD_PARTY_NOTICES.md", "LICENSE_DISTRIBUTION.txt"):
        assert name in build, name
    assert "_copy_license_bundle" in build


def _write_required(directory):
    for name in (
        "LICENSE",
        "COPYING",
        "COPYING.LESSER",
        "LICENSE_DISTRIBUTION.txt",
        "THIRD_PARTY_NOTICES.md",
    ):
        (directory / name).write_text("x", encoding="utf-8")


def test_license_check_directory_and_zip(tmp_path):
    from tools import check_release_licenses as cl

    d = tmp_path / "dist"
    d.mkdir()
    _write_required(d)
    assert cl.missing_in_directory(str(d)) == []

    z = tmp_path / "root.zip"
    with zipfile.ZipFile(z, "w") as zf:
        for name in cl.REQUIRED_LICENSE_FILES:
            zf.writestr(name, "x")
    assert cl.missing_in_zip(str(z)) == []

    pref = tmp_path / "prefixed.zip"
    with zipfile.ZipFile(pref, "w") as zf:
        for name in cl.REQUIRED_LICENSE_FILES:
            zf.writestr("QingCaoEditor-v1.0/" + name, "x")
    assert cl.missing_in_zip(str(pref)) == []

    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(bad, "w") as zf:
        zf.writestr("LICENSE", "x")
    assert "COPYING" in cl.missing_in_zip(str(bad))

    (d / "COPYING").unlink()
    assert cl.missing_in_directory(str(d)) == ["COPYING"]


def test_check_release_checks_dir_and_both_zips(tmp_path):
    from tools import check_release_licenses as cl

    version = "9.9.9"
    d = tmp_path / "dist" / "QingCaoEditor"
    d.mkdir(parents=True)
    _write_required(d)
    win = tmp_path / "dist" / ("QingCaoEditor-v%s-windows.zip" % version)
    src = tmp_path / "dist" / ("QingCaoEditor-v%s-source.zip" % version)
    for z in (win, src):
        with zipfile.ZipFile(z, "w") as zf:
            for name in cl.REQUIRED_LICENSE_FILES:
                zf.writestr(name, "x")
    assert cl.check_release(version, str(d), [str(win), str(src)]) == []
    # 缺源码归档 / 缺归档内许可都要报问题
    assert cl.check_release(version, str(d), [str(win), str(tmp_path / "missing.zip")])
    with zipfile.ZipFile(src, "w") as zf:
        zf.writestr("README.md", "x")
    assert any("缺少许可文件" in p for p in cl.check_release(version, str(d), [str(win), str(src)]))


def test_source_archive_builder_contains_licenses_and_manifest(tmp_path):
    from tools import build_source_archive as bsa
    from tools import check_release_licenses as cl

    out = tmp_path / "QingCaoEditor-v9.9.9-source.zip"
    bsa.build_source_archive(str(out), version="9.9.9")
    assert out.is_file()
    with zipfile.ZipFile(out) as z:
        names = set(z.namelist())
        prefix = "QingCaoEditor-v9.9.9/"
        for name in cl.REQUIRED_LICENSE_FILES:
            assert prefix + name in names, name
        assert prefix + "build.py" in names
        assert prefix + "requirements-lock.txt" in names
        assert prefix + "app/main_run.py" in names
        manifest = json.loads(z.read(prefix + "SOURCE_MANIFEST.json"))
    assert manifest["version"] == "9.9.9"
    assert manifest["dirty_worktree"] in (True, False)
    assert "commit" in manifest
    assert cl.missing_in_zip(str(out)) == []


def test_release_asset_expectations_include_source_archive():
    from tools import ci_publish_release as rel
    from tools import release_verify as rv

    version = "9.9.9"
    assert rv.expected(version)["source"] == "QingCaoEditor-v%s-source.zip" % version
    assert "QingCaoEditor-v%s-source.zip" % version in rel.needed_asset_names(version)
    assert rel.source_archive_path(version).endswith("-source.zip")
