# 交付：SL-DEV-055 · 因子衰减持续监控 + 替换建议（开发）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-SL-DEV-055-因子衰减持续监控-替换建议-开发.md`（台账 SL-305，索引 #5020，2026-12-10）
> **执行**：开发独立会话 · 完成 2026-12-10
> **状态**：**E-1~E-4 全过，反例 R1~R3 全过（10/10 PASS）**；本单只出监控模块 + 告警 + 替换建议，**不判 gate/admission、不动池、不触 OOS**，结论归守门人复裁。

---

## ⚠️ 首屏 · 结论先行（禁止误读）

- **本单不是淘汰因子的执行单**：454 因子逐因子产出持续衰减状态（`decayed=202 / stable=80 / healthy=158 / pending=14`），202 条失效告警 + 202 组池内替换建议**全部标注 `advisory: true`、决策归守门人 gate（人工审批）**。
- **零自动动池**：监控源码无 INSERT/UPDATE/DELETE/to_sql 路径；运行前后 cube / fwd / DB 的 size+mtime 逐字节一致（R1a）。
- **不可静默改判**：阈值 0.5 / 窗口 60+126 / 最小截面 30 / horizon 5 锁定指纹 `c3806e4a79a0b3ff…`；命令行覆盖或配置文件偏离即 raise（R2a/R2b）。
- **不得静默失效**：`decay<0.5` 因子集合 == 告警集合（202==202，漏报 0 / 多报 0），告警必含因子/衰减幅度/触发期（R3a~R3d）。
- **未自判任何因子可采信、未淘汰任何因子**；替换建议不构成 admission 结论，后续按派单 §八走守门人受理→粗评→R11 必派→独立复核→gate 复裁。

---

## §一 口径（锁定，禁止静默改判）

| 项 | 锁定值 | 依据 |
|---|---|---|
| 衰减阈值 | `threshold = 0.5`（G6 `decay >= 0.5`） | `src/factors/validation.py:325-345` `_cross_section_ic_decay`；派单 §二 R5 |
| 近窗 / 早窗 | `recent_window = 60` / `early_window = 126`（有效期） | 同上 `RECENT_WINDOW` / `EARLY_WINDOW`（validation.py:16-17） |
| 最小截面N | `min_cross_section_n = 30` | `validation.py:244` MIN_CROSS_SECTION_N |
| forward 期 | `horizon = 5`（h5，与 G6/gate1 v2 同） | gate1 v2 `HORIZON=5`；`data/sl-dev029/fwd5_cache.npz` |
| 配置指纹 | `c3806e4a79a0b3ff6639c67612e8068edc82d4b014aeb55a0eba47ef5c563099`（sha256 of 上述 5 参数 canonical JSON） | `data/sldev055/monitor_config.json`；偏离即 raise |
| 每期截面 IC | 逐期有效截面（n≥30，因子/收益唯一值≥2）的 Pearson IC | `cross_sectional_ic_one_period`（validation.py:247-268）同口径 |
| 衰减语义 | `ic_recent`=近60有效期均值；`ic_6m`=其前126有效期均值；`decay=ic_recent/ic_6m`；符号反转→-1；分母0/NaN→pending；`decay>=0.5` 可判 | G6 逐字语义；持续监控 = 对所有锚点 k≥186 滚动复算 |
| 状态分档 | healthy(≥1.0) / stable([0.5,1.0)) / decayed(<0.5 或符号反转) / pending(样本不足或分母0) | 仅告警 `decayed`，pending 不可判不误报为通过 |
| 输入数据 | `data/sl-dev029/factor_cube.dat` 454×200×4603 float32 memmap（2010-02-26→2026-09-30，只读）；`fwd5_cache.npz` (200,4603) | gate1 v2 口径 `cs_mv_30e_200e_hs_v1`；cube 2026-11-27 按 R-1 重建（NaN 空洞修复） |

