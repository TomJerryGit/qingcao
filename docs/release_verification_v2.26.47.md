# v2.26.47 发布验证记录

- **发布日期**：2026-12-07（`published_at` 2026-12-07T01:42:59Z）
- **Tag**：`v2.26.47` → 提交 `2fffa1b`
- **Release**：id `471687144`，公开地址 https://github.com/TomJerryGit/qingcao/releases/tag/v2.26.47
- **CI 运行**：Release `#161`（`2fffa1b`）。测试阶段分片 2 在 fixture teardown 触发原生崩溃，
  runner 走逐文件兜底后继续；发布步骤创建草稿并成功上传四个资产，但在"校验"环节因
  **草稿 Release 无法通过 `/releases/tags/{tag}` 读取**（GitHub 对草稿返回 404）而误判
  "缺少资产"退出（审计 Z-4）。草稿随后被手动发布，本记录为独立复核。

## 资产清单（API 记录）

| 文件 | 大小 | GitHub 记录的 sha256 digest |
|---|---|---|
| `QingCaoEditor-v2.26.47-windows.zip` | 63,880,467 B（60.92 MB） | `88bdaebc84264386d81f11ad3f4a764e0a5f681421933d9528a48c94888e7099` |
| `QingCaoEditor-v2.26.47-windows.zip.sha256.txt` | 102 B | `5d44773876c0caa29c268e2ea2a22b7008fde4389ba6dd363dd1103a509244f1` |
| `QingCaoEditor-v2.26.47-windows.zip.sig` | 88 B | `4ab4a0f33018deceffffc5d987565d331fe242f58e66c25c5113b4505a0b87a0` |
| `QingCaoEditor_Setup_v2.26.47.exe` | 46,188,400 B（44.05 MB） | `8389f38b0297e88ae557a61fd40c78f358b901d02f3f845475f61f96bb2de3ef` |

相对上一发布（v2.26.45）ZIP **−1.24 MB（−2.0%）**。

## 独立复核（本次实测）

```
# 1. 下载资产（gh，已登录）
gh release download v2.26.47 --repo TomJerryGit/qingcao \
   --pattern '*sha256*' --pattern '*.sig' --pattern '*windows.zip'

# 2. 重算 SHA256 并与 .sha256.txt 比对
计算值: 88BDAEBC84264386D81F11AD3F4A764E0A5F681421933D9528A48C94888E7099
期望值: 88BDAEBC84264386D81F11AD3F4A764E0A5F681421933D9528A48C94888E7099
匹配: True

# 3. Ed25519 验签（resources/trusted_keys.json）
1f32f745 -> False
2a039275 -> True
signature_valid=True
```

- ZIP 的本地重算摘要与 Release 附件、`.sha256.txt` 三方一致；
- 签名由信任清单中的 `key_id = 2a039275` 验证通过（该密钥 not_before 2026-12-03）。

## 本版内容

| 类别 | 变化 |
|---|---|
| AI 助手 | 配置对话框「🔍 自动识别」（Ollama / LM Studio / vLLM / LocalAI + 6 种环境变量 Key，只填表不保存）；404 提示给出 `ollama list`/`ollama pull` 与 Provider/Model/base_url |
| 安全 | 外链白名单统一到 `core/safe_links.py`（http/https），覆盖插件市场、Markdown 预览、AI 结果；宿主 HTTP 代理 4 MiB / 8 MiB 上限 |
| 发布与 CI | 发布步骤 15 分钟硬超时 + 无缓冲日志；job 超时 60 分钟；草稿优先发布；runner 清理被忽略的生成物；Linux 依赖审计转阻断 |
| 稳定性 | 插件子进程 RPC 重入不再丢回调（隔离调试器 15s 超时根因）；远程面板 refresh 加 `_stopping` 守卫 |
| 工具 | `push.cmd` / `tools/push_release.py`（预检、提交、推送、打/移 tag、失败重试） |

## 遗留问题（与发布相关）

1. **Z-4 已修复**（`f6d4d09`）：校验改用 release id，并复用已存在的同名草稿；
   下次触发发布应能端到端跑通。
2. 测试阶段仍有原生崩溃（fixture teardown），目前依赖分片重试 + 逐文件兜底；
   本版发布即受其拖累（耗时增加，但结果不受影响）。
3. `v2.26.46` 无 Release（内容已并入本版），其 tag 仍在仓库中，可按需删除。

## 结论

- 发布资产齐全、摘要与签名均通过独立验证；
- 发布流程本身已修复两个真实缺陷（Z-3 草稿优先、Z-4 按 id 校验），下一版可自动化完成。
