# 复核报告：SL-QA-176 · 独立复核 SL-DE-157（SL2-SB01 小批 8 格构造）· 测试质量

结论：PASS_WITH_CAVEAT——A1–A6 阻塞判据全 PASS、C1–C12 合规全通过、8 行语义重算与 22 件基线零变化；非阻塞观察 4 条（R1 交付 A3 源表行数指针不准但实质成立、R2 patch 末尾换行差 1 字节、R3 C-SB7 尺度 fail-closed 待守门人裁定、粗评 R4 基线措辞滞后）

- 单号：SL-QA-176｜索引 #5118｜父单 SL-DE-157（#5116，attempt 1）｜台账回合 SL-518｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：`虚拟团队/流转/交付-SL-DE-157-SL2小批8格构造-数据工程.md`（8,445 B / `ec379925da6bee420db259e30f401557`）、outbox `虚拟团队/流转/_queue/outbox/SL-DE-157.1/`（patch 42,458 B / `349fef0a5732f37b5013038cc52d713a`，manifest 2/2）、预注册/名册/粗评、3 件新增源码文件与 data/slde157 画像产物
- 解释器：`.venv/bin/python -V` = Python 3.14.10（E0）
- 独立证据：`data/slqa176/`（只增不删；E3 在隔离副本 probe_isolated.py 上以 OUT_DIR=data/slqa176 复跑，绝不覆写 data/slde157 原件）
- 冻结参数核对：`m_cum=731, m_batch=8, m=739, α_Bonf=6.765899864682003e-05, m'=655`；`flip_allowed=false`；`data/trials_ledger.json` MD5 `a54e73e851c27a8443de14319318d3f8` 未动

## 一、阻塞判据 A1–A6

| 判据 | 做法与实测 | 判定 |
|---|---|---|
| A1 E1–E6 独立复跑 | E2：calibrate 37/37 PASS、pytest 18 passed；E3：隔离复跑 pit-check `checked=500 as_of_mismatch=0 pit_pass=True`、probe 主判 84 期（2020-01-23~2026-11-20）、全史 204 期、8 格 floor 全 True、C-SB7 事件 21,126、C-SB4 交集 0、scale_mismatch True、确定性 MD5 `609179656929da2372a742b6cd7c8212`；E4：sl1-regression `all_match=true`。隔离复跑的 pit_check.json / probe_profile.json 与 DE 原件逐字节一致（MD5 `f9cc582f…` / `5b73206e…`） | PASS |
| A2 证据矩阵 MD5 | E1：G-4 6 件 size/mtime/MD5 全一致；交付件矩阵 7 行（解释器 + E1–E6）逐行 size/mtime/MD5 与 outbox evidence 实物一致；`evidence_gen --check` rc=0；解释器行只写 3.14.10；E4 复跑 E5 命令 `md5sum` 逐行吻合 | PASS |
| A3 样本底与事件底 | E5：8 格（≥3）独立核主判有效期 84/84 ≥60，min/max/mean 与交付 A4 表逐格 4 位小数一致；C-SB7 有效大宗事件 21,126 ≥60；有界 SQL 复核 `premium_rate` 123,838 行 maxabs 0.7604、C-SB4 交集 0；代码与单测确认 `MIN_VALID_CODES=50` / `MIN_VALID_PERIODS=60` / `MIN_EVENTS_CSB7=60`、probe 未达底 `return 2` fail-closed、C-SB4 交集返回 None | PASS |
| A4 只读零写库审计 | E6：构造器 `sqlite3.connect` 0 处、写 SQL 0 处；probe 仅只读 URI `file:...?mode=ro&immutable=1` + `PRAGMA query_only=1`，21 条写语句全在 L71–109 的 `:memory:` calibrate 夹具内；无 hm_map / seat_label_dict / seat_alias 实际引用（单测 `test_hm_map_not_used` 显式禁入）；未访问分钟线库；trials_ledger MD5 不变 | PASS |
| A5 交付形式 | E7：首行 `# 交付：`、行首 `结论：PASS`、三必答三字段字面齐、七列矩阵含 `解释器` 行（仅 3.14.10）；DONE 由 seal 自写（非手写）；3 件新增文件为 untracked（结案由守门人点名 add） | PASS |
| A6 C1–C12 + R1–R3 + 语义重算 | E7：C1–C12 全通过；8 行（全 8 格）语义重算核对名册 ↔ 构造器 DIRECTIONS/WINDOWS ↔ 交付 §二表 ↔ 预注册全一致；R1/R2/R3 独立判定见第二节 | PASS |

## 二、R1–R3 非阻塞逐条落判

