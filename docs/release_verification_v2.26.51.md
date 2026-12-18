# v2.26.51 发布验证记录

- **发布日期**：2026-12-18（`published_at` 2026-12-18T07:16:00Z）
- **Tag**：`v2.26.51` → 提交 `7efc80d8c6df9a57557037ca9de07960f8bbafc8`
- **Release**：https://github.com/TomJerryGit/qingcao/releases/tag/v2.26.51
- **Release CI**：run `50245262590`，结论 **success**（含 `Verify release assets`）
- 同 tag：`Lint & Test` `50245262473` **success**、`Security Audit` `50245262481` **success**；
  `Test Fallback (hosted)` `50245262641` 首次有 1 个 Java 控制台时序用例失败，**重跑 success**
  （未改 Java 代码；重跑通过，按 flaky 处理）。
- 发布过程中首次 tag 因 Security Audit 发现完整锁带入的 `certifi 2026.7.22`
  有 `PYSEC-2026-4320`（修复 2026.10.18），已取消该次 Release、将 `certifi` 升至
  **2026.11.20** 并重建 tag（`021c0e2 → 7efc80d`），随后重新发布成功。

## 资产清单（GitHub API 记录）

| 文件 | 大小 | GitHub 记录的 sha256 digest |
|---|---|---|
| `QingCaoEditor-v2.26.51-windows.zip` | 63,908,495 B（60.95 MB） | `6b654407ff1d9a567031e3d0f3aff590303875dd4cbf3773a3e84a7e375cf67d` |
| `QingCaoEditor-v2.26.51-windows.zip.sha256.txt` | 102 B | `df380049743842f519b6854af0aa3eff657040f56b5c5c891816aa022af60775` |
| `QingCaoEditor-v2.26.51-windows.zip.sig` | 88 B | `f30f6a1c661b273c596886031104342c486c45d2d8b75f5f86fcc2d5e701a5e4` |
| `QingCaoEditor-v2.26.51-source.zip` | 4,609,545 B（4.40 MB） | `2fc15e6c1aea706077925ba4db920bb2d33e9fe506d1d6f4ae43c5fbcd27d528` |
| `QingCaoEditor_Setup_v2.26.51.exe` | 46,209,508 B（44.07 MB） | `d9cd1d382b43bb60c19e9ca356282e8a06c51899c6f2f98f3c7c32273a2465a9` |

## 独立复核（2026-12-18，实际下载）

```
GH_TOKEN=... GITHUB_REPOSITORY=TomJerryGit/qingcao \
  python tools/release_verify.py --tag v2.26.51 --download-sha --verify-sig

[release-verify] PASS OK assets=5
```

`release_verify.py` 的本次复核包含：

- 5 个资产齐全（含 `QingCaoEditor-v2.26.51-source.zip`）；
- 下载 Windows ZIP，按 `.sha256.txt` 重算 SHA256 一致；
- 用 `resources/trusted_keys.json` 的信任公钥验证 Ed25519 签名；
- 下载 Windows ZIP 与源码 ZIP，二者都包含 `LICENSE`、`COPYING`、`COPYING.LESSER`、
  `LICENSE_DISTRIBUTION.txt`、`THIRD_PARTY_NOTICES.md`（GPLv3 许可门禁）。

## 本版要点

质量门禁与 GPLv3 合规（方案 B）见 [release_notes_v2.26.51.md](release_notes_v2.26.51.md)
与 [QUALITY_GATES_2026-12-18.md](QUALITY_GATES_2026-12-18.md)。

## 结论

- 真实 GitHub Release 已发布（非草稿），5 个资产齐全；
- 发布后的下载、SHA256、Ed25519 与许可文件检查全部通过；
- 发布前 Security Audit（含完整传递依赖）通过；
- 仍建议：正式对外分发前由法务复核 GPLv3 文本与第三方源码提供方式。
