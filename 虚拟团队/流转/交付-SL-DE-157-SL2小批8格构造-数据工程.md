# 交付：SL-DE-157 · SL2-SB01 小批 8 格构造 · 数据工程

- 单号：SL-DE-157｜索引 #5116｜批次 SL2-SB01｜派单回合 SL-517｜角色：数据工程（DE）｜R11：必派
- 解释器：`.venv/bin/python -V` = Python 3.14.10
- 基线：`master@cb1697e2f2646ce9c1809744ab3c02152b6ca4ea`（tree=dirty，本单新增 3 tracked 文件）
- 冻结参数：`m_cum=731, m_batch=8, m=739, α_Bonf=6.765899864682003e-05`（154 披露 `m'=655, α'=7.633587786259542e-05`）；主判 2020+ 84 期，全史 204 期并列披露；`DATA_START=2019-09-01`；H=5；等权不补零；`flip_allowed=false`

结论：PASS——8 格构造器 + probe 脚本 + 单测交付齐备；calibrate 37/37 PASS、pytest 18/18 PASS、pit-check 500 抽样 as_of_mismatch=0、8 格主判有效期全部 84/84（≥60 前置门 PASS）、C-SB7 事件 21,126（≥60）、确定性二次实跑 MD5 一致、sl1-regression all_match=true；C-SB7 尺度不符已按冻结要求 fail-closed 报告，禁静默换公式。

## 一、交付物（3 件）

| 交付物 | 路径 |
|---|---|
| 构造器 | `src/factors/sl2sb01_cells.py` |
| probe 脚本 | `scripts/slde157_sb01_probe.py` |
| 测试 | `tests/test_slde157_sb01.py` |

画像证据落 `data/slde157/`（只增不删）：`probe_profile.json`、`pit_check.json`。

## 二、8 格逐格口径（引自冻结名册，公式零改写）

| 格 | 因子 | 方向 | 窗 | 实现函数 |
|---|---|---|---|---|
| C-SB1 | `lhb_broker_conc_30d` | negative | 30 | `csb1_lhb_broker_conc_30d` |
| C-SB2 | `lhb_northbound_net_30d` | positive | 30 | `csb2_lhb_northbound_net_30d` |
| C-SB3 | `lhb_inst_persist_60d` | positive | 60 | `csb3_lhb_inst_persist_60d` |
| C-SB4 | `zhaaban_fail_share_30d` | negative | 30 | `csb4_zhaaban_fail_share_30d` |
| C-SB5 | `limit_down_stress_30d` | negative | 30 | `csb5_limit_down_stress_30d` |
| C-SB6 | `dzjy_inst_buy_share_30d` | positive | 30 | `csb6_dzjy_inst_buy_share_30d` |
| C-SB7 | `dzjy_factor_divergence_30d` | negative | 30 | `csb7_dzjy_factor_divergence_30d` |
| C-SB8 | `limit_down_open_20d` | negative | 20 | `csb8_limit_down_open_20d` |

身份硬约束：`seat_uid` 非 NULL 非 S0 非 northbound（C-SB1），伪码 NULL 与 S0 不入，禁姓名哈希；`hm_map`/`seat_label_dict`/`seat_alias` 禁作史期身份源（构造器源码零引用，单测覆盖）；C-SB6 严格取 `stock_dzjy_detail` 字面匹配「机构专用」，禁用龙虎榜席位表替代；窗内行只用 `trade_date≤d` / `as_of≤d`。

## 三、验收判据

### A1 构造夹具全过

- `calibrate` rc=0：37/37 PASS（冻结名册逐格 24 项 + 8 格端点/排除/判重/尺度核 + 5 项无事件）
- `pytest` rc=0：18/18 PASS
- 证据：E2、E3

### A2 PIT 对拍

- `pit-check` rc=0：500 抽样 `as_of_mismatch=0`，`pit_pass=True`
- 证据：E5

### A3 只读零写库 + 源表在位

- 构造器与 probe 全程只读 URI（`mode=ro&immutable=1` + `PRAGMA query_only=1`），零写库语句、未访问分钟线库
- `sl1-regression` rc=0：`all_match=true`（E6）
- 源表行数/日期范围：见交付件与 `data/slde157/probe_profile.json`

### A4 样本画像与前置门

主判 84 期（2020-01-23~2026-11-20），每格 `included=1` 且窗内有效值票数 ≥50 的期数均 **84/84 ≥60 PASS**：

| 格 | 主判有效期 | F min | F max | F mean | 全史 204 期有效期 |
|---|---|---|---|---|---|
| C-SB1 | 84/84 | 0.1840 | 1.0000 | 0.7234 | 88/204 |
| C-SB2 | 84/84 | −0.1292 | 0.0655 | 0.0000 | 203/204 |
| C-SB3 | 84/84 | 0.0000 | 0.4000 | 0.0038 | 203/204 |
| C-SB4 | 84/84 | 0.0000 | 1.0000 | 0.2719 | 88/204 |
| C-SB5 | 84/84 | 0.0000 | 0.3333 | 0.0039 | 203/204 |
| C-SB6 | 84/84 | 0.0000 | 1.0000 | 0.2072 | 88/204 |
| C-SB7 | 84/84 | 0.0096 | 1.0000 | 0.5279 | 88/204 |
| C-SB8 | 84/84 | 0.0000 | 0.2000 | 0.0038 | 203/204 |

