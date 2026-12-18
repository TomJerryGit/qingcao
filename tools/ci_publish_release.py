# -*- coding: utf-8 -*-
"""CI 发布工具（Python 版，替代 curl/PowerShell）

在自托管 Runner 上创建/更新 GitHub Release 并上传资产：
* 幂等：GET 404 → 创建；已存在 → 更新；已存在同名资产且 size>0 → 跳过
* 重试：网络错误/5xx/429 指数退避
* 校验：结束前回查资产，缺任一文件即失败
* 只依赖标准库（urllib），不受 PowerShell 5.1 编码问题影响

用法：
    GH_TOKEN=... GITHUB_REPOSITORY=owner/repo python tools/ci_publish_release.py
    python tools/ci_publish_release.py --dry-run --tag v2.6.1
"""

import argparse
import io
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
from check_release_licenses import missing_in_zip  # noqa: E402


API = "https://api.github.com"
UPLOADS = "https://uploads.github.com"


def get_version() -> str:
    with open(os.path.join(ROOT, "VERSION"), encoding="utf-8") as f:
        return f.read().strip()


def notes_path(tag: str) -> str:
    p = os.path.join(ROOT, "docs", "release_notes_%s.md" % tag)
    return p if os.path.exists(p) else os.path.join(ROOT, "CHANGELOG.md")


def ensure_package(zip_path: str):
    """CI 打包缺失时，从 dist/QingCaoEditor 重新生成 ZIP + SHA。"""
    if os.path.exists(zip_path):
        return True
    src = os.path.join(ROOT, "dist", "QingCaoEditor")
    if not os.path.isdir(src):
        return False
    import hashlib
    import shutil

    os.makedirs(os.path.dirname(zip_path) or ".", exist_ok=True)
    shutil.make_archive(zip_path[:-4], "zip", root_dir=src)
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    io.open(zip_path + ".sha256.txt", "w", encoding="ascii", newline="\n").write(
        "%s  %s\n" % (h.hexdigest(), os.path.basename(zip_path))
    )
    print("[release] 已重新打包: %s" % os.path.basename(zip_path))
    return True


def installer_path(version: str):
    return os.path.join(ROOT, "installer", "QingCaoEditor_Setup_v%s.exe" % version)


def asset_paths(version: str):
    zip_path = os.path.join(ROOT, "dist", "QingCaoEditor-v%s-windows.zip" % version)
    return zip_path, zip_path + ".sha256.txt"


def source_archive_path(version: str):
    """GPLv3 对应源码归档（2026-12-18，方案 B）。"""
    return os.path.join(ROOT, "dist", "QingCaoEditor-v%s-source.zip" % version)


def build_payload(tag: str, body: str, draft: bool = False) -> dict:
    return {
        "tag_name": tag,
        "name": "QingCaoEditor %s" % tag,
        "body": body,
        "draft": bool(draft),
        "prerelease": False,
    }


def extract_changelog_summary(version: str, limit: int = 6) -> str:
    """从 CHANGELOG.md 提取当前版本条目作为 Release 变更摘要"""
    path = os.path.join(ROOT, "CHANGELOG.md")
    try:
        lines = open(path, encoding="utf-8").read().splitlines()
    except OSError:
        return ""
    header = "## [%s]" % version
    collecting = False
    items = []
    for line in lines:
        if line.startswith("## ["):
            if collecting:
                break
            collecting = line.startswith(header)
            continue
        if collecting and line.startswith("- "):
            items.append(line.strip())
            if len(items) >= limit:
                break
    return "\n".join(items)


