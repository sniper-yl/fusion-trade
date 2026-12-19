# 派单：SL-QA-127 · SL-DEV-036 ④ 升格登记独立复核（R11）· 测试/质量

> **单号**：SL-QA-127　**索引**：#5027　**台账回合**：AR-095（本回合新立）
> **派发角色**：守门人（策略线）　**承接角色**：测试/质量（QA 真独立会话）
> **任务性质**：R11 独立复核——对 SL-DEV-036 ④ 升格登记（registry 写 171 active + holding_period=h5）做独立取证，**不采信开发自述与守门人亲核结论**
> **立单时间**：2026-12-19　**优先级**：P0（有效因子 1→2 放行硬闸）
> **提示词**：见会话正文（场景 B · 派单已落盘）

---

## §零 前置状态核实确认

- [x] 白名单检查：SL-QA-127 不在白名单，无需三读一核
- [x] 索引已读：#5026 SL-DEV-036 执行中；交付件 `交付-SL-DEV-036-通道A171h5转正执行-开发.md` 6772B / 02:42 已落
- [x] 台账最新回合已读：AR-094（开发 ④ 交付）、AR-093（③ 配额核对 PASS）、AR-092（SL-AR-034 结案）
- [x] 交付件/证据 mtime：交付 02:42；`fp_before.json` 02:32、`fp_after.json` 02:39、`fp_diff.json` 02:39；写前快照 02:35
- [x] 三源一致性确认：☑ 一致（交付件/台账 AR-094/索引 #5026 执行中）
- [x] pre_dispatch_check.sh SL-QA-127 已过闸（新单三源为空，人工确认一致）
- [x] **派单人确认**：守门人对 ④ 亲核 PASS 后派 R11，不代复核结论；执行人按 SL-AR-034 D-6 更正 = 测试/质量真独立会话（**非 PM**）

## §一 复核对象

SL-DEV-036 ④ 升格登记全链（开发会话 2026-12-19 02:3x 执行）：

| 项 | 值 |
|---|---|
| 写库表/行 | `custom_factor_registry` 写 1 行 `name=gtja191_171` / `holding_period=h5` / `ts=2026-12-19T02:35:36`；行数 0→1 |
| 写库脚本 | `scripts/sldev036_registry_promote.py`（157 行，MD5 `d974ca578dd94672a752da7963358878`） |
| 写前快照 | `data/sldev036/backup_sldev036_20261219_023435.db`（4,612,161,536 B，走 `scripts/db_snapshot.py` keep=2） |
| 指纹证据 | `data/sldev036/fp_before.json`(MD5 `b19e947c…`)/`fp_after.json`(`74ad2c0b…`)/`fp_diff.json`(`3e6fa700…`) |
| 交付件 | `虚拟团队/流转/交付-SL-DEV-036-通道A171h5转正执行-开发.md`（6772B / 02:42） |

核心主张待独立复核：**只改目标表 1 行、其余 66 表逐表 md5 不变、expr 与 `src/factors/gtja191_source_map.json` formula 同源、快照 quick_check=ok、复权口径无第三套、R3 未消耗**。

## §二 独立复核要点（A1–A8 逐项 PASS/FAIL + 证据）

