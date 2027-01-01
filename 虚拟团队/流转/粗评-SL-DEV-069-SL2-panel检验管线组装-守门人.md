# 粗评：SL-DEV-069 · SL-2 panel 检验管线组装 · 返工 `.4`（守门人 · SL-494）

> **单号**：SL-DEV-069（#5099，策略线）｜**承接**：开发（dev，票 `SL-DEV-069.4`，attempt=4）｜**粗评回合**：SL-494（2027-01-01）
> **交付**：`虚拟团队/流转/交付-SL-DEV-069-SL2-panel检验管线组装-开发.md`（18,079 B / MD5 `420a319cc426fea15af58e4682afc381`，流转根与 outbox `SL-DEV-069.4` 同 MD5）
> **patch**：`虚拟团队/流转/patch-SL-DEV-069-SL2-panel检验管线组装.patch`（105,439 B / MD5 `728ba03e7407e0945380eeba24636433`，12 文件，流转根与 outbox 同 MD5）
> **返工依据**：R11 `SL-QA-167`（#5101）FAIL（B1–B3 阻塞，SL-493 打回），派单 §十六 必改清单
> **结论**：**PASS**（B1/B2/B3 三项阻塞均已闭合，N2/N3 已清理；转 R11 复测，另取 `SL-QA-168`）

## 一、取件与封章指纹（机出）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| 派单-SL-DEV-069（含 §十六 返工指令） | 30501 | 1798721928 | `83e2b2eba26497efef58c06cd2c11da9` |
| 交付-SL-DEV-069（流转根） | 18079 | 1798726526 | `420a319cc426fea15af58e4682afc381` |
| outbox/SL-DEV-069.4/交付（封章件） | 18079 | 1798726526 | `420a319cc426fea15af58e4682afc381` |
| patch-SL-DEV-069（流转根 = outbox） | 105439 | 1798726259 | `728ba03e7407e0945380eeba24636433` |
| outbox/SL-DEV-069.4/DONE_SL-DEV-069.md | 511 | 1798726495 | `ec84fa1cdb029a5d573bda83d2e42c69` |
| `_evidence/SL-DEV-069/`（流转根 10 件 = outbox 10 件，逐字节） | — | — | E1 `78a41cc5…` 等见交付 Matrix |

- `queue_ticket` seal 22:14:58 首次 `seal_fail`（证据机检 E1 产物路径），22:15:05 `accepted`（`form_failed=[]`），22:15:06 `route_archive`。
- **封章时序差异（登记，不阻断）**：`.accepted_manifest.json`（22:15:05）记交付 18,203 B / `47d009cf6b669858953a133abd1692fc` / mtime 1798726487；实际 outbox 与流转根交付件均为 18,079 B / `420a319c…` / mtime 1798726526（22:15:26）。原因：并行会话 22:15:05 先 seal 写入其稿，开发会话随后写入本稿覆盖同目录（patch 两边一致 `728ba03e…`）。处置：**以现物为准**（outbox 与流转根同一 MD5，证据 10 件逐字节一致），不手改机器 manifest；已在本件与台账 SL-494 登记。开发会话所报 `evidence_precheck` 0 hard 经守门人复跑确认。
- 证据导出：`_evidence/SL-DEV-069/` 已由受理人就地更新为 `.4` 的 10 件（旧 `.3` 证据移出目录，历史见 git `cfe709de` 及 `SL-490` 提交）。

## 二、受理检查（sign accept，SL-494）

- 首行 `# 交付：SL-DEV-069 · …` 在位；三必答（数据口径 / 指标来源 / 未成交·未执行）齐；`## Evidence Matrix` 七列含 `解释器` 行（`3.14.10`，`interpreter_version_check.py` PASS rc=0）；
- `evidence_precheck.py --outbox-dir outbox/SL-DEV-069.4 --tid SL-DEV-069 --role dev` → 放行（仅 E9 rc=2 提示，属 `screen` fail-closed 预期口径）；
- 守门人独立逐行复算 Matrix 12 行（含解释器）：size / mtime / MD5 全一致（bad=0）；
- patch 对 clean HEAD `2513f8b1` 临时归档 `git apply --check` rc=0（12 文件）。

## 三、亲跑复核（守门人本会话实跑，.venv/bin/python 3.14.10）

