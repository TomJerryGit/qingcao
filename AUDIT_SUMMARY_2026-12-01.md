# 青草编辑器 v2.26.43 审计摘要

> 详细证据、逐条修复与被否决的方案见 [AUDIT_REPORT_2026-12-01.md](AUDIT_REPORT_2026-12-01.md)。
> 本文件只保留**结论、行为变更与待办**，供决策与验收使用。

## 一句话结论

审计发现的 **40 项问题已全部修复并验证**；过程中还修掉了 CI 里三个"永远绿"的假门禁
与 5 个连带缺陷。本地全量 **1538 passed / 5 skipped / 0 failed**，CI 阻断门禁全绿，
打包链路首次实测通过。

## 数字

| 指标 | 数值 |
|---|---|
| 审计问题 | 40（P0 1、P1 9、P2 31） |
| 已修复 | 40（另修掉审计中新发现的 5 个缺陷） |
| 改动规模 | 97 个代码/配置文件，+4187 / −2320 行（另有审计报告与摘要） |
| 提交数 | 25 |
| 新增模块/工具 | 7 个（草稿、插件安装/校验/安全、依赖锁、仓库卫生、hash 生成） |
| 新增测试 | 4 个新文件 27 个用例 + 28 个既有测试文件补充用例 |
| 全量测试 | 1538 passed / 5 skipped / 0 failed（1543 节点） |
| CI | 阻断门禁全绿（lint、版本一致、翻译、`linux-import`、锁文件审计、**Ubuntu 全量**、Windows 全量分片） |

## 用户可见的行为变更（发版说明需要写）

1. **保存不再静默覆盖**：文件被外部修改过、或当前编码无法表示文本时，保存会要求确认。
2. **保存默认不再改写字节**：默认不裁剪行尾空白、不补末尾换行（原默认开启）。
3. **插件安装更严格**：无哈希/无签名的插件需要显式确认；注册表 TLS 校验不可关闭；
   权限变更后需重新确认（按权限集合指纹）。
4. **更新检查改为首次询问**：默认不联网，用户同意后才检查。
5. **崩溃报告外发前脱敏**：路径与用户名会被替换。
6. **发行包不再包含内部 `docs/`**（约 300 个文件，显著减小体积）。

## 必须做的三件事

1. **打 tag 前**确认发布环境有 `QINGCAO_PLUGIN_SIGN_KEY`（`QINGCAO_REQUIRE_SIGNING=1`
   会强制校验，缺失即失败——这是设计意图）。
2. **插件注册表尽快下发 `file_hash`**，否则用户安装未签名插件会多一次确认。
3. **安装包验证**：本机未装 Inno Setup，`build_installer.py` 未实跑；需在 CI 或装了
   ISCC 的机器上验证一次。

## 已知限制（非缺陷，已文档化）

- 同用户进程仍可注入合法的 IPC 消息：这类进程本就能读写你的文件，因此没有做"伪认证"，
  只加了长度与字段校验。
- 插件默认在主进程内运行（可选 `"sandbox": true` 走子进程）。它是 API 级权限门控，
  **不是安全沙箱**。
- Java 内嵌运行控制台仅支持 Windows（`run_batch` 用 `cmd.exe`，批处理为 `.bat`）。
  该用例已登记在 `tests/linux_known_failures.txt`，附原因与移除条件；
  Linux 全量测试现在是**阻断**门禁，其余用例必须真实通过。

## 如何复验

```powershell
cd D:\QingCaoEditor

# 1) 静态检查
ruff check .
ruff format --check tools tests

# 2) 关键门禁
python tools/check_version.py
python tools/check_lock.py --require-hashes
python tools/gen_lock_hashes.py --check
python tools/check_repo_hygiene.py

# 3) 全量测试（约 10 分钟）
python -m pytest -q --timeout=180

# 4) 打包（约 3–5 分钟，产出 dist/QingCaoEditor）
python build.py --clean --no-upx --quiet
```

## 关键文件

| 文件 | 作用 |
|---|---|
| `AUDIT_REPORT_2026-12-01.md` | 详细报告（附录 C～R 为逐批修复记录） |
| `tools/check_lock.py` | 依赖锁一致性校验（`--require-hashes`） |
| `tools/gen_lock_hashes.py` | 从 PyPI 元数据补 hash / 生成审计用无 hash 清单 |
| `tools/check_repo_hygiene.py` | 根目录杂物与构建产物检查 |
| `tools/check_version.py` | 版本一致性（含 installer 版本文件） |
| `docs/plugin_sandbox.md` | 插件隔离的真实边界说明 |

## 审计方法

三类证据分层标注：**实测**（复现脚本/压测）、**读码**（grep + 引用链）、**静态**（配置/依赖）。
每个修复都配回归用例；CI 中新增的门禁会持续防回归，而不是一次性结论。