| # | 要点 | 独立取证方法（不采信自述） |
|---|---|---|
| A1 | registry 目标行实写 | 只读 URI 直查 `custom_factor_registry`（`file:...?mode=ro`），核 `name=gtja191_171`/`holding_period=h5`/`ts`；行数=1 |
| A2 | expr 同源 | 比对 `src/factors/gtja191_source_map.json` 的 `formula`（应 `((-1 * ((LOW - CLOSE) * (OPEN^5))) / ((CLOSE - HIGH) * (CLOSE^5)))`，sha12 `d05a3a458eb4`）与 registry expr 逐字一致；禁第三套复权口径（核 `level_tag`/`adj_factor` 无污染） |
| A3 | 指纹 diff 零越界 | 独立复跑 `scripts/sldev036_registry_promote.py --fp-after`/`--diff`（只读），核 `changed_tables=['custom_factor_registry']`、`unexpected=[]`、`target_changed=[...]`；核 `factor_validation_results` 1941 行 md5 `9a0eff17…` 前后不变 |
| A4 | 写前快照一致 | 对 `backup_sldev036_20261219_023435.db` 用只读 URI + `mode=ro&immutable=1` 跑 `PRAGMA quick_check`（应 ok）；核快照行数/内容含写库前态（registry 0 行） |
| A5 | fv 基线吻合 | 只读查 `factor_validation_results` id=1335（`gtja191_171` @h5）`passed=1`、ic=0.030660275925312463、icir=0.6462949、t=9.1399904、`level_tag=advice`；与 `data/sl-dev029/gate1_results_v2.json` 的 171 IS 数字一致 |
| A6 | 脚本零越权 | 通读 `scripts/sldev036_registry_promote.py` 157 行：仅目标表单行 INSERT + 幂等，无改 LOCKED_CONFIG/期集/门槛/口径、无 `--official`/R3 消耗路径；MD5 与交付一致 |
| A7 | ③ 配额前提仍成立 | gated 条件：升格后 active=2 < N=30，不触发退役/暂停；040/144 仍 B 类 advisory 未误计入 |
| A8 | 时序/独立性 | 报告 mtime 晚于本派单；复核全程不改码不改库（临时取证只放 `/tmp` 或 `data/sl-dev036/_*`）；真独立会话出具，非 PM 代笔 |

## §三 R11 三问（逐问作答）

1. 独立重跑证据在哪？（A1/A4/A5 只读直查 + 快照 quick_check 实测，附命令与输出摘要）
2. 是否未改码未改库？（交付物/脚本 MD5 前后一致、生产库仅目标行由开发写入、QA 侧零写）
3. 结论是否由 QA 独立作出？（不是复述开发/守门人结论，报告 mtime 晚于派单）

## §四 红线逐条裁定（R1–R12 + R11.1，逐条 PASS/FAIL + 证据）

重点：R1 判据口径锁死（171 IS gate1 六门为准，非 OOS 六门）、R3 一次性判定权未消耗（QA 侧禁跑 `--official --confirm-execute`）、R7 复权口径无第三套、R11 独立复核本身成立、R11.1 时序（报告 mtime > 派单）。

## §五 边界（零越权）

- 全程 `mode=ro` 只读库；**禁止跑 `--official --confirm-execute`**（R3 已由 #409 消耗，不复跑不重试）
- 不写库、不改 registry、不改 LOCKED_CONFIG / 期集 / 因子 / 门槛 / 口径
- 临时副本取证只放 `/tmp` 或 `data/sl-dev036/_*`，结案同批删除
- 复核报告落 `虚拟团队/流转/`，不碰 #5026/#5027 索引（守门人维护）

## §六 交付物

1. 复核报告 `虚拟团队/流转/复核报告-SL-QA-127-SL-DEV-036升格登记独立复核-测试质量.md`（三必答 + A1–A8 逐项证据 + R1–R12 裁定 + 结论 + 交付件/报告 mtime）
2. 取证产物（只读直查输出/快照 quick_check 输出）落 `/tmp`，正文引用；结案同批删除

## §七 结论分档

- **PASS**：A1–A8 全 PASS + R11 三问闭环 → 守门人 gate 复裁 → 结案 #5026（有效因子 1→2）
- **FAIL/存疑**：任一项不符 → 列证据链退回开发返工，不结案

## §八 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线：策略线（SL-*，结案人=守门人）
### ② 预取编号：QA 报告取号 SL-QA-127（#5027）；本单结案不新取号（R11 附属于 SL-DEV-036 #5026）
### ③ 结案判据：A1–A8 全 PASS + R11 三问闭环 + 红线零 FAIL
### ④ 交付物边界：仅 §六 所列复核报告 + 取证产物；点名 add，禁 `git add .` / `git add -A`

---

*策略线守门人 · 2026-12-19 · SL-QA-127（SL-DEV-036 ④ 升格登记 R11，执行人按 SL-AR-034 D-6 = 测试/质量真独立会话）*
