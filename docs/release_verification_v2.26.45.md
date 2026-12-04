# v2.26.45 发布验证记录

- **发布日期**：2026-12-04
- **Tag**：`v2.26.45` → 提交 `a52657a`（`fix(release): 清理并重建被 git 忽略的生成文件`）
- **Release 运行**：Actions run `#156`，结论 **success**（含末端"下载资产并校验"步骤）

## 资产清单

| 文件 | 大小 | SHA256（GitHub 记录的资产摘要） |
|---|---|---|
| `QingCaoEditor-v2.26.45-windows.zip` | 63,875,011 B（60.92 MB） | `e7ad1696fab0ab5cbe8f3364479066278eb0dfaea8d3294100ce1c18d1636067` |
| `QingCaoEditor-v2.26.45-windows.zip.sha256.txt` | 102 B | `5873ec4de034ee5b3713a7eba35231af054d70625f7b1fb5241a916d0d1dd99c` |
| `QingCaoEditor-v2.26.45-windows.zip.sig` | 88 B | `17b565c1b9fb83ecd0dcaf3e1f6cae6fe6983a4f28501018673856902615befa` |
| `QingCaoEditor_Setup_v2.26.45.exe` | 46,185,325 B（44.05 MB） | `cff3d765c0bbe1e4aa82649f4282c265982861f8471a143671481bd23d098a71` |

相对上一版 ZIP **−1.25 MB（−2.0%）**。

## 本版内容

| 类别 | 变化 |
|---|---|
| 稳定性 | 插件子进程 RPC 重入时不再丢宿主回调（隔离调试器 e2e 的 15s 超时根因），新增回归单测；该用例移出 quarantine |
| 安全（AI） | 结果链接仅放行 http/https；宿主 HTTP 代理加 4 MiB / 8 MiB 上限；密钥存储提示与实现对齐 |
| CI | `requirements-linux-ci.txt` 依赖审计转为阻断 |

审计细节见 `AUDIT_REPORT_2026-12-01.md` 附录 U（RPC）与附录 V（AI 模块），发布流程问题见附录 W。

## 本次发布遇到的两处基础设施问题

1. **首次运行在启动阶段失败**（steps 为空）：runner ↔ GitHub 的 Broker 连接被瞬时中断，
   属网络抖动，与代码无关；重跑即恢复。
2. **重跑失败于版本校验**：`installer_version.iss` 是 gitignored 的构建产物，
   自托管 checkout 的 `git reset --hard` 不会删除它，旧版本号残留导致误判。
   已在 `release.yml` 中修复：checkout 清理三类产物，版本步骤先用 `version.py` 重建再校验；
   并新增 `tests/test_v225_release_gate.py::test_release_workflow_cleans_stale_generated_files` 守卫。

## 验证方式

`release.yml` 的 `Verify release assets` 在发布后自动执行：下载 ZIP 与 `.sha256.txt`
重新计算并比对，再用 `resources/trusted_keys.json` 验证 Ed25519 签名；四项资产齐全才判
success。本次全部通过。

## 后续建议

1. 本轮改用「提交后移动 tag」的方式重试发布 —— 后续若再遇到发布链路问题，优先创建
   新补丁版本（避免同一版本号对应多个提交）；
2. 修复 GitHub Secret 传值后，删除 `release.yml` 的 runner 本地密钥兜底分支；
3. 隔离调试器断点 e2e 仍在 quarantine；Qt 偶发原生崩溃继续以分片 + 重试缓解。
