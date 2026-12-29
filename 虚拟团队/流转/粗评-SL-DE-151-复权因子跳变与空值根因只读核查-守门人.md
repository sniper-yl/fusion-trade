# 粗评：SL-DE-151 · 复权因子异常跳变与沪深空值根因只读核查 · 数据工程

- 单号：SL-DE-151（#5078，策略线）｜**性质**：只读核查（零写库、零改码、零回测）｜**粗评方**：守门人｜**日期**：2026-12-29（回合 SL-417）
- 承接交付件：`outbox/SL-DE-151.2/交付-SL-DE-151-复权因子跳变与空值根因只读核查-数据工程.md`（18,751 B / `4f03506bd640995039dccad55d52d683`，与 accepted_manifest 一致；attempt-2 票落 `.2` 目录，合票面约定）
- 配套 patch：`patch-SL-DE-151-scripts.patch`（21,362 B / `20394379dbd7fc9b865f7f05a50a7d37`）→ 3 新脚本：`scripts/slde151_jump_null_audit.py`（14,417 B / `9c9b4b6c…`）、`scripts/slde151_counterexample.py`（3,778 B / `468e7b96…`）、`scripts/slde151_null_anchor_probe.py`（2,104 B / `ce27166e…`）
- 派单件：`派单-SL-DE-151-复权因子跳变与空值根因只读核查-数据工程.md`（12,505 B / `0052b9b6ad9055bb94c4b88b18503758`）
- **标注：本粗评为「自查，非独立复核」。R11 独立复核派 `SL-QA-156`（#5081），本粗评结论不替代 R11。**
- **结论：PASS_WITH_CAVEAT（放行 R11）。** 判据 8/8、反例 3/3；守门人独立复算 170/11/159/154/5 与派单一致；零写 unchanged=true；11 码空值窗 51 行 / 全时 62 行（差异有据）；patch 反向 check rc=0。CAVEAT 见 §四（不阻断）。

## 一、受理检查（流程合规）

| 项 | 结果 | 证据 |
|---|---|---|
| 件名 / 首行 / 三必答 | ✅ | `交付-SL-DE-151-…md` 首行 `# 交付：SL-DE-151 · …`；产出会话声明 + 三必答（数据口径 / 指标来源 / 未成交·未执行）齐 |
| 封票回执 | ✅ | `DONE_SL-DE-151.md` 251 B：task_id=SL-DE-151、stage=check、role=de、attempt=2、status=done，done_at 2026-12-29T08:40:51+08:00；accepted 08:41 |
| 指纹 / MD5 | ✅ | 交付 18,751 B `4f03506b…` 与 `.accepted_manifest.json` 一致；patch 21,362 B `20394379…`；3 脚本 MD5 与交付逐字节一致 |
| Evidence | ✅ | `evidence/` 11 件：`zero_write_evidence.json` 9,186 B `7002192b…`、`jump_recalc.json` 3,515 B `c550c0dc…`、`jump_detail_1102.csv` 1,820 B `db5d99d8…`、`jump_detail_1209.csv` 13,709 B `fc375d44…`、`ab_plan_table.json` 7,238 B `3c7c7a3b…`、`null_anchors_11codes.json` 3,363 B、`null_anchors_day_gbbq.json` 2,390 B、`downstream_windows.json` 796 B、`counterexample_1.json` 1,187 B、`source_probe.json`、`fingerprint.txt` 459 B |
| 零越界 | ✅ | patch 仅 3 新脚本（`scripts/slde151_*.py`）；只读 URI `mode=ro&immutable=1` + `PRAGMA query_only=ON`；零写证据；de 未执行 git add（R7） |
| 目录落点 | ✅（注） | 派单 §五示例 `outbox/SL-DE-151.1/`；实际落 `outbox/SL-DE-151.2/`（票 attempt=2，按票 attempt 约定落盘，非越界） |

## 二、判据对照（8/8 + 反例 3/3）

