# v2.26.48 发布验证记录

- **发布日期**：2026-12-07（`published_at` 2026-12-07T06:50:39Z）
- **Tag**：`v2.26.48` → 提交 `b154068`
- **Release**：id `471908915`，https://github.com/TomJerryGit/qingcao/releases/tag/v2.26.48
- **CI 运行**：Release `#162`。测试（309 文件、3 分片）、构建、打包、ISCC、签名密钥、
  安装包全部成功；`Release (Python)` 打印 `RELEASE_OK` 且草稿自动转公开，
  但该步骤仍以 exit 1 结束（见下方"流程缺陷"）。`Verify release assets` 因此被跳过，
  本记录为独立复核。

## 资产清单（API 记录）

| 文件 | 大小 | GitHub 记录的 sha256 digest |
|---|---|---|
| `QingCaoEditor-v2.26.48-windows.zip` | 63,885,304 B（60.93 MB） | `0598f1407e6c0b0b80479cc8d2df4d91983a63ac624c9899c29be62779839d04` |
| `QingCaoEditor-v2.26.48-windows.zip.sha256.txt` | 102 B | `b35d5100d04d49c13c2bd74e88f9d702f4fb0c76dac34ddc8f32b968565b6070` |
| `QingCaoEditor-v2.26.48-windows.zip.sig` | 88 B | `3bca438d5e2cad32f7a4bcac848d95ae1138f6f3f9d773c231567c8040574785` |
| `QingCaoEditor_Setup_v2.26.48.exe` | 46,189,393 B（44.05 MB） | `089bf7c6fccd2eec0fa26804a397bc6d44a26409bd209635ec48d176b54fcb05` |

相对上一发布（v2.26.47）ZIP **−1.24 MB（−2.0%）**。

## 独立复核（本次实测）

```
# 下载（gh，已登录）
gh release download v2.26.48 --repo TomJerryGit/qingcao \
   --pattern '*sha256*' --pattern '*.sig' --pattern '*windows.zip'

# 重算 SHA256
计算=0598F1407E6C0B0B80479CC8D2DF4D91983A63AC624C9899C29BE62779839D04
期望=0598F1407E6C0B0B80479CC8D2DF4D91983A63AC624C9899C29BE62779839D04
匹配=True

# Ed25519 验签（resources/trusted_keys.json）
1f32f745 -> False
2a039275 -> True
```

## 本版内容

| 类别 | 变化 |
|---|---|
| 性能 | `open_10mb` 3.48 → 0.49~0.95 s；`open_1mb` 1.98 → 0.13 s；`typing_2000` 0.409 → 0.16~0.20 s |
| LSP | 探测缓存 60 s；面板"缓存优先、可见时才探测"；语言识别改用纯配置 `extension_map()` |
| 大纲 | 一次性读取后切片；上限 100k 行；>50 万行直接跳过并提示 |
| 字符统计 | 改用 Scintilla 原生 `SCI_COUNTCHARACTERS`（中文计数已验证正确） |
| 输入 | SCN_MODIFIED 热路径去掉 sip 动态属性查找 |
| 测试 | 修复测试收集阶段 QSettings 隔离被破坏；GC 固定到测试边界（消除 import 期 GC 崩溃） |
| 工具 | `bench_optimization.py --profile`；新增 `profile_open.py`、`profile_typing.py` |

## 流程缺陷（Z-5，已修，下一版生效）

`Release (Python)` 步骤在发布成功后仍返回 1。已知原因方向：
`Start-Process` 的 `ExitCode` 可能为 `$null`，且 GitHub 的 powershell 包装会在末尾
`exit $LASTEXITCODE`（继承到非零值）。

修复（`release.yml`）：退出码为 `$null` 时以日志中的 `RELEASE_OK` 兜底判定，
并在成功路径显式 `exit 0`；`test_v225_release_gate.py` 增加守卫断言。
由于 v2.26.48 已发布，该修复将随下一版本生效。

## 结论

- 四个资产齐全，SHA256 与 Ed25519 签名均通过独立验证；
- 发布内容（性能优化）与发行说明一致；发布说明正文已同步修正过时的"已知限制"；
- CI 的失败是步骤退出码语义问题，不影响产物，已在 Z-5 修复。
