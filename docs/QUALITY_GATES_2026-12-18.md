# 2026-12-18 质量门禁与整改落地记录

对应 [EVALUATION_2026-12-18.md](EVALUATION_2026-12-18.md) 与
[REMEDIATION_PLAN_2026-12-18.md](REMEDIATION_PLAN_2026-12-18.md)。
下列六项均已实现并自测；许可证路线（D1）随后选定 **方案 B（按 GPLv3 合规分发）**，见第 7 节。

## 1. i18n 真实覆盖率「只升不降」门禁

- 新基线：[tools/i18n_baseline.json](../tools/i18n_baseline.json)
  - en_US：整库模板 14.0% / 重点 UI 41.3%
  - zh_TW：100.0% / 95.0%
  - ja_JP、ko_KR：12.3% / 34.9%
- [tools/i18n_coverage.py](../tools/i18n_coverage.py) 新增 `--min-template`、`--min-ui`、`--baseline`；
  `--check` 读取基线后对**整库模板覆盖率**与**重点 UI 覆盖率**同时判定，不达标退出码 1。
  旧的 `--min-corpus` 仍保留，但只代表 597 条预选语料；输出中同时显示两组数字，不再混淆。
- CI：`.github/workflows/test.yml` 的 i18n step 与 `.github/workflows/lint.yml` 的 PR test job
  均调用 `--check --min-corpus 100`（en / zh_TW / ja_JP / ko_KR）。新增中文字符串而不补翻译，
  PR 会因覆盖率跌破基线而红。
- 新测试：[tests/test_i18n_coverage_ratchet.py](../tests/test_i18n_coverage_ratchet.py)。
- 复核：
  ```powershell
  python tools/i18n_coverage.py --check --min-corpus 100
  python tools/i18n_coverage.py --check --min-corpus 100 --lang ja_JP
  ```
  本轮四条命令均 exit 0；故意抬到底线 99 时 exit 1（新测试覆盖）。

## 2. 宽泛异常 / 静默 pass 债务基线（只降不升）

- 新工具 [tools/check_exception_debt.py](../tools/check_exception_debt.py)：
  - AST 扫描 `app/core/ui/infrastructure/plugins`（299 个源文件）
  - `broad` = `except Exception`、`except BaseException`、裸 except；
  - `silent` = 上述处理体只有一个 `pass`；
  - 每个文件与总量都**不得高于**基线；基线没有的新文件出现债务直接失败。
  - `--write-baseline` 只允许收紧（比基线高会拒绝，除非 `--force` 显式放松）。
- 新基线 [tools/baselines/exception_debt.json](../tools/baselines/exception_debt.json)。
  - 重要修正：此前统计 2,444 / 974 漏掉了 4 个带 UTF-8 BOM 的文件（`ast.parse` 直接失败被跳过）。
    修好 BOM 处理后实际为 **2,457 broad / 982 silent**。本轮关键路径 logging 改造后收紧到
    **2,456 / 976**（236 个文件有债务）。
- CI：`.github/workflows/lint.yml`（PR，必跑）与 `.github/workflows/test.yml` 都加了该门禁。
- 新测试：[tests/test_exception_debt_gate.py](../tests/test_exception_debt_gate.py)。
- 关键路径改用 logging（`logging.getLogger("QingCao.*")`，在 `setup_logging` 的 handler 之下）：
  - `core/document_core.py`：打开/保存/重载/行尾转换/文件监听/外部变更检测（12 处 print→logger），
    并给保存后 mtime 等静默异常补日志（`except OSError` 收窄）。
  - `core/secure_storage.py`：后端检测/保存/读取/删除/迁移（生产代码 print 全迁 logging）。
  - `core/plugin_guard.py`：可信插件表加载失败不再静默。
  - `app/session_save.py`、`app/session_restore.py`：保存/恢复/备份/草稿恢复等 32 处 print→logger。
  - 新增测试 `tests/test_main_run_split.py` 之外的原有日志/捕获测试均通过（见验证）。

## 3. 拆分 app/main_run.py 的 main()（752 行 → 26 行）

- `main()` 现在只做编排；启动阶段拆为 15 个模块级 helper（保留原有顺序/分支/返回值）：
  `_parse_cli`、`_bootstrap_runtime`、`_create_application`、`_create_splash`、
  `_check_crash_recovery`、`_create_main_window`、`_prepare_window`、`_show_main_window`、
  `_close_splash`、`_deferred_init`、`_schedule_deferred_init`、`_write_plugin_report`、
  `_start_plugin_report_timer`、`_run_event_loop`、`_shutdown`。
- 期间只删/压缩了重复的历史注释以满足 `<800` 行预算；总文件 **790 行**（原 766，仍 <800）。
- 新测试：[tests/test_main_run_split.py](../tests/test_main_run_split.py) 锁定：
  helper 全在、main ≤120 行、文件 <800 行、`_parse_cli --help/--version` 语义、
  `main()` 的 12 步调用顺序，以及窗口创建失败早退。