def compose_body(body: str, zip_path: str, sha_path: str, prev_size: float = None) -> str:
    """在发布说明后自动附加包体积/哈希报告（P3）

    prev_size: 上一版本 ZIP 大小（字节）；提供时附体积变化。
    """
    import hashlib
    import os

    lines = ["", "---", "", "## 包信息（自动生成）", "", "| 文件 | 大小 |", "|---|---|"]
    for path in (zip_path, sha_path):
        try:
            size = os.path.getsize(path) / 1048576.0
            lines.append("| `%s` | %.2f MB |" % (os.path.basename(path), size))
        except OSError:
            continue
    try:
        size = os.path.getsize(zip_path)
        if prev_size and prev_size > 0:
            delta = size - prev_size
            pct = delta / prev_size * 100.0
            lines += [
                "",
                "| 对比 | 变化 |",
                "|---|---|",
                "| 较上一版 | %+.2f MB (%+.1f%%) |" % (delta / 1048576.0, pct),
            ]
        else:
            lines += ["", "| 对比 | 变化 |", "|---|---|", "| 较上一版 | 首次发布/未知 |"]
    except OSError:
        pass
    try:
        h = hashlib.sha256()
        with open(zip_path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        lines += ["", "```", "SHA256: %s" % h.hexdigest().upper(), "```"]
    except OSError:
        pass
    return body.rstrip() + "\n" + "\n".join(lines) + "\n"


def sign_release_zip(zip_path: str):
    """有签名私钥时生成 <zip>.sig 并自检；无密钥返回 None。

    修复（P1-7）：原实现在签名异常时 `except` 后静默跳过，导致
    "配了密钥但签名失败"也能发布未签名资产，而 `.sig` 又不在必需清单里，
    流水线照样 RELEASE_OK。现在签名/写盘/验签任一失败都直接中止发布。
    """
    key = (os.environ.get("QINGCAO_PLUGIN_SIGN_KEY") or "").strip()
    if not key:
        if os.environ.get("QINGCAO_REQUIRE_SIGNING") == "1":
            raise SystemExit(
                "[release] 已启用强制签名（QINGCAO_REQUIRE_SIGNING=1），"
                "但未配置 QINGCAO_PLUGIN_SIGN_KEY"
            )
        print(
            "[release] 未配置签名私钥，将发布未签名资产（建议在 CI 设 QINGCAO_REQUIRE_SIGNING=1）"
        )
        return None
    if not os.path.exists(zip_path):
        raise SystemExit("[release] 待签名文件不存在: %s" % zip_path)

    try:
        from sign_plugin import sign_bytes

        data = open(zip_path, "rb").read()
        sig_text = sign_bytes(data, key)
    except Exception as e:
        raise SystemExit("[release] 安装包签名失败: %s" % e)

    sig_path = zip_path + ".sig"
    try:
        with open(sig_path, "w", encoding="ascii", newline="\n") as f:
            f.write(sig_text)
    except Exception as e:
        raise SystemExit("[release] 写入签名文件失败: %s" % e)

    # 发布前自检：用信任清单里的公钥验签，坏签名不允许上传
    try:
        from core.plugin_signature import load_trusted_keys, verify_ed25519

        keys = load_trusted_keys()
        ok = any(
            verify_ed25519(data, sig_text, [k["public"]])[0]
            for k in keys.values()
            if not k.get("revoked")
        )
    except SystemExit:
        raise
    except Exception as e:
        raise SystemExit("[release] 签名自检异常: %s" % e)
    if not ok:
        raise SystemExit("[release] 签名自检失败：无法用 resources/trusted_keys.json 验证")

    print("[release] 已签名并自检通过: %s" % os.path.basename(sig_path))
    return sig_path


def needed_asset_names(version: str, signed: bool = False):
    names = [
        "QingCaoEditor-v%s-windows.zip" % version,
        "QingCaoEditor-v%s-windows.zip.sha256.txt" % version,
        "QingCaoEditor-v%s-source.zip" % version,
    ]
    if signed:
        names.append("QingCaoEditor-v%s-windows.zip.sig" % version)
    return names


def api_request(
    method, url, token, data=None, content_type="application/json", retries=3, timeout=90
):
    """GitHub API 请求。

    审计 Z-2：原默认 5 次重试 × 120s，单个上传最坏能拖十几分钟；
    既然 workflow 侧已有 15 分钟硬超时，这里收敛为 3 次 × 90s，
    让失败更早、日志更清晰。
    """
    headers = {
        "Authorization": "Bearer %s" % token,
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "qingcao-ci-release",
    }
    if data is not None:
        headers["Content-Type"] = content_type
    last_error = ""
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw = resp.read()
                return resp.status, (json.loads(raw.decode("utf-8")) if raw else {})
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            if e.code == 404 and method == "GET":
                return 404, {"error": body}
            last_error = "HTTP %d %s" % (e.code, body[:400])
            if e.code in (429, 500, 502, 503, 504) and attempt < retries:
                time.sleep(2 * attempt)
                continue
            raise SystemExit("[release] %s %s 失败: %s" % (method, url, last_error))
        except Exception as e:
            last_error = str(e)
            if attempt < retries:
                time.sleep(2 * attempt)
                continue
            raise SystemExit("[release] %s %s 失败: %s" % (method, url, last_error))
    raise SystemExit("[release] 重试耗尽: %s" % last_error)


def upload_asset(token, repo, release_id, path):
    name = os.path.basename(path)
    with open(path, "rb") as f:
        data = f.read()
    url = "%s/repos/%s/releases/%d/assets?name=%s" % (
        UPLOADS,
        repo,
        release_id,
        urllib.parse.quote(name),
    )
    status, resp = api_request(
        token=token,
        method="POST",
        url=url,
        data=data,
        content_type="application/octet-stream",
        retries=3,
        timeout=900,
    )
    if not isinstance(resp, dict) or not resp.get("name") or int(resp.get("size") or 0) <= 0:
        raise SystemExit("[release] 上传校验失败: %r" % (resp,))
    print("[release] 已上传: %s (%.1f MB)" % (resp["name"], resp["size"] / 1048576))
    return resp


def previous_release_size(base: str, token: str, tag: str):
    """查询最近一个非当前 tag 的 Release 的 windows.zip 大小（字节）"""
    try:
        status, rels = api_request("GET", "%s/releases?per_page=30" % base, token)
        if not isinstance(rels, list):
            return None
        for rel in rels:
            if not isinstance(rel, dict) or rel.get("tag_name") == tag:
                continue
            for asset in rel.get("assets") or []:
                name = str(asset.get("name") or "")
                if name.startswith("QingCaoEditor-v") and name.endswith("-windows.zip"):
                    size = int(asset.get("size") or 0)
                    return size if size > 0 else None
        return None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser(description="CI Release 发布")
    ap.add_argument("--tag", default=os.environ.get("GITHUB_REF_NAME", ""))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    version = get_version()
    tag = args.tag or ("v" + version)
    notes = notes_path(tag)
    zip_path, sha_path = asset_paths(version)
    ensure_package(zip_path)
    sig_path = sign_release_zip(zip_path)
    source_zip = source_archive_path(version)
    if not os.path.isfile(source_zip):
        raise SystemExit(
            "[release] 缺少对应源码归档: %s（先运行 tools/build_source_archive.py）" % source_zip
        )
    installer = installer_path(version)
    assets = [p for p in (zip_path, sha_path, sig_path, source_zip) if p]
    if os.path.isfile(installer):
        assets.append(installer)
    license_problems = []
    for lp in (zip_path, source_zip):
        miss = missing_in_zip(lp)
        if miss:
            license_problems.append("%s: %s" % (os.path.basename(lp), miss))
    if license_problems:
        raise SystemExit("[release] 发布资产缺少许可文件: %s" % "；".join(license_problems))
    print("[release] version=%s tag=%s" % (version, tag))
    print("[release] notes=%s" % os.path.relpath(notes, ROOT))
    for p in assets:
        print("[release] asset %s 存在=%s" % (os.path.basename(p), os.path.exists(p)))
    if args.dry_run:
        print("[release] dry-run 结束")
        return 0
    token = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    if not token or not repo:
        raise SystemExit("[release] 缺少 GH_TOKEN / GITHUB_REPOSITORY")
    for p in assets:
        if not os.path.exists(p):
            raise SystemExit("[release] 缺少资产: %s" % p)
    with open(notes, encoding="utf-8") as f:
        body = f.read()
    try:
        prev_size = previous_release_size("%s/repos/%s" % (API, repo), token, tag)
    except Exception:
        prev_size = None
    if prev_size:
        print("[release] 上一版体积: %.2f MB" % (prev_size / 1048576.0))
    body = compose_body(body, zip_path, sha_path, prev_size)
    try:
        summary = extract_changelog_summary(version)
    except Exception:
        summary = ""
    if summary:
        body += "\n\n## 变更摘要（自动生成）\n\n" + summary + "\n"
    payload = json.dumps(build_payload(tag, body), ensure_ascii=False).encode("utf-8")
    # 审计 Z-3：先建草稿，资产全部上传并校验后再发布。
    # 旧实现直接建已发布 Release，上传一失败就留下一个空 Release（v2.26.46 实际发生过）。
    draft_payload = json.dumps(build_payload(tag, body, draft=True), ensure_ascii=False).encode(
        "utf-8"
    )
    base = "%s/repos/%s" % (API, repo)

    def find_release():
        """按 tag 找 Release；草稿只能从列表里找到（tags 端点对草稿返回 404）。"""
        status, rel = api_request("GET", "%s/releases/tags/%s" % (base, tag), token)
        if status != 404:
            return rel
        status, items = api_request("GET", "%s/releases?per_page=50" % base, token)
        if status == 200 and isinstance(items, list):
            for item in items:
                if item.get("tag_name") == tag:
                    return item
        return None

    rel = find_release()
    if rel is None:
        status, rel = api_request("POST", "%s/releases" % base, token, data=draft_payload)
        print("[release] 已创建草稿 Release（资产上传后才对外发布）")
    else:
        # 已存在草稿时继续用草稿 payload，避免 PATCH 时提前对外发布（Z-3 顺序）
        patch_payload = draft_payload if rel.get("draft") else payload
        status, rel = api_request(
            "PATCH", "%s/releases/%s" % (base, rel["id"]), token, data=patch_payload
        )
        print("[release] 已更新 Release（draft=%s）" % bool(rel.get("draft")))
    rel_id = rel.get("id")
    if not rel_id:
        raise SystemExit("[release] Release id 缺失: %r" % (rel,))
    existing = {a.get("name") for a in (rel.get("assets") or []) if int(a.get("size") or 0) > 0}
    needed = needed_asset_names(version, signed=bool(sig_path))
    if os.path.isfile(installer):
        needed.append(os.path.basename(installer))
    for p in assets:
        name = os.path.basename(p)
        if name in existing:
            print("[release] 资产已存在，跳过: %s" % name)
            continue
        upload_asset(token, repo, rel_id, p)
    # 审计 Z-4：校验必须按 release id 查——草稿 Release 在 tags 端点上是 404，
    # 之前用 tags 端点校验，会把刚上传的资产误判为"全部缺失"。
    status, rel2 = api_request("GET", "%s/releases/%s" % (base, rel_id), token)
    names = {a.get("name") for a in (rel2.get("assets") or [])}
    missing = [n for n in needed if n not in names]
    if missing:
        raise SystemExit("[release] Release 缺少资产: %s" % missing)
    # 资产齐全后才把草稿发布出去（审计 Z-3）
    if rel2.get("draft"):
        api_request(
            "PATCH",
            "%s/releases/%s" % (base, rel_id),
            token,
            data=json.dumps({"draft": False}, ensure_ascii=False).encode("utf-8"),
        )
        print("[release] 草稿已发布")
    print("[release] RELEASE_OK %s assets=%s" % (tag, ",".join(sorted(names))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
