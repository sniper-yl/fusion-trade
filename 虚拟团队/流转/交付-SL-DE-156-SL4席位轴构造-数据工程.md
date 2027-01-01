# 交付：SL-DE-156 · SL-4 席位轴构造 · 数据工程

- 单号：SL-DE-156｜索引 #5110｜批次 SL2-SL4-01｜派单回合 SL-509｜角色：数据工程（DE）｜R11：必派
- 解释器：`.venv/bin/python -V` = Python 3.14.10
- 基线：`master@cb1697e2f2646ce9c1809744ab3c02152b6ca4ea`（tree=dirty，本单新增 3 tracked 文件）
- 冻结参数：`m_cum=729, m=731, α_Bonf=6.84e-05`；两格均 `positive, flip_allowed=false`；IS 窗口 2024-11-01~2026-11-20，DATA_START=2024-05-01，H=5

结论：PASS——两格构造器 + probe 脚本 + 单测交付齐备；calibrate 11/11 PASS、pytest 17/17 PASS、probe 两格有效事件 10437/17318（≥60 前置门 PASS）、pit-check 500 抽样 as_of_mismatch=0、sl1-regression all_match=true；全程只读无写库。

## 一、交付物（3 件）

| 交付物 | 路径 | 行数 |
|---|---|---|
| 构造器 | `src/factors/sl4_lhb_seat.py` | 纯函数 2 格 + 工具函数 5 个 |
| probe 脚本 | `scripts/slde156_lhb_seat_probe.py` | calibrate/probe/pit-check 三子命令 |
| 测试 | `tests/test_slde156_lhb_seat.py` | 17 用例（3 类） |

画像证据落 `data/slde156/`（只增不删）：`probe_profile.json`、`probe_lhb_inst_net_ratio_events.json`、`probe_lhb_hotseat_follow_events.json`、`pit_check.json`。

## 二、因子口径

### C-3a lhb_inst_net_ratio

- 事件 = 该票在 e 上榜（`stock_lhb_seat_history` 有 trade_date=e 行）且 ≥1 行 `seat_type='institution'`
- F = (Σbuy_amt_inst − Σsell_amt_inst) / Σ(buy_amt+sell_amt)_all ∈ [−1,1]
- institution 只认 `seat_type='institution'`（固定 `seat_uid='S0'`），brokerage 名称含「机构」不算
- 无事件返回 None（不补零、不强求全截面）
- 实现：`src/factors/sl4_lhb_seat.py:81` `lhb_inst_net_ratio()`

### C-3b lhb_hotseat_follow

- 热席位 = `seat_uid` 非 NULL 非 S0 且 trailing [e−120 交易日, e−1]（只用 `trade_date<e` 行）净买入上榜（`net_amt>0`）≥3 次（跨全市场）
- 事件 = 该票在 e 上榜且 ≥1 买方行（`direction='buy'`）属热席位
- F = Σbuy_amt_hotseat / Σbuy_amt_all ∈ [0,1]
- seat_uid 沿 SL-AR-041：`'S'+OPERATEDEPT_CODE`；institution 固定 S0；伪码 NULL 行不入热席位统计
- 无事件返回 None
- 实现：`src/factors/sl4_lhb_seat.py:120` `lhb_hotseat_follow()`，热席位计算 `src/factors/sl4_lhb_seat.py:100` `_hot_seat_uids()`

## 三、验收判据

### A1 构造夹具全过

- `calibrate` rc=0：11/11 PASS（端点、institution 识别、伪码排除、S0 排除、trailing 边界、F 范围、无事件不补零）
- `pytest` rc=0：17/17 PASS
- 证据：E2、E3

### A2 PIT 对拍

- `pit-check` rc=0：500 抽样，`as_of_mismatch=0`，`pit_pass=True`
- 热席位 trailing 窗口上界 = e−1 交易日，不含 e 当天行
- 证据：E5

### A3 SL-1 回归保留

- `sldev069_panel_screen.py sl1-regression` rc=0：`all_match=true`
- 证据：E6

### A4 样本画像与前置门

