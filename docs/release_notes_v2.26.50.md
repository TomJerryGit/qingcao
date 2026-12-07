# QingCao Editor v2.26.50 发布说明

> 2026-12-07 · 上一发布：v2.26.49

本版为**稳定性修复版**，无新增功能与行为变更。

## 修复：远端面板刷新在 GC 期间崩溃

- **现象**：完整套件偶发 `0xC0000005`，仅在多个隔离插件测试连跑时出现；
- **根因**：`QDockWidget` 的 Python 包装在 Python GC 回收时被析构，Qt 随即发出
  `destroyed` 信号，回调 `_drop_panel` **在 GC 进行中重入解释器** → 原生崩溃；
- **修复**：
  - 移除 `dock.destroyed.connect(...)` 回调；
  - `stop_all()` 显式停止所有远程面板定时器并清空登记；
  - 测试侧 GC 前先 flush Qt 的 `DeferredDelete`，让 Qt 先完成延迟删除；
- **验证**：最小崩溃组合（demo + todo）由 100% 崩溃转为通过；
  `test_v225_isolated_ui.py` 连续 5 轮 × 8 用例通过；完整套件通过。

该用例已从 `tests/flaky_quarantine.json` 移除，清单只剩隔离调试器断点 e2e。

## 质量指标更正

原"TODO/FIXME 121 处"是统计口径问题：其中 36 处是产品词汇（TODO 面板、i18n 文案）、
24 处是测试样例数据、12 处是"检测 TODO 的工具本身"。按注释形态统计，
**真实技术债为 0**。详见 `docs/TODO_TRIAGE_2026-12-07.md`。

## 验证

- `ruff check` / `ruff format --check` 全绿；
- 完整套件（常规门禁，含原崩溃用例）通过；
- 版本一致性检查通过。

## 已知限制

- 隔离调试器断点 e2e 仍在 quarantine（依赖原生调试事件顺序）；
- `open_50mb` 本机 2.6~4.6 s 波动（Scintilla 原生加载为主）；
- Authenticode 未启用（按决定不做）。

## 包信息

| 文件 | 说明 |
|---|---|
| `QingCaoEditor-v2.26.50-windows.zip` | 免安装版 |
| `QingCaoEditor-v2.26.50-windows.zip.sha256.txt` | SHA256 |
| `QingCaoEditor-v2.26.50-windows.zip.sig` | Ed25519 签名 |
| `QingCaoEditor_Setup_v2.26.50.exe` | Windows 安装包 |
