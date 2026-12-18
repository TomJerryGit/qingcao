# i18n 覆盖率报告（en_US）

> 数据由 `python tools/i18n_coverage.py --out <文件>` 于 2026-12-18 重新生成；
> 此前的 100% / 95.4% 数字已过时且有误（见评估报告 §6-A1）。最后的「其他语言」与备注为评估补充。

| 指标 | 数值 |
|---|---:|
| 模板条目（zh_CN） | 5218 |
| 词典条目（en_US） | 979 |
| 模板覆盖率 | 14.1% |
| 重点 UI 覆盖率 | 41.3% |
| **可翻译语料覆盖率** | **100.0%**（剩余 0 条） |
| 菜单动作覆盖率（运行时） | 151/158（95.6%） |

## 重点文件

| 文件 | 中文串 | 已翻译 | 覆盖率 |
|---|---|---:|---:|
| `ui/preferences_panel.py` | 102 | 78 | 76.5% |
| `ui/welcome_widget.py` | 38 | 5 | 13.2% |
| `ui/mixins/menu_builder_mixin.py` | 193 | 52 | 26.9% |
| `ui/mixins/capability_wiring_mixin.py` | 13 | 8 | 61.5% |

## 说明

- 模板来自 `tools/extract_i18n_strings.py`（全仓 5218 条）；
- 「模板覆盖率」= 模板词条被当前语言 `strings.json` 命中的比例，才反映整体词典完整度；
- 「重点 UI 覆盖率」只抽查 preferences / welcome / menu_builder / capability_wiring 4 个文件，不是全部界面；
- `--min-corpus` 只检查 `locale/zh_CN/translatable.json` 里的预选语料（当前 597 条），不是整库覆盖率；
- `--check` 还读取 `tools/i18n_baseline.json`，要求「整库模板覆盖率」「重点 UI 覆盖率」**只升不降**（2026-12-18 基线：en 14.0 / 41.3，zh_TW 100 / 95.0，ja/ko 12.3 / 34.9）；
- 未翻译项安全回退中文；长尾继续分批补充。

## 其他语言（2026-12-18 实测）

| 语言 | 词典条目 | 整库模板覆盖率 | 重点 UI 覆盖率 |
|---|---:|---:|---:|
| zh_TW | 5227 | 100% | 95.1% |
| ja_JP | 653 | 12.3% | 35.0% |
| ko_KR | 653 | 12.3% | 35.0% |

> 复现：`python tools/i18n_coverage.py --out <临时文件> --lang ja_JP` 等。
> README 与历史审计文档中的「官方支持」「100%」等口径以本报告为准。