- `pytest tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py -q` → **29 passed** rc=0（较 `.3` 的 23 项新增 6 项 B1/B2/B3 覆盖）
- `sldev069_panel_screen.py pit-probe` rc=0，`pass=true`：`snapshot_pit_included=2731`、`tradable_pit_tradable=5572`、`dual_table_intersection=2728`、`kept=2671`（`not_tradable_at_t=3 / limit_buy=18 / limit_sell=39`）
- `adj-probe` rc=0，`pass=true`：`sh.600000` 22 日，首日 10.06 vs 旧 cumprod `9.025e-26`，`max_rel_diff_new_vs_apply_hfq=0.0`
- `align-a4` rc=0，`pass=true`：`stat=open(t+1)→open(t+1+H)`（`sh.600363` 两信号日复算一致，顺延/弃单留痕）
- `counter` rc=0：R1 `load_universe_eq_pit_universe=true`、`nonpit_differs_from_pit=true`、`pipeline_future_rows=[]`；R2 `flip_allowed=false`；R3 三分支 raise + `m_cum=170/m_batch=6/m=176/α=0.05÷176`；R4 扫 10 个改动文件写语句 0、只读连接 3 处全 `mode=ro`；R5 真实停牌样本 + 合成弃单 + adj 对拍 `max_rel_diff=0.0`
- `sl1-regression` rc=0，`all_match=true`（F-1 / F-6 463 期；`limit_streak` 匹配；未改预期/门槛）
- `repro` rc=0，`identical=true`，`all_match=true`（`b28f7bd44ac2c65f65eca65870951783`）
- `m-correction` rc=0，`pass=true`（未预注册/缺台账/超冻结三例 raise；正常例 `m=176`）
- `screen` rc=2（预期 fail-closed：预注册未冻结 `m_batch`；段 3 A2 维持另开不放行）

## 四、SL-QA-167 B1–B3 逐条闭合核验

| 项 | 核验（代码 + 亲跑） | 判定 |
|---|---|---|
| **B1** PIT 候选池双表取交 | `src/factors/pit_filters.py`：`snapshot_included`（`universe_snapshot_pit(included=1)`）∩ `tradable_pit`（`universe_tradable_pit(tradable=1)`）；`pit_universe(reb, db_path, conn=)` 主入口含北交所/ST 兜底/日频可交易性（`zero_volume→suspended→limit_buy→limit_sell→no_tradability` 计数）、`CAVEAT_CODES` 代码常量（`sz.000078`）、`industry_asof` 走 `pit_snapshot.select_stock_industry`；`panel_engine.load_universe` 唯一调用 `pit_filters.pit_universe`、`load_rebalance_dates` 走 `universe_snapshot_pit`、`_load_mv_industry` 走 PIT 表 + `industry_asof`；`universe_snapshot` 仅存于 docstring 注释（代码 0 引用）。pit-probe 实测双表取交 2728、kept 2671、旧口径 2731≠2671 | 闭合 |
| **B2** 复权比值口径唯一化 | `panel_engine._apply_adj(df, base_factor)` 改为 `close * adj_factor / base_factor`（与 `src/data/adjust.py::apply_hfq` 一致）；`base_factor` 由 `_latest_adj_map` 全库最新取值；缺基准回退原价并 `adj_ratio_applied` 留痕；单测断言与 `apply_hfq` 逐点相等且与 cumprod 不同；adj-probe/R5 实测 `max_rel_diff=0.0`，旧口径首日 9.03e-26 已消除 | 闭合 |
| **B3** 统计标签锚点 t+1 开盘 | `validation.compute_exec_returns` 改为 `open(stat.entry=t+1) → open(stat.exit=t+1+H)`，`stat_anchor="open(t+1)→open(t+1+H)"`，`close_price` 仅兼容保留不参与计算；单测修正旧预期并新增 `test_a4_stat_label_is_t_plus_1_anchor_not_close_of_signal_day`（信号日收盘改 100.0 结果不变）；align-a4 实测两信号日锚点 `12-11→12-18`、`12-16→12-23` 与 SL-1 §5.1 一致 | 闭合 |

## 五、N2 / N3 清理

- N2：新增 `pit-probe / adj-probe / m-correction` 子命令（命令完整无省略）；R1 扩为选择器 reject 未来 + `industry_asof` 无未来行 + `load_universe≡pit_universe` 且 ≠ 非 PIT；R4 扫 10 个改动文件；R5 改真实样本驱动；E9 改 `m-correction` 四分支输出。
- N3：SL-2 相关单测 23 → 29（双表取交、零成交剔除、caveat 常量、load_universe 接线、行业 as-of、_apply_adj 比值、A4 t+1 锚点）。
- 范围外观察（不属本单、登记知悉）：`tests/test_ds_dev008_l2.py`、`tests/test_ds_dev012_l2_mainboard.py`、`tests/test_sl_dev027_alpha101_academic.py` 收集期 `NameError: Path`（缺 import），留待各自线。

## 六、结论与下一步

- **粗评结论：PASS**——B1/B2/B3 三项阻塞闭合，段 1+2+4 返工达到派单 §十六 必改清单；段 3 A2 全量过筛维持另开（`m_batch` 未冻结，`screen` fail-closed rc=2 属预期）。
- 下一步：`sign review --verdict pass` → 另取 **SL-QA-168（#5102）** 派 R11 复测（重点 C1–C12，含 B1/B2/B3 闭合独立复跑）；R11 PASS 后结案评审；结案后由守门人出段 3 预注册冻结 `m_batch`。

*策略线守门人 · 2027-01-01 · SL-494 粗评 · SL-DEV-069 .4 PASS*
