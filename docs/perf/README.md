# 性能数据留档

这里按「版本 + 提交 + 时间」保存 `tools/bench_optimization.py --json` 的原始结果。

- 文件名：`perf_v<version>_<YYYY-MM-DD>.json`
- 数据字段：`schema`、`version`、`commit`、`timestamp`、`python`、`platform`、`factor`、
  `results`、`thresholds`（2026-12-18 起）
- 生成：`python tools/bench_optimization.py --json docs/perf/perf_v2.26.50_2026-12-18.json`
- 之后由 `tools/perf_trend_report.py --record` 写入历史时，会带上 `version` / `commit` / `ts`
  （旧记录没有 `version` 字段，可读但不可回溯）。

> 性能数据受机器与负载影响；`factor` 记录生成时的阈值容差系数。跨机器只比较「是否在阈值内」，
> 不比较绝对值。2026-12-18 的数据采于本次评估修复后的工作树（v2.26.50 + 未提交整改改动）。