1. **R1 源表行数证据指针：实质成立、指针不准（非阻塞）**。E6 有界只读复测 4 张源表与裁定 §三.2 完全一致：stock_lhb_seat_history 2,561,462 行（2005-01-19..2026-12-25）、stock_dzjy_detail 221,239（2010-01-04..2026-12-25）、stock_tradability 15,075,959（2010-01-04..2026-12-25）、stock_zhaaban 74,645（2010-01-05..2026-12-25）。交付 A3 行「源表行数/日期范围：见交付件与 probe_profile.json」确未指向含行数的实物（正文与 profile 键均无源表行数），指针不精确；但行数与日期区间本身经独立复测属实，不构成阻塞。建议后续交付直接列源表行数表或指向裁定件 §三.2。
2. **R2 patch 与工作区差 1 字节/文件：成立、不影响交付（非阻塞）**。E6 在临时目录应用 patch 后逐字节比对：sl2sb01_cells.py 12,595 vs 12,594、slde157_sb01_probe.py 16,816 vs 16,815、test_slde157_sb01.py 11,538 vs 11,537，三文件均仅多 1 个末尾换行，其余逐字节一致；`git apply --check` rc=0。仅文件尾空白差异，不影响代码语义与测试；结案时守门人点名 add 工作区文件即可，建议在实施单统一补末尾换行。
3. **R3 C-SB7 尺度不符 fail-closed：事实成立、流程出口明确（非阻塞）**。E5/E6 有界复核：`stock_dzjy_detail.premium_rate` 在 DATA_START..MAIN_END 内 123,838 行，min −0.7604、max 0.375、maxabs 0.7604 ≤1（小数），而冻结公式 `factor_value − premium_rate/100` 假设百分数口径。构造器 csb7 严格按冻结公式 `/100.0` 实现、未静默换公式，单测 `test_csb7_literal_formula_no_scale_fix` 覆盖；probe 报 `scale_mismatch=True` 与 fail-closed 报告，交付明确「守门人在派 SL-DEV-074 前裁定」为流程出口。本单不越界改公式，判非阻塞。
4. **粗评 R4（交付基线措辞滞后，非阻塞）**：交付件写基线 master@cb1697e2…（tree=dirty），当前 HEAD 已前移（PM 他单）；不影响本单 3 文件核验与 R2 逐字节比对。

## 三、三必答声明

- **数据口径声明**：只读访问 `data/fusiontrader.db`（`file:data/fusiontrader.db?mode=ro&immutable=1` + `PRAGMA query_only=1`）；隔离复跑产物只写 `data/slqa176/`，未覆写 data/slde157 原件、未改 outbox 与 DE 证据、未改代码、未改 `data/trials_ledger.json`（MD5 `a54e73e8…` 前后一致）、未访问分钟线库。
- **指标来源声明**：全部指标来自交付件与其 Evidence Matrix E1–E6、预注册/名册/粗评、以及本会话亲跑产物 E1–E7（命令与产物见下方矩阵）；8 格样本底/事件底数值来自隔离复跑 probe_profile.json 与有界 SQL 复核。
- **未成交·未执行记录声明**：本复核为纯只读 R11 复核，未跑 screen / G1–G7 / 结论判定，无下单、成交或执行记录；无未成交或未执行记录需要声明。

## 四、边界自查与红线

- 零写库、零改码、零改 trials_ledger、零改 outbox 与 DE 证据原件（22 件基线 E7 复查 changed=[]）；未 `git add`/commit；无 SQL 写语句触及生产库；不越界改 C-SB7 公式；结论行行首 `结论：`。

## Evidence Matrix

<!-- evidence_gen:v1 rows=7 fp=bf8dee0ed569560bf9fbbff1bf0002cd -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python data/slqa176/e1_g4_matrix.py | [E1_g4_matrix] rc=0，0.3s，首行：OK G4 交付件 got=(8445, 'ec379925da6bee420db259e30f401557', 1798886003) want=(8445, 'ec379925da6bee420db259e30f401557', 179 | data/slqa176/E1_g4_matrix.txt | 1798889315 | 2412 | b0db995ba6c123eac33a4df4e42312c2 |
| E2 | bash data/slqa176/e2_calibrate_pytest.sh | [E2_calibrate_pytest] rc=0，0.9s，首行：=== calibrate === | data/slqa176/E2_calibrate_pytest.txt | 1798889316 | 1514 | 33f71b680bf39ae8a4339e6d45d79045 |
| E3 | bash data/slqa176/e3_replay.sh | [E3_replay] rc=0，243.4s，首行：=== pit-check (isolated OUT_DIR=data/slqa176) === | data/slqa176/E3_replay.txt | 1798889560 | 2077 | a3296fabbc9dd84151b0f2bf7203488b |
| E4 | bash data/slqa176/e4_sl1_md5.sh | [E4_sl1_md5] rc=0，2.0s，首行：=== sl1-regression === | data/slqa176/E4_sl1_md5.txt | 1798889562 | 2526 | b0e9a3ba6507b46028a34931590748d2 |
| E5 | .venv/bin/python data/slqa176/e5_sample_floor.py | [E5_sample_floor] rc=0，0.4s，首行：main_window {'start': '2020-01-01', 'end': '2026-11-20', 'periods': 84} floor {'C-SB1': True, 'C-SB2': True, 'C-SB3': Tr | data/slqa176/E5_sample_floor.txt | 1798889562 | 1505 | 68d8febaea77c791c60d5bb8ed478c69 |
| E6 | .venv/bin/python data/slqa176/e6_audit.py | [E6_audit] rc=0，4.7s，首行：cell sqlite3.connect count: 0 | data/slqa176/E6_audit.txt | 1798889567 | 1355 | 927586606004fe236c2f555774156465 |
| E7 | .venv/bin/python data/slqa176/e7_compliance.py | [E7_compliance] rc=0，0.1s，首行：OK A5 首行 # 交付： | data/slqa176/E7_compliance.txt | 1798889567 | 1602 | b08ac7c9567ce039ecccde128c4db781 |
| 解释器 | .venv/bin/python -V | 3.14.10 | data/slqa176/E0_interpreter.txt | 1798889172 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