- 回归：`test_v224_architecture_split.py`、`test_preferences_wiring.py`、`test_wiring_audit.py`、
  `test_hygiene_and_update.py`、`test_multi_instance.py` 等 11 个源码扫描/架构测试文件全部通过；
  `python main.py --version` / `--help` 正常。
- 未做（超出本轮）：拆 `_prepare_window`(128 行)、`_deferred_init`(122 行) 等 helper 的下一层。

## 4. 测试改 tmp_path 隔离 + 覆盖率门禁

- 数据隔离（本轮之前会写仓库 `data/` 的 5 个用例）：
  - `tests/test_plugin_batch4.py::test_bench_realistic_and_ai_fast`：`bench_plugins.py --json <tmp>`
  - `tests/test_plugin_ui_adapt.py::test_analyze_plugins_runs`：`analyze_plugins.py --out <tmp>`（新增该参数）
  - `tests/test_plugin_ui_adapt.py::test_bench_plugins_runs_with_warmup`：同上 `--json <tmp>`
  - `tests/test_v226_first5_e2e.py::test_first_run_to_sample`、`tests/test_v226_wizard_apply.py`：
    设置 `QINGCAO_SAMPLES_DIR=<tmp>`（`ui/first_run_wizard.py::_samples_dir()` 支持环境变量覆盖）
- 在沙箱限制下这 5 个用例现已通过（之前 `PermissionError: data/...`）。
- CI 覆盖率：`.github/workflows/lint.yml` 的 test job 安装 `pytest-cov`，pytest 命令增加
  `--cov=app --cov=core --cov=ui --cov=infrastructure --cov-fail-under=45`
  并把 `coverage.xml` 写出。
- 2026-12-18 实际测量（Windows，全量 1,614 用例，`--cov` 口径，全权限复跑）：
  **总覆盖率 48.50%**（app 41.8% / core 55.0% / ui 46.7% / infrastructure 46.3%，
  statements 49,130）；CI 底线取 45% 留出 Linux/平台差异余量，后续可上调。
- 注：沙箱下还剩 6 个需要本机命名管道/QProcess 的用例（非 data 写入）无法执行；
  放开沙箱后全量通过。

## 5. 完整传递依赖锁（27 包 / 全 hash / 含 marker）

- `requirements-lock.txt` 现在是完整闭包：11 个直接依赖 + 16 个传递依赖，共 **27 个 pin**、**504 行**、每条都有 sha256。
  - 例：`PyQt5-Qt5==5.15.2`、`urllib3==2.8.0`、`cffi==2.1.0`、`pillow==13.0.0`、`pywin32-ctypes==0.2.3` 等。
  - 环境 marker 保留（如 `sys_platform == "win32"`、`python_version < "3.12"`）。
- 生成方式（如实说明）：`pip-compile --generate-hashes` 在本机慢网下超过 20 分钟仍未结束被中止；
  改用「2026-12-18 已安装环境（Python 3.11 / win32）的 `importlib.metadata` 依赖闭包 +
  PyPI JSON API 的 sha256」生成。`pip install --dry-run` 也因下载慢未完成，**未做 pip 安装实测**；
  两个本地校验器均通过。
- 验证：
  - `python tools/check_lock.py --require-hashes --verbose` → OK，11 个直接依赖全锁，另有 16 个非直接依赖
  - `python tools/gen_lock_hashes.py --check` → 所有依赖都带 --hash
  - `check_lock.check_lock(req_text, lock_text, require_hashes=True)` → 0 problems
- 遗留：如要跨平台安装该 lock，需要按平台 marker 重新解析。
- 下一步（未做）：把 `pip install --dry-run --require-hashes -r requirements-lock.txt` 的最终验证放到 CI/网络稳定环境。

## 6. 性能数据带版本留档

- `tools/bench_optimization.py --json` 现在写入：
  `schema=2, version, commit, timestamp, python, platform, factor, results, thresholds`。
- `tools/perf_trend_report.py::record` 会把 `version / commit / ts` 带进 `perf_history.jsonl`（旧记录兼容）。
- 本轮实测归档：[docs/perf/perf_v2.26.50_2026-12-18.json](perf/perf_v2.26.50_2026-12-18.json)，
  并在 `data/perf_history.jsonl` 追加了带 `version: 2.26.50`、`commit: 499c38d…` 的记录。
  - 采样时 `--auto` 负载系数 3.9（阈值容差 3.9×），结果全部通过：
    mainwindow 0.249 s、open_10mb 0.392 s、open_50mb 2.526 s、typing_2000 0.086 s。
  - 原始 JSON 的 `factor=3.9` 与 `thresholds` 一并保留，可解释。
- 新测试：[tests/test_perf_archive_metadata.py](../tests/test_perf_archive_metadata.py)。
- `docs/perf/README.md` 说明命名规则与字段。

## 7. GPLv3 合规分发（方案 B，2026-12-18 晚）

