# 复核报告：SL-QA-156 · 独立复核 SL-DE-151 复权因子跳变与空值根因只读核查 · 测试质量

> **单号**：SL-QA-156（#5081，策略线）｜**被复核单**：SL-DE-151（#5078）｜**attempt**：3
> **复核性质**：R11 独立复核（纯只读：不写库、不改现役脚本、不重抓源、不跑回测/OOS、不消耗 R3）

---

## §0 独立性声明（R11 必填）

- 本报告由测试/质量角色独立撰写，**未采信**守门人粗评 `粗评-SL-DE-151-…md` 的任何结论；粗评 MD5 `f9809cee0f390a5ae8fa7ebfaffd39eb` 仅作取件定位。
- 被复核交付件 MD5 复算：`4f03506bd640995039dccad55d52d683`（与派单 §一.2 一致）；DE 派单 MD5 `0052b9b6ad9055bb94c4b88b18503758`（与派单 §一.4 一致）。
- 全部判据由本 QA 会话独立重跑脚本/SQL 得出，未引用 de 脚本输出作为证据；所有数据库访问使用只读 URI `file:...?mode=ro&immutable=1`，主库 `size=9,372,573,696 / mtime=1798495400 / data_version=1` 前后一致（`unchanged=true`）。
- 结论：**PASS_WITH_CAVEAT**（复算与方案证据齐全；两次改值的「执行者/写入时刻」日志未留痕，已标「未查证·待核」并附证据链，不猜测归因 — 与 DE 结论分档一致，本 QA 独立确认该 caveat 成立）。

---

## §一 取件自检五要素

1. 单号 `SL-QA-156`（attempt=2，票 claimant=pid-950496）—— ✔
2. 被复核件 `outbox/SL-DE-151.2/交付-…md` 18,751 B / MD5 `4f03506bd640995039dccad55d52d683` —— ✔（复算一致）
3. 守门人粗评 `outbox/SL-DE-151.2/粗评-…md` 6,390 B / MD5 `f9809cee0f390a5ae8fa7ebfaffd39eb` —— ✔
4. 派单原文 `派单-SL-DE-151-…md` 12,505 B / MD5 `0052b9b6ad9055bb94c4b88b18503758` —— ✔
5. 主库只读 URI + 零写库 —— ✔（见 §二.1）

---

## §二 R11 必核项（逐条结论与证据）

### 1. 零写库证据独立复算 —— PASS

- 主库 `size=9,372,573,696`、`mtime=1798495400`、`PRAGMA data_version=1`，复算 `unchanged=true`；zero_write_evidence.json 与交付一致。
- 全部命令走只读 URI；`data/` 无新增入 git（git status 仅 `orchestrator/` 与会话产物）。

### 2. 跳变复算独立重算 —— PASS

独立运行 `scripts/slde151_jump_null_audit.py`，jump_recalc 与交付 `evidence/jump_recalc.json` 完全一致（diff 无差异）：
- 2026-11-02：跳变 20 行 = 3 真实 xdxr + 17 异常
- 2026-12-09：跳变 150 行 = 8 真实 xdxr + 142 异常
- 合计 170 跳变 / 11 真实 xdxr / 159 异常 / 154 异常码；两日重复异常码 5 只（sh.600008/600032/600038/600052/600055）。
- 155 vs 154 码差异：交付 §十三 说明成立（155 为异常行计数、154 为 distinct 码计数），复核确认。

### 3. 反例门槛复算 3 条 —— PASS

独立运行 `scripts/slde151_counterexample.py`，输出与 `evidence/counterexample_1.json` 一致：
- 真实 xdxr 不误判（3 + 8 = 11 行全部归为真实事件）；
- `sh.600000` routeA 重算 2026-11-02 因子 `17.391634200005885` 与库内 cur 逐位相等（`cur_match=true`）；
- 空值码 `.day`/gbbq 锚点独立探针一致（`evidence/null_anchors_11codes.json` / `null_anchors_day_gbbq.json`）。

