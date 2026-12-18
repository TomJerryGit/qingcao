# 评估问题处置计划 · 2026-12-18

依据：[EVALUATION_2026-12-18.md](EVALUATION_2026-12-18.md)（v2.26.50 独立评估，总评 3.3/5）。
本文件是「如何做」的执行清单：先修真话，再修结构，最后做需要负责人拍板的决策。

> **执行进度（2026-12-18 下午）**：i18n 真实覆盖率门禁、异常/静默 pass 基线、main() 拆分、
> tmp_path 隔离 + 覆盖率门禁、完整传递依赖锁、性能数据版本留档这 6 项已落地并自测，
> 落地细节与复验命令见 [QUALITY_GATES_2026-12-18.md](QUALITY_GATES_2026-12-18.md)。
> 许可证路线（D1）：负责人已选定 **方案 B（按 GPLv3 合规分发）**，并已落地——新增 GPLv3/LGPLv3
> 全文、发行版许可说明、源码归档与发布许可门禁，详见 [THIRD_PARTY_NOTICES.md](../THIRD_PARTY_NOTICES.md)
> 与 [QUALITY_GATES_2026-12-18.md](QUALITY_GATES_2026-12-18.md) 第 7 节。

## 处置原则

1. **先修事实，不先修观感**：可验证的数字、声明、README 先改到真实；再谈重构。
2. **门禁必须量到目标**：不再用「预选语料 100%」代表「整库 100%」；绿灯要能对应真实完成度。
3. **每项都有验收命令**：不写只有形容词的完成标准。
4. **需要决策的不擅自决定**：许可证路线（商业 / GPL / 换绑定）由负责人或法务拍板。

---

## 一、本轮已完成的低风险修复（2026-12-18）

| 编号 | 改动 | 文件 | 验收（本轮已跑） |
|---|---|---|---|
| A1 | i18n 报告改用真实数据：en_US 整库模板 14.1%、重点 UI 41.3%、菜单动作 95.6%；补 ja/ko（12.3% / 35.0%）与 zh_TW（100% / 95.1%） | `docs/i18n_coverage_report.md` | 与 `tools/i18n_coverage.py --lang …` 输出一致 |
| A1 | 工具输出与报告说明改写：区分「模板覆盖率」「重点 UI」「预选语料覆盖率」；`--check` 输出同时显示整库与重点 UI；修正 `--lang zh_TW` 时表头写「英文映射」的 bug | `tools/i18n_coverage.py` | `python tools/i18n_coverage.py --lang en_US --out <tmp>`；`--lang ja_JP` |
| A1 | README 不再说 English「officially supported」：改为写明部分翻译与真实数字 | `README.md`（界面语言 / 国际化） | 人工读；测试 `tests/test_v220_i18n_official.py` 仍通过 |
| A2 | README 结构修复：删除插件示例提前闭合的围栏；修复开发段缺失的代码块结束符与「代码检查/运行测试/打包」标题；修复 FAQ、贡献、Bug 报告排版 | `README.md` | 围栏 26 个、成对；本地链接无失效 |
| A2 | README 删除 Lite 已冻结的「给插件评分 → 插件市场」整段与重复的「插件开发」尾巴；统一 GitHub 地址为远程 origin `TomJerryGit/qingcao` | `README.md` | 人工读；链接检查 |
| A2 | README 截图不再「待补充」，改用 `docs/theme_baseline/window_dark_night.png`（v2.26.43 基线）并注明采集时间 | `README.md` | 图片存在 |
| A3 | 删除 `app/main_common.py` 中已过时的「exporter 全仓零引用 / 待接线契约」整段，改为一句已接线说明 | `app/main_common.py` | 语法/AST + ruff |
| B | 新增第三方许可工作稿：直接依赖许可证表、PyQt5/QScintilla 的 GPLv3 风险、发布前检查清单 | `THIRD_PARTY_NOTICES.md` | 人工复核；**不是法律意见，需法务确认** |

回归验证（已跑）：

- `python -m ruff check . --no-cache` → 通过；
- `ruff format --check tools/i18n_coverage.py`（cache 指向可写目录）→ 通过；
- `pytest -q -p no:cacheprovider tests/test_v219_i18n_longtail.py tests/test_v219_i18n_longtail5.py tests/test_v220_i18n_official.py tests/test_v221_zh_tw.py tests/test_version.py tests/test_workspace_trust.py tests/test_plugin_permissions.py` → 全部通过（rc=0）。

> 说明：`docs/EVALUATION_2026-12-18.md` 记录的是**修复前**的评估事实；
> 上面的「已完成」不改变该报告的历史结论，只表示处置已开始。

---

## 二、需要你/法务先拍板的事（阻塞后面的动作）

| 决策 | 选项 | 推荐 | 影响 |
|---|---|---|---|
| **D1 许可证路线** | A. 买 Riverbank 商业许可（保留 MIT 分发）<br>B. 按 GPLv3 合规分发（改 LICENSE 说明、提供对应源码）<br>C. 换 LGPL 的 PySide6（工程大） | 先查是否已有商业许可；否则 **B** 最快 | 决定 README/LICENSE/安装包怎么改、Release 要不要附源码；未定时**不要公开分发二进制** |
| **D2 i18n 目标** | A. 把 English / ja / ko 补到「官方支持」标准<br>B. 降级口径为「部分翻译 / 实验性」 | **B 立即做**（README 已改），A 作为后续版本目标 | 决定是否投入翻译与是否设置更高门禁 |
| **D3 仓库清理** | 是否允许删除工作区 44 个 `*.bak*`、把根目录审计稿/一次性修复脚本移入 `docs/internal/` + `_archive/` | 允许归档，不直接删除 | 影响新贡献者的第一印象与搜索噪声 |
| **D4 门禁收紧** | 是否接受 CI 用「整库模板覆盖率 / 重点 UI 覆盖率」的**只降不升**底线（当前基线：en 14.1/41.3、zh_TW 100/95.1、ja 12.3/35.0） | 接受；阈值写入 CI，随翻译进度上调 | 新增中文字符串会触发覆盖率回归，需要同步补译或接受审阅 |

