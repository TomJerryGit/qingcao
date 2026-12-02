# -*- coding: utf-8 -*-
"""installer_version.iss 的生成逻辑（审计附录 R 补测）

`build_installer.py` 的第一步就检查 Inno Setup，找不到会**直接退出**，
因此 iss 生成函数在没有 ISCC 的机器上从未被执行过；而 `installer_version.iss`
现在又不再入库（.gitignore），一旦生成逻辑出错，只有到发版机器上才会暴露。
这里直接测生成函数本身。
"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load_build_installer():
    spec = importlib.util.spec_from_file_location(
        "qc_build_installer", os.path.join(ROOT, "build_installer.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_generate_version_iss_uses_version_py(tmp_path):
    """生成的 iss 必须带 version.py 里的版本号"""
    from version import __version__

    mod = _load_build_installer()
    out = tmp_path / "installer_version.iss"
    mod.VERSION_ISS_FILE = str(out)

    assert mod.generate_version_iss() is True

    text = out.read_text(encoding="utf-8")
    assert '#define MyAppVersion "%s"' % __version__ in text
    assert "自动生成" in text, "应保留'勿手动编辑'提示"


def test_installer_includes_generated_version_file():
    """installer.iss 必须 include 生成文件，否则版本号会退回硬编码"""
    src = open(os.path.join(ROOT, "installer.iss"), encoding="utf-8").read()
    assert '#include "installer_version.iss"' in src