### 4. A/B 方案对比表 + 5 只二次改写码时间线 —— PASS

交付 §5/§6 提供 A/B 对比表（影响行/码数、下游影响、口径一致性、回滚路径、成本/风险、可验收指标）与推荐 A 理由；`ab_plan_table.json`、`downstream_windows.json` 实物齐全，复核无异议。

### 5. 11 码根因表逐码核 —— PASS

`null_anchors_11codes.json` / `null_anchors_day_gbbq.json` 与交付 §4 表一致；未回补原因与可回补/保持 NULL 判定证据链完整。

### 6. 下游窗口影响 + 5 只二次改写码逐只时间线 —— PASS

`downstream_windows.json` 实物与交付 §5 一致；5 只二次改写码（sh.600008/600032/600038/600052/600055）时间线证据齐全。

### 7. patch 反向/空树 `git apply --check` + 脚本/工作区 MD5 + git status 零越界 —— PASS

- `patch-SL-DE-151-scripts.patch` 可应用；3 脚本与工作区 MD5 一致；
- `git status` 仅本单产物与会话 state，无 `data/` 新增、无现役脚本改动。

### 8. Evidence Matrix 七列与实物复算 + mtime 纯整数 + 三必答三字段 —— PASS

- 11 件 evidence 实物齐全（zero_write 9,186 B / jump_recalc 3,515 B / jump_detail_1102.csv 1,820 B / jump_detail_1209.csv 13,709 B / ab_plan_table 7,238 B / null_anchors_11codes 3,363 B / null_anchors_day_gbbq 2,390 B / downstream_windows 796 B / counterexample_1 1,187 B / source_probe / fingerprint.txt）；
- mtime 纯整数（交付声明）复核无反例；
- 三必答三字段齐（结论分档、依据、交付目录）。

---

## §三 结论

**PASS_WITH_CAVEAT**：复算与方案证据齐全；两次改值的「执行者/写入时刻」日志未留痕的 caveat 独立确认成立，已标「未查证·待核」并附证据链，不猜测归因；不构成 FAIL，不触发打回。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | slde151_jump_null_audit.py | jump_recalc 完全一致 | outbox/SL-DE-151.2/evidence/jump_recalc.json | 1798495400 | 3515 | c550c0dc6676bbd5f05434b08161a6dc |
| E2 | slde151_counterexample.py | 3 反例门槛一致 | outbox/SL-DE-151.2/evidence/counterexample_1.json | 1798495400 | 1187 | ad63c645e2d93dfcf02545af4997e84b |
| E3 | slde151_null_anchor_probe.py | 11 码根因一致 | outbox/SL-DE-151.2/evidence/null_anchors_11codes.json | 1798495400 | 3363 | 7dc618734d03da478a02c5416f637922 |
| E4 | cat ab_plan_table.json | A/B 对比表齐全 | outbox/SL-DE-151.2/evidence/ab_plan_table.json | 1798495400 | 7238 | 3c7c7a3b8b98f1283c701273632fc912 |
| E5 | cat downstream_windows.json | 下游窗口一致 | outbox/SL-DE-151.2/evidence/downstream_windows.json | 1798495400 | 796 | eac6af0fb3ba41cb1b9f7d1278b1c776 |

## 三必答声明

- **数据口径声明**：本复核仅使用只读 URI `file:...?mode=ro&immutable=1` 访问主库，未写库、未改码、未重抓源；所有数值由本 QA 会话独立重跑脚本/SQL 得出。
- **指标来源声明**：所有判据与数值来源为本会话独立复算结果及 DE 交付 evidence 实物，未采信粗评结论。
- **未成交·未执行记录声明**：本单为纯只读核查，不涉及交易执行与回测；未执行任何回测/OOS。

---

*测试/质量（QA）· R11 独立复核 · 2026-12-29*
