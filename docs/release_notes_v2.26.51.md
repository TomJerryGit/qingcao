# QingCao Editor v2.26.51 发布说明

> 2026-12-18 · 上一发布：v2.26.50

本版为**质量门禁与许可合规**版本，无新增编辑器功能。

## 许可合规：GPLv3（方案 B）

- 自有代码继续以 MIT License 提供；因发行版包含 PyQt5、QScintilla（GPLv3 / Riverbank 商业双许可），
  安装包、便携 ZIP 与源码归档作为组合作品按 **GNU GPL v3** 分发。
- 新增 `COPYING`（GPLv3 全文）、`COPYING.LESSER`（Qt 5 运行库的 LGPLv3 全文）与
  `LICENSE_DISTRIBUTION.txt`（发行版许可说明，同时作为安装器许可页）。
- 安装目录、便携 ZIP 与源码归档均携带 `LICENSE`、`COPYING`、`COPYING.LESSER`、
  `LICENSE_DISTRIBUTION.txt`、`THIRD_PARTY_NOTICES.md`；`build.py` 缺任一文件会失败。
- **每个 Release 新增对应源码归档** `QingCaoEditor-v2.26.51-source.zip`：含该版本源码、
  构建脚本、`requirements-lock.txt`、许可文件与 `SOURCE_MANIFEST.json`。
- 发布门禁：构建后校验发行目录；打包后生成源码归档并校验三类输入；发布上传前后都要求
  源码归档存在，且 Windows ZIP / 源码 ZIP 含全部许可文件。
- `THIRD_PARTY_NOTICES.md` 更新为 27 个锁定包的正式清单（并给出 PyQt5、QScintilla、Qt 的
  上游源码入口）。**正式对外分发前仍建议法务复核。**

## 质量门禁

- i18n 真实覆盖率：`i18n_coverage.py --check` 增加「整库模板 / 重点 UI 覆盖率只升不降」门禁
  （en 14.0 / 41.3、zh_TW 100 / 95.0、ja/ko 12.3 / 34.9）；CI 的 PR 通道也运行该门禁。
- 异常债务基线：新增 `check_exception_debt.py`，逐文件/总量只降不升；按完整 AST 统计
  2,457 / 982 起算，本轮改 logging 后收紧到 2,456 / 976。保存、会话、密钥存储、
  插件可信表等关键路径的静默 `print` 已迁移到 logging。
- 覆盖率：5 个写仓库 `data/` 的测试改为 `tmp_path` 隔离；CI 加 `pytest-cov`，
  `--cov-fail-under=45`（Windows 全量实测 48.5%）。
- 依赖：`requirements-lock.txt` 扩为完整传递依赖锁（27 包、全部带 sha256、保留环境 marker）；
  完整锁进入 pip-audit 后把 `certifi` 升至 2026.11.20（修复 PYSEC-2026-4320）。
- 性能：benchmark JSON 增加 `version / commit / timestamp / platform / factor`；
  归档 `docs/perf/perf_v2.26.50_2026-12-18.json`；性能历史记录带 version 字段。

## 可维护性

- `app/main_run.py` 的 `main()` 从 752 行拆成 26 行、15 个阶段 helper（文件 790 行，保持 <800）。
- 新增 4 组回归测试：i18n 覆盖率底线、异常债务基线、main 拆分顺序、性能元数据；
  另有 GPL 合规测试与发布门禁测试。完整套件 1,634 个用例通过。

## 安装

- Windows 安装器：`QingCaoEditor_Setup_v2.26.51.exe`
- 便携版：`QingCaoEditor-v2.26.51-windows.zip`
- 对应源码：`QingCaoEditor-v2.26.51-source.zip`

许可证与第三方声明见安装包内 `LICENSE`、`COPYING`、`COPYING.LESSER`、
`LICENSE_DISTRIBUTION.txt` 与 `THIRD_PARTY_NOTICES.md`。