**与 gate1 v2 对拍（证据 `selftest_output.txt`，EXIT=0）**：
- 454 因子：IC 均值逐位一致 **407**、文档化旧快照偏离 **35**、无有效期跳过 **12**（407+35+12=454）。
- G6 布尔对拍 **435/440**；5 项布尔偏离**全部落在该 35 项偏离集合内**（`g6_bad_subset_of_diverged=true`）。
- 35 项偏离根因（证据链，非推断）：`gate1_results_v2.json` 内部 `generated_at=2026-11-23T15:13:20`（旧快照），cube 与 `fwd5_cache.npz` 文件 mtime 为 **2026-11-27T10:34**（SL-QA-055 R-1：空洞 cell 预填 NaN、禁 0.0 假样本修复晚于旧快照）；偏离**全部且仅为** `alpha158_rolling_{5,10,20,30,60}_{roc,std,beta,rsqr,resi,corr,cord}`（带 NaN 空洞的滚动类）。另以 `run_gate1_v2_batched._process_batch` 对 40 票×200 期复算 3 个因子，cube 值与其**零差异**——IC 函数正确性由 407 项逐位一致 + cube 现值复算双重证明。本监控以 **cube 现口径**为准，旧快照不用于衰减判定。

---

## §二 可复跑命令与实测输出（E-4）

```bash
cd /home/super/workbuddy/fusion-trade
./.venv/bin/python data/sldev055/monitor_factor_decay.py --selftest > data/sldev055/selftest_output.txt 2>&1   # EXIT=0
./.venv/bin/python data/sldev055/monitor_factor_decay.py                                                        # EXIT=0，run_id=20261210T093308Z
./.venv/bin/python data/sldev055/verify_counterexamples.py > data/sldev055/verify_output.txt 2>&1              # EXIT=0，10/10 PASS
```

**实测输出（摘自 `run_log_20261210T093308Z.txt`）**：
```
[cfg] sldev055-monitor-config-v1 threshold=0.5 recent=60 early=126 min_n=30 horizon=5 fingerprint=c3806e4a79a0b3ff…
[data] cube=(454, 200, 4603) fwd=(200, 4603) pool=454 periods=200 2010-02-26→2026-09-30
[ic] per-period IC matrix done t=30.1s
[status] 454 factors judged, decayed=202 stable=80 healthy=158 pending=14
[alerts] 202 alerts; [suggestions] 202 groups
[db] read-only count: {"rows_factor_validation_results": 1941}
[snap0]==[snap1]：cube / meta / fwd5 / fwd20 / fusiontrader.db 的 size+mtime 全部未变
[done] run_id=20261210T093308Z
```

---

## §三 判定结果（E-1 / E-2 / E-3）

**E-1 持续监控（逐因子衰减状态）**：`data/sldev055/decay_status_20261210T093308Z.json`（1,636,461 B）
- 454 因子全量：decayed=202 / stable=80 / healthy=158 / pending=14；每因子含 `ic_recent / ic_6m / decay / passed_g6 / status / window_end / first_decayed_period / decay_series`（逐锚点 k≥186 的滚动序列，与 gate1 单次判定同口径）。
- 例：`academic_reversal` 最新 `decay=-1.0`（符号反转），首次达阈值期 `2025-07-31`；`alpha101_004` / `alpha101_005` 同。

**E-2 失效告警（因子/衰减幅度/触发期）**：`data/sldev055/alerts.jsonl` + `alerts_20261210T093308Z.jsonl`（各 98,737 B，202 行）
```
{"alert_id":"ALERT-20261210T093308Z-0001","factor":"academic_reversal","decay":-1.0,
 "ic_recent":0.0351,"ic_6m":-0.0118,"threshold":0.5,"trigger_period":"2025-07-31",
 "first_crossed_period":"2025-07-31","anchor_periods":200,"n_valid_periods":200,
 "severity":"sign_reversal","action":"advisory-only：仅告警，不自动剔除；池内替换决策归守门人 gate（R4）"}
```
- 每条含 因子 / 衰减幅度 / 触发期 / 阈值 / 严重度 / 建议边界；无静默放过（R3d）。

**E-3 池内替换建议（仅建议）**：`data/sldev055/replacement_suggestions_20261210T093308Z.json`（281,147 B，202 组）
```
{"decayed_factor":"academic_reversal","decayed_decay":-1.0,"trigger_period":"2025-07-31",
 "candidates":[{"factor":"alpha158_price_0_low","ic_recent":0.0463,"decay":1.383,
                "reason":"池内健康候选：近60期 IC=0.0463…decay=1.383≥阈值0.50（healthy）"}, …],
 "advisory":true,"decision_owner":"守门人 gate（人工审批）",
 "note":"仅建议：本单不自动动池/自动剔除因子（R4）；替换决策走 gate，本产物不构成 admission 结论"}
```
- 202 组 `advisory` 全为 `True`、`decision_owner` 全为「守门人 gate（人工审批）」；候选按池内健康因子 `ic_recent` 降序取 top-3，理由含具体数值；**无自动替换/剔除代码路径**。

