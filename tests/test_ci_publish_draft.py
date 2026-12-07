# -*- coding: utf-8 -*-
"""发布脚本的草稿流程（审计 Z-3）

先建草稿 → 上传资产 → 校验齐全 → 再发布；避免上传失败留下空 Release。
"""

import importlib.util
import os


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def _load():
    spec = importlib.util.spec_from_file_location(
        "qc_publish", os.path.join(ROOT, "tools", "ci_publish_release.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_payload_defaults_to_published():
    mod = _load()
    payload = mod.build_payload("v1.2.3", "body")
    assert payload["draft"] is False
    assert payload["tag_name"] == "v1.2.3"


def test_payload_supports_draft():
    mod = _load()
    payload = mod.build_payload("v1.2.3", "body", draft=True)
    assert payload["draft"] is True


def test_script_creates_draft_before_assets_and_publishes_after():
    text = open(os.path.join(ROOT, "tools", "ci_publish_release.py"), encoding="utf-8").read()
    assert "已创建草稿 Release" in text
    assert "草稿已发布" in text
    # 资产校验失败必须先于发布
    check_at = text.index("Release 缺少资产")
    publish_at = text.index("草稿已发布")
    assert check_at < publish_at


def test_validation_uses_release_id_not_tag():
    """草稿 Release 在 /releases/tags/ 上是 404，校验必须按 id。"""
    text = open(os.path.join(ROOT, "tools", "ci_publish_release.py"), encoding="utf-8").read()
    assert '"%s/releases/%s" % (base, rel_id)' in text
    assert "def find_release()" in text
    # 复用已存在的草稿时不能提前发布
    assert 'patch_payload = draft_payload if rel.get("draft") else payload' in text
