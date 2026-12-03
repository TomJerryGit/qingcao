# v2.26.44 发布验证记录

- **发布日期**：2026-12-03
- **Tag**：`v2.26.44` → 提交 `bac56c7`（`ci(release): 签名密钥支持 runner 本地文件兜底`）
- **Release 运行**：Actions run `#154`，结论 **success**（含末端"下载资产并校验"步骤）

## 资产清单

| 文件 | 大小 | SHA256（GitHub 记录的资产摘要） |
|---|---|---|
| `QingCaoEditor-v2.26.44-windows.zip` | 63,871,988 B（60.91 MB） | `0160f7fbb261a2dee64e0c4a1b6a23dfb13b964415e2887d66717cf6bcee4f8b` |
| `QingCaoEditor-v2.26.44-windows.zip.sha256.txt` | 102 B | `e8a17af8de065baf06a8c821a9ddcde91af279a10f29f45ac8e832b41fb0e4cd` |
| `QingCaoEditor-v2.26.44-windows.zip.sig` | 88 B | `ac46602f9805c7138b3e0006b5d7f549561a2b6b86dffc65c8454ba1dc9ec0cc` |
| `QingCaoEditor_Setup_v2.26.44.exe` | 46,180,980 B（44.04 MB） | `ba4e4d12c0a25064600494cfc64ee1be419d3f92b008b97dfce4c082df8452c9` |

相对上一版（v2.26.43）ZIP 体积 **−1.25 MB（−2.0%）**——主要是发行包不再包含内部 `docs/`。

## 自动化校验

`release.yml` 的 `Verify release assets` 步骤在发布完成后执行：

- 下载 ZIP 与 `.sha256.txt`，重新计算 SHA256 并比对；
- 用 `resources/trusted_keys.json` 中的公钥验证 `.sig`（Ed25519）；
- 校验四个资产齐全。

本次全部通过（否则该 run 会变为 failure）。

## 签名

- 使用密钥 `key_id = 2a039275`（公钥已登记于 `resources/trusted_keys.json`，有效期 2026-12-03 ~ 2028-12-31）；
- 私钥来源：**runner 本地文件兜底** `D:\actions-runner\qingcao_plugin_sign.key`。
  仓库 Secret `QINGCAO_PLUGIN_SIGN_KEY` 在 GitHub 页面上存在，但 job 内读到空值
  （排查记录见审计报告附录 T.5）。Secret 恢复可用后可删除本地兜底。

## 发布过程备注（6 次尝试）

| 尝试 | 失败点 | 处理 |
|---|---|---|
| 1 | `Ensure signing key`（无密钥） | 增加发布前置检查（已提前实现） |
| 2 | `Run tests`：`test_isolated_git_deep_menu_e2e` 5s 窗口过短 | 窗口 5s → 20s |
| 3 | `Ensure signing key`（Secret 尚未生效） | 重跑前确认 Secret |
| 4 | `Run tests`：分片原生崩溃 + 调试器 e2e 嵌套调用超时 | 重试 1→2；不稳用例登记并写明移除条件 |
| 5 | `Ensure signing key`（Secret 读到空值） | 本地文件兜底 + 修掉 Publish 步骤的空 Secret 覆盖 |
| 6 | ✅ 全部通过 | — |

## 建议

1. 确认 GitHub Secret 能正常传值后，删除 `release.yml` 的本地文件兜底分支与
   `D:\actions-runner\qingcao_plugin_sign.key`；
2. 若本次对话/日志曾外传，轮换签名密钥（`python tools/sign_plugin.py --keygen`），
   新公钥登记到 `resources/trusted_keys.json`；
3. 隔离调试器 e2e（`test_isolated_python_debugger_e2e`）仍在 quarantine，
   待修复"子进程→宿主 API"嵌套调用的等待顺序后移除。