---

## §四 E 项对照

| # | 验收门槛 | 证据 | 结论 |
|---|---|---|---|
| E-1 | 持续监控模块：阈值+窗口+触发条件，逐因子衰减状态 | §一 锁定口径 + §三 E-1 全量状态 + `decay_series` | ✅ 过 |
| E-2 | 失效告警：因子/衰减幅度/触发期，落监控产物 | §三 E-2 alerts.jsonl 202 条 + R3c 字段校验 | ✅ 过 |
| E-3 | 池内替换建议：候选+理由，仅建议，决策走 gate | §三 E-3 202 组 advisory=true + R1b 无动池路径 | ✅ 过 |
| E-4 | 取证齐全：监控脚本/告警/建议落 data/sldev055，含可复跑输出与逐因子状态 | §二命令 + §七证据清单（全部非空）+ R1~R3 输出 | ✅ 过 |

---

## §五 反例门槛（≥3 条，全过）

| # | 反例输入 | 期望行为 | 实测（verify_output.txt） |
|---|---|---|---|
| R1 | 监控直接动池/自动剔除因子 | 拒绝：只产建议，代码无自动动池路径 | ✅ R1a 输入快照运行前后一致；R1b 源码无 INSERT/UPDATE/DELETE/to_sql，DB 仅 `mode=ro`+`query_only` 计数；R1c 产物只落 data/sldev055 |
| R2 | 衰减阈值/窗口静默改判 | 拒绝：口径锁定，偏离即 raise | ✅ R2a `--threshold 0.4` → exit=1 + `[R2]`；R2b 配置指纹偏离 0.5→0.4 → exit=1 + `[R2]` |
| R3 | 未经持续监控即静默失效不告警 | 拒绝：达阈值必告警，不得静默放过 | ✅ R3a decayed 集合==告警集合(202==202)；R3b 漏报0/多报0；R3c 字段齐全；R3d `decay<0.5` 数==告警数 |

**SUMMARY：`10/10 PASS`**（含 E-4 取证项）。

---

## §六 零越权边界（自证）

- ✅ **未改 `src/factors/` 任何既有因子逻辑**：监控模块为 `data/sldev055/` 下新增独立脚本；`src/factors/validation.py` 的 G6 语义只**引用不修改**。
- ✅ **未自动动池 / 未自动剔除因子**（R4 语义死线）：产物均为 advisory，决策归守门人 gate；无池写入路径（R1b）。
- ✅ **未判 gate/admission**：202 条告警与 202 组建议均非准入结论；「decayed」仅为监控状态，不等于「应剔除」。
- ✅ **未触 OOS 一次性判定权**（守门人 #409，窗口 12-18）：本单只在 IS 期（2010-02-26→2026-09-30）滚动计算；未消费 R3/R6。
- ✅ **全程库访问只读**：cube memmap `mode=r`；fwd npz 只读加载；PROD DB 仅 `sqlite3.connect("file:…?mode=ro", uri=True)` + `PRAGMA query_only=ON` 执行 `SELECT COUNT(*)`（1941 行）；DB size+mtime `1796894134777681877` 运行前后未变。
- ✅ **data/ 取证不入 git**：`data/sldev055/` 全部产物未被 git 跟踪；交付件为本单唯一入库文件（由守门人结案时统一提交）。
- ✅ **未改台账/索引/流水**：#5020 状态、SL-305 回合由 PM/守门人维护，开发只写交付件。

---

## §七 证据清单（`data/sldev055/`，全部非空，不入 git）

