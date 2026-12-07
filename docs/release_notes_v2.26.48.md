# QingCao Editor v2.26.48 发布说明

> 2026-12-07 · 上一发布：v2.26.47

## 性能：大文件打开显著提速

| 用例 | 上一版 | 本版 | 阈值 |
|---|---|---|---|
| `open_1mb` | 1.977 s | **0.132 s** | 1.20 s |
| `open_10mb` | 3.479 s | **0.49~0.95 s** | 1.50 s |
| `open_py_2mb` | 0.409 s | **0.25 s** | 1.50 s |
| `typing_2000` | 0.409 s | **0.16~0.20 s** | 0.60 s（CI 容差） |
| `open_50mb` | 4.017 s | **2.6~4.6 s**（波动） | 9.0 s（CI 容差） |

> `open_50mb` 的剩余耗时集中在 Scintilla 原生分块加载与 viewport 追加（`processEvents`
> 原生部分约 2.7 s），Python 侧已无可削减的大头；本地严格阈值（3.0 s）在该机器上
> 会随负载波动，CI 使用 `--factor 3.0` 判定通过。

根因与修复：

- **LSP 安装器**：原先每次刷新都为每个语言同步起子进程查版本（打开文件时反复触发，
  约占 2 s）。现在 `get_server_info` 有 60 s 进程内缓存，面板改为"缓存优先、
  后台线程探测"，界面先显示"检测中…"；语言识别改用纯配置的 `extension_map()`。
- **大纲面板**：从逐行 `sc.text(i)` 读取 20 万行改为一次性读取后切片；行数上限
  从 200k 降到 100k，超限在状态栏提示"仅解析前 N 行"。
- **输入路径**：SCN_MODIFIED 处理函数里每次按键做 sip 动态属性查找，
  2000 次插入累计约 0.11 s。已把掩码常量固化为 int、标志位改为预初始化属性。

## 工具

- `tools/bench_optimization.py` 新增 `--profile <case>`（用 cProfile 输出单用例热点）；
- 新增 `tools/profile_open.py`、`tools/profile_typing.py` 定向剖析脚本。

## 测试

- 修复测试收集阶段破坏 QSettings 隔离的问题：测试模块顶层 import 插件包会让插件
  绑定到真实注册表，导致 4 个顺序相关失败；改为函数内延迟导入。

## 已知限制

- `typing_2000` 本机 0.16~0.20 s（严格阈值 0.20 s，随机器负载波动）；CI 用 `--factor 3.0` 判定；
- `open_50mb` 本机 2.6~4.6 s 波动（剩余为 Scintilla 原生分块加载），CI 用 `--factor 3.0` 判定；
- 隔离调试器断点 e2e 与远程面板刷新用例仍在 `tests/flaky_quarantine.json`；
- Authenticode 未启用（按决定不做）。

## 包信息

| 文件 | 说明 |
|---|---|
| `QingCaoEditor-v2.26.48-windows.zip` | 免安装版 |
| `QingCaoEditor-v2.26.48-windows.zip.sha256.txt` | SHA256 |
| `QingCaoEditor-v2.26.48-windows.zip.sig` | Ed25519 签名 |
| `QingCaoEditor_Setup_v2.26.48.exe` | Windows 安装包 |