- 负责人选定 **方案 B**：项目自有代码保持 MIT；安装包、便携 ZIP、源码归档作为组合作品按 GPLv3 分发。
- 新增：
  - `COPYING`：GNU GPL v3 全文（来自 https://www.gnu.org/licenses/gpl-3.0.txt，sha256 `3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986`）。
  - `COPYING.LESSER`：LGPL v3 全文（Qt 5 运行库 PyQt5-Qt5 用）。
  - `LICENSE_DISTRIBUTION.txt`：发行版许可说明（UTF-8 BOM，供 Inno Setup 许可页）。
- `README.md` 许可段与徽章更新：自有代码 MIT；发行版整体 GPLv3；指向上述文件与 THIRD_PARTY_NOTICES。
- `THIRD_PARTY_NOTICES.md` 改写为正式清单：27 个锁包（11 直接 + 16 传递）的版本/许可证；
  PyQt5、QScintilla、Qt 的精确上游源码入口；实施清单与发布前检查。
- `build.py`：新增 `LICENSE_BUNDLE_FILES`（LICENSE / COPYING / COPYING.LESSER /
  LICENSE_DISTRIBUTION.txt / THIRD_PARTY_NOTICES.md）与 `_copy_license_bundle()`；
  onefile 复制到 dist 根，onedir 复制到 `dist/QingCaoEditor/`，任一缺失/复制失败 → SystemExit。
  `build_installer.py` 在调用 ISCC 前也检查这 5 个文件。
- `installer.iss`：`LicenseFile=LICENSE_DISTRIBUTION.txt`（原为 LICENSE）。
- 新工具 `tools/check_release_licenses.py`：校验发行目录、Windows ZIP、源码 ZIP 的 5 个许可文件；
  `--dist-only` 用于 Build 后。新工具 `tools/build_source_archive.py`：
  按 `git ls-files --cached --others --exclude-standard` 生成 `dist/QingCaoEditor-v<ver>-source.zip`
  （顶层目录 + `SOURCE_MANIFEST.json` 记录 version/commit/dirty/生成时间）。
- `.github/workflows/release.yml`：Build 后跑 `--dist-only`；Package 后生成源码归档并跑全量许可检查；
  `ci_publish_release.py` 把源码归档列为必需资产（缺失直接中止）并检查 ZIP 内许可文件；
  `release_verify.py` 的 expected 增加 source，下载后检查 Windows ZIP 与源码归档的许可文件。
- 新测试 `tests/test_gpl_release_compliance.py`（6 项）：许可文本存在、README/installer/build 引用、
  check_release_licenses 的目录/ZIP 逻辑、源码归档内容与 manifest、发布期望名包含 source。

实跑验证（2026-12-18 下午）：`python build.py --clean --no-upx --quiet` 退出码 0，
`dist/QingCaoEditor/` 可见 5 个许可文件且 `check_release_licenses.py --dist-only` 通过；
`python build_installer.py` 用 Inno Setup 编译成功（安装器 44.1 MB，LicenseFile 取新的许可页）；
生成 `dist/QingCaoEditor-v2.26.50-source.zip`（1,317 文件 / 4.40 MB）与便携 ZIP 后，
`python tools/check_release_licenses.py` 对目录 + 两个 ZIP 通过；`ci_publish_release.py --dry-run`
的资产列表出现 `source.zip`。

随后已把 v2.26.51 推送到 GitHub 并成功发布：Release 工作流 `50245262590` **success**（5 个资产）；
`python tools/release_verify.py --tag v2.26.51 --download-sha --verify-sig` 实际下载复核
**PASS OK assets=5**（SHA256、Ed25519 与两个 ZIP 的许可文件均通过），详见
[release_verification_v2.26.51.md](release_verification_v2.26.51.md)。完整锁曾因 Security Audit
发现 `certifi 2026.7.22` 有 `PYSEC-2026-4320` 而升级为 2026.11.20，重跑 Security Audit 通过。

---

## 复验命令（本轮最终）

```powershell
python -m ruff check . --no-cache
python -m ruff format --check tools tests
python tools/check_exception_debt.py --check
python tools/i18n_coverage.py --check --min-corpus 100
python tools/i18n_coverage.py --check --min-corpus 100 --lang zh_TW
python tools/i18n_coverage.py --check --min-corpus 100 --lang ja_JP
python tools/i18n_coverage.py --check --min-corpus 100 --lang ko_KR
python tools/check_lock.py --require-hashes
python tools/gen_lock_hashes.py --check
python -m tools.check_version
python -m pytest -q -p no:cacheprovider tests/test_i18n_coverage_ratchet.py tests/test_exception_debt_gate.py tests/test_main_run_split.py tests/test_perf_archive_metadata.py
```

最终全量回归（2026-12-18，全权限模式，含 GPLv3 合规改动后）：**收集 1,634 个用例，pytest 退出码 0（100%）**；
ruff / format / 版本 / 锁 / 异常债务 / 四语言 i18n 门禁均通过（见上各节）。