C-SB7 窗内有效大宗事件数 21,126 ≥60 PASS。全史 204 期并列敏感性披露（LHB/大宗类 4 格受 `DATA_START=2019-09-01` 覆盖约 88 期，属窗口前史边界，非主判 calendar 问题）。证据：E4。

### A5 证据矩阵与确定性

- `evidence_gen.py --check` PASS（生成器标记/指纹一致）
- probe 同参二次实跑（5 期抽样逐格 F 序列归一化 MD5）一致：`609179656929da2372a742b6cd7c8212`

## 四、非阻塞观察与 fail-closed 报告

1. **R1 / C-SB4 两表判重交集**：`stock_zhaaban` 与 `stock_limit_up` 按 `code+trade_date` 全表交集行数 = **0**；构造器中若出现交集返回 None（fail-closed 报告，不静默去重）。
2. **R2 / C-SB7 字段尺度 fail-closed 报告**：`stock_dzjy_detail.premium_rate` 库内为小数（rows=123,838，min=−0.7604，max=0.375，maxabs=0.7604 ≤1），而冻结公式为 `factor_value − premium_rate/100`（假设百分数口径）。构造器**严格按冻结公式实现、不静默换公式**；此处按派单要求显式 fail-closed 报告尺度不符，交由守门人/SL-DEV-074 裁定是否另立改口径单。C-SB7 的 as_of 覆盖率 100%（219,576/219,576 行 `as_of>trade_date`）。
3. **R3 / 全史 204 期敏感性**：单列 §三-A4 表，不混主判。

## 五、数据口径声明

本单基于 `data/fusiontrader.db` 只读 URI（`mode=ro&immutable=1` + `PRAGMA query_only=1`）实跑，零写库、零写 `data/trials_ledger.json`；不访问分钟线库；PIT 票池 = `universe_snapshot_pit(included=1) ∩ universe_tradable_pit(tradable=1) ∩ stock_tradability(is_suspended=0 AND tradable_buy=1)`；`DATA_START=2019-09-01`；复权口径未触及第三套（C-SB2 仅用 `stock_daily.amount`）。

## 六、指标来源声明

F 值与有效期票数来自 `src/factors/sl2sb01_cells.py` 纯函数经 `scripts/slde157_sb01_probe.py probe` 实跑，画像与确定性结果落 `data/slde157/probe_profile.json`（E4 摘要）；PIT 对拍来自 `data/slde157/pit_check.json`（E5）；calibrate/pytest/sl1-regression 与解释器版本来自 evidence_gen 实跑产物（E1–E3、E6）。

## 七、未成交·未执行记录声明

本单未执行任何 `INSERT/UPDATE/DELETE/DROP/ALTER`、未跑 screen / G1–G7 / 结论判定（由 SL-DEV-074 接管）、未改 `data/trials_ledger.json`、未跑 `integrity_check`/`VACUUM`/全表 `count(*)`；无成交/落库/改数记录。

## Evidence Matrix

<!-- evidence_gen:v1 rows=6 fp=ffbe0463182f958d1f0f3604fc77e1aa -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version)" | `3.14.10` | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E1.txt | 1798885923 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E1 | .venv/bin/python -V | [E1] rc=0，0.0s，首行：Python 3.14.10 | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E1.txt | 1798885923 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E2 | .venv/bin/python scripts/slde157_sb01_probe.py calibrate | [E2] rc=0，0.2s，首行：[PASS] C-SB1 冻结口径一致 | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E2.txt | 1798885923 | 1371 | 9d6b2afd48d4222276d11b8925f84140 |
| E3 | .venv/bin/python -m pytest tests/test_slde157_sb01.py -q | [E3] rc=0，0.9s，首行：.................. [100%] | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E3.txt | 1798885924 | 193 | 65784a202a42b6ca4bd1fd41e5508c55 |
| E4 | .venv/bin/python -c "import json;d=json.load(open('data/slde157/probe_profile.json'));print('main',d['main_window'],'floor',d['sample_floor']['results'],'csb7_events',d['main_profile']['_csb7_valid_events'],'overlap',d['csb4_intersection_rows'],'scale_mismatch',d['csb7_scale_check']['scale_mismatch'],'deterministic',d['determinism']['pass'])" | [E4] rc=0，0.1s，首行：main {'start': '2020-01-01', 'end': '2026-11-20', 'periods': 84} floor {'C-SB1': True, 'C-SB2': True, 'C-SB3': True, 'C- | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E4.txt | 1798885924 | 641 | 7a684d41c8a29b75f9c4bdf75c6be89b |
| E5 | .venv/bin/python scripts/slde157_sb01_probe.py pit-check | [E5] rc=0，50.2s，首行：[pit-check] checked=500 as_of_mismatch=0 pit_pass=True | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E5.txt | 1798885974 | 228 | 51e8541e747d5086031345b02d9151ce |
| E6 | .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression | [E6] rc=0，2.4s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E6.txt | 1798885976 | 1855 | d44cb591bb6b256f3d408ede4b724eb3 |