- IS 窗口 499 个 LHB 事件日
- `lhb_inst_net_ratio`：10437 有效事件（≥60 PASS），F min=−0.9048 max=0.6270 mean=−0.0208
- `lhb_hotseat_follow`：17318 有效事件（≥60 PASS），F min=0.0001 max=1.0000 mean=0.7194
- PIT 过滤：`stock_tradability`（`is_suspended=0 AND tradable_buy=1`）
- 证据：E4

### B 非阻塞观察项

- R1：`lhb_hotseat_follow` mean=0.7194 偏高——热席位定义跨全市场统计（不限个股），IS 期间活跃游资席位覆盖广；后续 SL-DEV-073 screen 阶段可结合个股维度细化
- R2：`lhb_inst_net_ratio` mean=−0.0208 略偏空——institution 净卖出略多于净买入，符合龙虎榜 institution 多为卖方的事实
- R3：身份类表（`stock_lhb_hm_map` / `stock_lhb_seat_label_dict` / `stock_lhb_seat_alias`）未进主判，符合「禁用作史期身份源」约束

## 四、数据口径声明

本单所有查询基于 `data/fusiontrader.db`（只读 URI `mode=ro` + `PRAGMA query_only=1`），未执行任何写库语句；`stock_lhb_seat_history`（2,561,462 行 / 2005-01-19~2026-12-25 / 5,490 票）为唯一数据轴；身份类表（`stock_lhb_hm_map` / `stock_lhb_seat_label_dict` / `stock_lhb_seat_alias`，2026-11-11 事后盘点）仅诊断对照、不进主判；PIT 过滤使用 `stock_tradability`（`is_suspended=0 AND tradable_buy=1`）。

## 五、指标来源声明

因子 F 值与事件计数来自 `src/factors/sl4_lhb_seat.py` 纯函数实跑输出；耗时与 rc 来自 evidence_gen 实跑产物（E1–E6）；画像数据来自 probe 子命令产出（`probe_profile.json`，落 `data/slde156/`）；PIT 核验来自 pit-check 子命令产出（`pit_check.json`，落 `data/slde156/`）。

## 六、未成交·未执行记录声明

本单未执行任何 `INSERT/UPDATE/DELETE` 语句；未执行 `screen`（由 SL-DEV-073 接管）；未改 `data/trials_ledger.json`；未跑 `integrity_check` / `VACUUM` / 全表 `count(*)`（分钟线库）；零写库、零写 trials_ledger。

## Evidence Matrix

<!-- evidence_gen:v1 rows=6 fp=3bdbc6de960ef780d63ad41e0835afbb -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys;print(sys.version)" | `3.14.10` | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E1.txt | 1798836496 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E1 | .venv/bin/python -V | [E1] rc=0，0.0s，首行：Python 3.14.10 | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E1.txt | 1798836496 | 72 | e7b5af17318853f8de8047fa7d836412 |
| E2 | .venv/bin/python scripts/slde156_lhb_seat_probe.py calibrate | [E2] rc=0，0.2s，首行：[PASS] 端点·不上榜→None | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E2.txt | 1798836496 | 685 | 1ca16c5611220f0481218a0edb603d65 |
| E3 | .venv/bin/python -m pytest tests/test_slde156_lhb_seat.py -q | [E3] rc=0，0.9s，首行：................. [100%] | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E3.txt | 1798836497 | 197 | 8f0b39df42ca05a4e4284868f6988b20 |
| E4 | .venv/bin/python -c "import json;p=json.load(open('data/slde156/probe_profile.json'));print(json.dumps(p,ensure_ascii=False,indent=2))" | [E4] rc=0，0.1s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E4.txt | 1798836497 | 1693 | 1920bc0e25251354bf9c76dcc5db1eaa |
| E5 | .venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check | [E5] rc=0，18.0s，首行：[pit-check] preloading hot seat index ... | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E5.txt | 1798836515 | 270 | 855935bf50f3f0109937df09a7b2b991 |
| E6 | .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression | [E6] rc=0，2.1s，首行：{ | 虚拟团队/流转/_queue/outbox/SL-DE-156.1/evidence/E6.txt | 1798836517 | 1855 | d44cb591bb6b256f3d408ede4b724eb3 |