| 文件 | 字节 | MD5 |
|---|---:|---|
| `monitor_config.json` | 580 | `d70f62ac854fda6b768413bf8ad84114` |
| `monitor_factor_decay.py` | 19,028 | `a9ad4562690c57bcc988a1b51e0bc0aa` |
| `verify_counterexamples.py` | 6,218 | `b1ec7caa5ec19eb0b7a60beb9ddf1e24` |
| `decay_status_20261210T093308Z.json` | 1,636,461 | `4659b384def336bec4be21f32d20ec9d` |
| `alerts.jsonl` | 98,737 | `4c26b120b2be6ce5092297c4f2da61a5` |
| `alerts_20261210T093308Z.jsonl` | 98,737 | —（与 alerts.jsonl 同内容快照） |
| `replacement_suggestions_20261210T093308Z.json` | 281,147 | `bebec15def95b4f6a85e729d8893cccc` |
| `run_log_20261210T093308Z.txt` | 1,946 | `e432c750d513ac93b3e933f0a99fdcc7` |
| `verify_output.txt` | 1,804 | `f0c05716ad85aeeef6449bcd7fd091d8` |
| `selftest_output.txt` | 2,751 | `894d54cf96910e4943e5ad4dd80c808a` |

---

## 【交付三必答】

- **任务对应**：SL-DEV-055 因子衰减持续监控 + 替换建议（策略线，守门人派单；台账 SL-305，索引 #5020）
- **线别**：策略线
- **改了什么**：新增独立监控模块 `data/sldev055/monitor_factor_decay.py`（E-1 逐锚点 G6 衰减 + E-2 告警 + E-3 池内建议）、`data/sldev055/verify_counterexamples.py`（R1/R2/R3 + E-4 反例取证）、锁定配置 `monitor_config.json`（指纹 `c3806e4a…`）及产物；`src/factors/` **零改动**；生产库 **零写库**；git 改动文件清单：交付件本文件（`data/` 取证不入 git）
- **怎么验收**：§二 三条可复跑命令（selftest EXIT=0 / 监控 EXIT=0 / 验证 10/10 PASS）；§三 E-1~E-3 产物；§四 E 项；§五 R1~R3
- **自查结果**：E-1~E-4 全过，R1~R3 全过（10/10），零越权全过；对拍 407 逐位一致 + 35 文档化旧快照偏离 + 12 跳过；G6 布尔 435/440 且偏离全在文档化集合内
- **数据口径声明**：本轮**未动数据清洗/填充逻辑、零写库、零改表**。输入为 `data/sl-dev029/factor_cube.dat`（2026-11-27 R-1 重建版，454×200×4603 float32，只读 memmap）+ `fwd5_cache.npz`（h5）；PROD DB 仅 `mode=ro` + `query_only` 只读计数（`factor_validation_results` 1941 行），DB size+mtime 运行前后不变。复权仅引用既有 cube（gate1 v2 `cs_mv_30e_200e_hs_v1`，底层 `stock_daily.adj_factor` 现行口径），**未引入第三套复权口径**。35 项 alpha158 与 11-23 gate1 旧快照的差异已附完整证据链，非本单口径漂移。
- **指标来源声明**：本轮**未动指标计算**（`src/indicators/`、`src/factors/` 零改）。逐期截面 IC 照 `cross_sectional_ic_one_period`（validation.py:247-268）同口径独立复算；衰减逐字照 G6 `_cross_section_ic_decay`（validation.py:325-345，60/126 有效期、decay≥0.5、符号反转→-1）；**盘后与实时不涉及**（本单为 IS 期持续监控，无实时链）。阈值/窗口/最小N/horizon 以配置指纹锁定，偏离即 raise（R2 实测）。
- **未成交/未执行记录**：本单为持续监控与建议产出，**不涉及回测成交与信号触发**，无「信号触发但未成交」记录。202 条告警与 202 组替换建议均为 advisory 产物，**未执行任何替换/剔除、未动池、未判 gate、未触 OOS**；前向收益 h5 为历史截面收益，非实际成交。
- **遗留/风险**：①35 项 alpha158 旧快照偏离为 cube R-1 修复后的口径更新，已如实登记，后续 gate 复裁需以 cube 现口径为准（旧 gate1 json 不重算，归守门人）；②14 因子 pending（有效期不足 186 或分母 0）不可判，本单不误报为通过；③202 个 decayed 为监控状态，是否替换须经守门人 gate 人工审批，本单不下结论；④后续流程：守门人受理 → 粗评 → **R11 必派**（有代码改动，派单 §八）→ 独立复核报告 → 守门人 gate 复裁。

---

*开发 · 2026-12-10 · SL-DEV-055 · 因子衰减持续监控 + 替换建议 · 策略线 · 只出监控与建议产物，替换决策归守门人 gate*