在决策前，我已把 README 改成不夸大的表述；**没有**擅自改 LICENSE、发布流程或删除 `.bak`。

---

## 三、第 1 周（P0/P1，恢复可信度）

- [ ] **B1 许可证**：按 D1 落地——更新 LICENSE/README 段落，把 `THIRD_PARTY_NOTICES.md` 与 GPL/LGPL 全文加入 `build.py` 的产物与安装器；Release 页面附源码（若选 B）。
- [ ] **A1 真门禁**：给 `i18n_coverage.py` 增加 `--min-template`、`--min-ui`；在 `.github/workflows/test.yml` 为每种语言写入上表基线（只升不降）。保留 `--min-corpus` 但重命名为「预选语料」以免再被误读。
- [ ] **A1 翻译补缺**：至少把 `ui/welcome_widget.py`（13.2%）、`menu_builder_mixin.py`（26.9%）的英文补齐；ja/ko 先宣布为实验性。
- [ ] **A2 文档复核**：按新 README 跑一次链接/围栏检查，把过期截图、旧字数（「1.4 s」等）按当前实测更新或注明采集日期。
- [ ] **C1 异常/日志基线**：写 `tools/check_exception_debt.py`（统计 `except Exception: pass` 与宽泛 except 数量，写入基线文件，CI 只允许下降）；新代码改 `logging`；先修关键路径（文档保存、会话、恢复、密钥存储、可信插件表）的静默异常。
- [ ] **C2 拆 `main()`**：把 `app/main_run.py::main`（752 行）按启动阶段拆成 4–6 个纯函数（参数解析、单实例、主题、插件、恢复、收尾），先加特征测试再加提取，行为不变。

验收：`ruff check .`、CI lint/测试全绿；新增 `check_exception_debt` 基线对比为 0 增长；i18n 真门禁在未改翻译时不下降。

---

## 四、第 2 周（P1/P2，让证据可复现）

- [ ] **D 测试卫生**：把写真实 `data/` 的测试改 `tmp_path`（本轮 4 个 PermissionError 的直接原因）；给主窗口/全局单例类的测试恢复隔离或改用进程级 fixture；尽量删去 `gc.freeze()/gc.collect()` 这类全局稳定化补丁（先补可复现崩溃的最小用例）。
- [ ] **D 覆盖率**：CI 增加 `pytest --cov=app --cov=core --cov=infrastructure --cov-report=term`，把当前实测值作为底线；删除/归档 10-14 的旧 `.coverage`。
- [ ] **A4 性能证据**：把 `data/perf_latest.json` 的结构（机器、提交、日期、样本）写入 CI 产物并在仓库留档；把 12-07 自评的数字重跑后更新；`open_50mb` 标分布不写单值。
- [ ] **C4 完整锁**：用 `pip-compile --generate-hashes`（或 uv）生成含传递依赖的完整锁（当前 lock 只有 11 个直接依赖）；把 `pip install -r requirements-lock.txt --require-hashes` 写进 README 与发布流程验证。
- [ ] **C3 仓库整理**：按 D3 归档根目录脚本、审计稿件与 `docs/` 内部文档（`docs/internal/`）；用户文档只保留 quickstart / features / shortcuts / faq / plugin_dev / api。

验收：任意新环境 `pip install --require-hashes` 可复现；CI 上有覆盖率数字；perf 的原始 JSON 与版本/提交可对照。

---

## 五、第 3–4 周（P2/P3，长期结构）

- [ ] **C2 长函数/大文件**：对 >100 行的 62 个函数建立名单，优先拆 7 个 >200 行的；把文件行数上限作为评审约定，不再为凑行数机械拆模块。
- [ ] **E 插件 API**：把内置插件对 `api.win` 的残留调用迁到 `get_main_window()`；在 README 隐私段明说「插件权限是 API 级声明，不是沙箱」；`secure_storage` 的明文降级也写进入。
- [ ] **F 产品边界**：在 README/首启向导/菜单三处统一「Lite 不做的」；重新审视 15 个插件与 1 名维护者、每周 ≤8h 的预算是否匹配。
- [ ] **可选**：Authenticode 代码签名（如打算公开分发）；用户任务测试（安装→编辑→保存→运行→调试）与真实桌面走查。

---

## 六、验收口径（Definition of Done）

| 问题 | 当前 | 完成标准 |
|---|---|---|
| i18n 宣称 | README 已改真话；报告已重生成 | CI 真实覆盖门禁 + 文档无过时 100% 数字 |
| README 结构 | 围栏/链接/标题已修复 | 站点构建与 Markdown 检查通过（可在 CI 加 markdownlint/link check） |
| 许可证 | 有工作稿，未决 | D1 已落地 + 许可文件随产物分发 |
| 异常/日志 | 2,444 宽泛 / 974 pass-only / 1,400 print | 新代码无增长；关键路径有 logging；基线持续下降 |
| 大函数 | main 752 行 | main ≤100 行，按阶段可测试 |
| 性能/锁/覆盖率 | 数据过期 / 锁只直接依赖 / 无覆盖率 | 可复现、可对照、CI 留痕 |