| # | 判据 | 结果 | 守门人自查证据 |
|---|---|---|---|
| 1 | 只读零写证据 | ✅ | `zero_write_evidence.json`：size=9,372,573,696、mtime=1798495400、dv_before=dv_after=1、`unchanged=true`（08:30:15 → 08:30:55）；全部只读 URI + query_only；`data/` 无新增入 git |
| 2 | 跳变复算与清单一致 | ✅ | 守门人读 `jump_recalc.json` 复算：11-02 = 20 跳变 / 3 真实 xdxr / 17 异常；12-09 = 150 / 8 / 142；合计 170 / 11 / 159 异常 / 154 异常码；两日重复异常码 5 只（sh.600008/600032/600038/600052/600055）；与派单（155 码口径差异见 §十三）逐项对上 |
| 3 | A/B 对比表 + 5 码时间线 + 推荐理由 | ✅ | `ab_plan_table.json` 7,238 B（含影响行/码数、下游影响、口径一致性、回滚、成本风险、验收指标）+ 5 码时间线；推荐 A（routeA 对 154 码全历史重算整段，统一 AD-012 口径） |
| 4 | 11 码根因表 + 可回补 vs 保持 NULL | ✅ | `null_anchors_11codes.json`/`null_anchors_day_gbbq.json`：11 码逐码 `.day` 全存在、gbbq 末事件日均早于 NULL 段；守门人合计窗口（2026-12-10~12-25）=51 行、全时=62 行（含 12-26/12-28 新增，属正常中间态）；建议可回补、不造数 |
| 5 | 6.4 观察项与空值口径说明 | ✅ | 交付 §六/§七（全表 vs `stock_meta`、时点标注）与 §十三差异表 |
| 6 | 下游冻结/剔除窗口清单 | ✅ | `downstream_windows.json`：跨 2026-11-02、2026-12-09 及 11 码空值期（12-10~12-28），具体到日期与环节 |
| 7 | patch 空树 apply 通过、现役文件零改动 | ✅ | `git apply --reverse --check` rc=0（工作区=已应用态）；patch `diff --git` 仅 3 文件；`git status` 仅本单产物 |
| 8 | Evidence Matrix 七列、mtime 整数、三必答、dump 指纹、DONE | ✅ | 交付 §Evidence Matrix（E1–E5+），mtime 整数；`fingerprint_check.py dump --tid SL-DE-151` 机出；DONE stage=check status=done |

反例 3/3：交付 §四反例（xdxr 真实事件码不被误判 / `sh.600000` 异常码 routeA 重算逐位相等 17.391634200005885 / 空值码锚点独立探针）；守门人核 `counterexample_1.json` 存在且 `cur_match=true`。

## 三、守门人自查记录（非独立复核）

- 证据复算：`jump_recalc.json` 两日合计与上面 §二 #2 逐项一致；`null_anchors_11codes.json` 逐码窗口行数合计 51、all_time 合计 62。
- `zero_write_evidence.json`：`unchanged=true`，指纹一致。
- patch：`git apply --reverse --check patch-SL-DE-151-scripts.patch` rc=0；3 脚本 MD5 与交付一致（`9c9b4b6c…` / `468e7b96…` / `ce27166e…`）。
- 口径差异（交付 §十三）：派单 §零-A 引用 SL-DE-146「155 码」为旧口径；本单 11-02/12-09 合计 154 异常码（多 1 码市种差异已列明），交付已逐条列出，不作为阻断。

## 四、CAVEAT 与转 R11 必核点

- **CAVEAT-1（不阻断）**：两次改值（11-02、12-09）的「执行者/写入时刻」无日志留痕（`etl_run_log` adj/gbbq 相关仅 1 条 2026-11-29 续算；`data/dsde200/logs/` 最早 11-28）；交付标「未查证·待核」并附证据链，不猜测归因——符合只读核查单要求。
- **提醒 R11（SL-QA-156）** 须独立重跑：零写证据（独立读 size/mtime/data_version）、跳变复算（独立编写判定口径，不引用 de 脚本输出）、xdxr 事件判定、A/B 表与 5 码时间线、11 码锚点证据、patch 重建与脚本一致性。
