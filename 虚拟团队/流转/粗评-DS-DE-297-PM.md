# 粗评｜DS-DE-297 · TDX 2026-12-18 数据链补齐（dsde155 入库 → adj_factor 回补 → h20 P3 mature）· PM

> **单号**：DS-DE-297 · **索引**：#670 · **粗评回合**：PM-1464 · **承接角色**：数据工程 · **R11 适用**：是（写库红线，必派）
> **粗评时间**：2026-12-18 · **交付件**：`虚拟团队/流转/交付-DS-DE-297-TDX-20261218数据链补齐-数据工程.md`
> **三读一核**：索引 #670（本回合落）✅ / 台账 PM-1464 ✅ / 交付件落盘 ✅
> **执行说明**：用户 2026-12-18 当场指令（冲突优先级第 1 条）由本会话（PM）直接执行；守门人 SL-330 已撤回越权 DS 派单并转 PM。粗评为派单方自验（非独立复核），R11 由 QA 独立复核。

## 一、验收判据逐项核验（PM 独立实测，不采信自述）

| 判据 | PM 核验（实测） | 结论 |
|---|---|---|
| 写库前快照 | `data/dsde155/backup_20261218_180526.db`（4,608,286,720 B，quick_check=ok，md5 `28dae624…`）；实时库 `backup_rt_20261218_180750.db`（19,002 MB，18:12:19 完成） | ✅ |
| A1 stock_daily 12-18 行>0 | 只读查询：12-18 rows=**5216**（12-17 rows=5216）；`daily_result_20261218_181823.json`：rows_inserted=5216 / no_data=362 / db_latest_before=2026-12-17 → max_after=2026-12-18 / fp_diff pass=true | ✅ |
| A2 12-18 adj 非 NULL ≥5000 | 只读查询：12-18 adj_nonnull=**5212**、adj_null=4；`dsde242` 日志：写 5212 行、留 NULL 4（连续性闸门：锚点日 12-17 库内无因子——sh.601399/sh.603183/sh.688130/sz.002305）、fp pass=true、幂等同值跳过 0 | ✅ |
| A3 `--check-maturity` h20 P3 mature | h20 reb=2026-11-20 target=2026-12-18 → `status=mature`、`reason=null`、`target_adj_non_null=5212`；data_frontier max/adj=2026-12-18 | ✅ |
| A4 config-sha 未变 + verify-manifest rc=0 | `--print-config-sha` = `4e6e6c936e210795d716bf704b33fb0efdd56fee593f3e5c3d3e603a831095a7`（与基线一致）；`--verify-manifest` rc=0（R4-GUARD 清单校验通过） | ✅ |
| 反例 B1 本地未领先 → skipped | `dsde155_main.py --daily`：status=skipped / reason=no_new_data「无需更新（本地未领先库内），跳过」 | ✅ |
| 反例 B2 异常期 adj_factor 拒写 | 探针 1：`compute_factor_series` 分红>前收盘 → ref<=0 → WARNING 跳过（因子序列不进异常值）；探针 2：`assert_gbbq_covers` 窗口末 20261229>max_ev 20261228 → SystemExit「[R2 拒绝执行]…禁止回补（不得填 1.0）」；实跑 4 行锚点缺失留 NULL 登记 | ✅ |
| 反例 B3 target 超前沿 → skipped·fwd_not_mature | `resolve_targets`/`apply_maturity` 探针（日历截到 2026-12-17）→ h20 reb=2026-11-20 → status=skipped reason=`fwd_not_mature:target_beyond_data_frontier` | ✅ |
| 口径红线 | 路线 A gbbq 唯一口径（AD-012），未引入第三套复权口径；零脚本改动（交付件声明「零脚本改动」，仅写库 + 只读取证）；未执行 #409 行使、未消耗 R3；样本外计数仍 0 | ✅ |
| 证据矩阵 | 交付件 7 列 Evidence Matrix E1–E14 在位（产物路径/mtime/size/MD5） | ✅ |

## 二、边界与观察（供 R11 参考）

- `--once` 的 R-2 分钟线增量导入（`policy=incremental_import`，sample_files=200/组）单轮耗时长（约 1.5h）；不影响 A1–A4，但需 QA 知悉 R-2 属既有 config 行为，非本单改动。
- 4 行 adj_factor 留 NULL 属连续性闸门设计（锚点缺失不硬凑），不阻断 h20 P3（target_adj_non_null=5212）。
- 实时库写前快照（19GB）的 verify quick_check 为后台执行；主库快照 quick_check=ok 已在 cli 输出中确认。

## 三、粗评结论

**PASS → 转待复核（R11 DS-QA-321）**。A1–A4 全过、B1–B3 反例守得住、口径红线零违反、证据矩阵齐全。

**留给 R11 的核验点**：见 `虚拟团队/流转/派单-DS-DE-297-R11-独立复核-测试质量.md` §二。

*PM（本会话） · 2026-12-18 · PM-1464 · DS-DE-297 粗评 PASS 转待复核，派 R11 DS-QA-321。*
