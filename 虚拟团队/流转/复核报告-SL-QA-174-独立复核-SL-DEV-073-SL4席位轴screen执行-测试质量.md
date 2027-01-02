# 复核报告：SL-QA-174 · 独立复核 SL-DEV-073（SL-4 席位轴 screen 执行）· 测试质量

结论：PASS_WITH_CAVEAT——A1–A6 阻塞判据全 PASS、C1–C12 合规全通过、原始行独立重算 16/16 指标一致；非阻断记录 3 条（R1 screen 事件未过 PIT 可交易过滤、R2 C-2 源表偏差仅影响 G7 诊断、R3 decay 默认 0.5），不影响放行。

- 单号：SL-QA-174｜索引 #5113｜台账回合 SL-513｜父单 SL-DEV-073（#5111）｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：`scripts/sldev073_sl4_screen.py`（34,165 B）、`tests/test_sldev073_sl4.py`（12,833 B）、`data/sldev073/screen_result.json`（4,334 B）、交付件 `虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md`（9,081 B）
- 基线：当前 HEAD（`ea50ba60` 之后工作区），父单 3 文件仍为未跟踪态（`??`），入库归守门人
- 解释器：`.venv/bin/python -V` = Python 3.14.10（E0）
- 复核方式：纯只读复跑 A1–A6 + 从 `stock_lhb_seat_history` / `stock_daily` 原始行独立重算 screen 指标 + C1–C12 机械核查；独立证据落 `data/slqa174/`（只增不删），未改代码、未写库、未动 `data/trials_ledger.json`。

## 一、G-4 与父单交付物指纹核验（E5、E8）

派单 §〇 G-4 7 行逐件核对，MD5 与字节数**全部一致**（E8 `g4_all_ok=true`）：

| # | 件 | 字节 | MD5 |
|---|---|---|---|
| G-4-1 | `预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 | `f8e2c316a16ab4d4881376bcbee98987` |
| G-4-2 | `附件-SL4-lhb席位轴预注册名册-守门人.json` | 2,000 | `566d9c56c7a208e0d32cf23b9715b2ea` |
| G-4-3 | `data/trials_ledger.json` | 3,780 | `26f508a122be1084b29c74d600fc5660` |
| G-4-4 | `交付-SL-DE-156-SL4席位轴构造-数据工程.md` | 6,821 | `d0e973b8b8f1378ebcdbcbcbc225993a` |
| G-4-5 | `src/factors/sl4_lhb_seat.py` | 6,211 | `2119abf89c126f1254103e3f14c4e8b2` |
| G-4-6 | `scripts/slde156_lhb_seat_probe.py` | 18,035 | `ba68616698d05ccd3b886864289230a2` |
| G-4-7 | `复核报告-SL-QA-173-独立复核-SL-DE-156-SL4席位轴构造-测试质量.md` | 11,467 | `4d6e74df640f324244fd7d871e11a56e` |

父单交付物：screen 脚本 `67306ff918ef28dd737deb46ad299d0d`、单测 `679c2ce675b4a346ad9f04a400dec7da`、`screen_result.json` `f8d6ba7a94181739662c495139458484`、交付件 `6f863e1c70ac64fb31280641c3ce0bd4`，均与派单/交付件一致。

## 二、A1–A6 阻塞判据（逐项）

| 项 | 判据 | 实测 | 判定 |
|---|---|---|---|
| A1 | calibrate rc=0（G-4 7/7、名册 12/12、ledger 729、sl1 all_match）；pytest 39/39 | E1：G-4-1~7 全 OK、名册 `all_ok=True`、`trial_cells=729 ok=True`、sl1-regression `rc=0 ok=True`/`all_match=true`、`[calibrate] PASS`，rc=0；E3：`39 passed in 1.32s`，rc=0 | PASS |
| A2 | screen rc=0；JSON 固化冻结参数；名册 2 行；方向 positive/flip_allowed=false；两格 all_pass=False | E2：rc=0（177.7s）；JSON `frozen_params` = m_cum 729 / combo_layer_cells 0 / m_batch 2 / m 731 / alpha_bonf 6.839945280437756e-05 / m_prime_ex84 647 / alpha_sensitivity_ex84 7.727975270479135e-05 / direction positive / flip_allowed false / H 5 / min_events_per_factor 60；名册 `factor_cells=2`（恰 2 格）；两格 `all_pass=False`、`pass_bonf=False`、`pass_sensitivity_ex84=False`（inst：IC 0.016285、RankIC 0.020725、t_eff 1.080098、p 0.280098；hotseat：IC −0.016153、RankIC −0.031487、t_eff −1.402505、p 0.160765），不降门槛不翻向 | PASS |
| A3 | 代码审计无生产库写语句；只读 URI `mode=ro&immutable=1`；pit-check `as_of_mismatch=0` | E8：screen 写语句仅 `CREATE TEMP TABLE _tmp_needed` / `INSERT INTO _tmp_needed` / `DROP TABLE _tmp_needed`（临时表，非生产表；`C2_writes_only_temp=true`），构造器 `C2_factor_write_hits=[]`，probe 写语句全在 `:memory:` 夹具（`C2_probe_writes_all_in_memory_fixture=true`）；`_ro_conn` = `file:{DB_PATH}?mode=ro&immutable=1`（`C2_ro_uri=true`）；E6：`checked=500 mismatches=0 pit_pass=True`，rc=0 | PASS |
| A4 | probe 两格有效事件 10437/17318 ≥60；JSON 留痕 n_events_total=31831、n_returns=30958 | `data/slqa174/E10_probe.txt`：`lhb_inst_net_ratio: 10437 valid events (≥60: PASS)`、`lhb_hotseat_follow: 17318 valid events (≥60: PASS)`（`probe_profile.json` 已同步 `data/slqa174/probe_profile.json`）；E8/JSON：`n_events_total=31831`、`n_returns=30958`；E7 重算两值一致 | PASS |
| A5 | `evidence_gen --check` 交付件 rc=0；同参数 screen 再跑一次归一化 JSON MD5 一致 | E4：`--check 通过`（标记/指纹/摘要格式一致），rc=0；E9：orig 与 rerun（去 `timestamp`）`orig_norm_md5=rerun_norm_md5=1b1e389b9baf9c8b1ce5f1cba1c9e299`、`identical=True`；复跑产物存 `data/slqa174/screen_result_rerun.json` | PASS |
| A6 | 交付件形式 + C1–C12 合规 + 原始行重算 | 交付件含行首 `结论：`、三必答、`## Evidence Matrix` 七列含 `解释器` 行；E8 `ALL_OK=True`（C1–C12 见 §三）；E7：从原始行独立重算 `n_events_total=31831`、`n_returns=30958`、两格 `n_events`/`n_ic_periods`/IC/RankIC/ICIR_ann/t_eff/p/gross_ret 共 16 项全部 `match=true`（`ALL_MATCH=True`） | PASS |

## 三、C1–C12 合规（E8）

| 项 | 要求 | 实测 | 判定 |
|---|---|---|---|
| C1 | 交付件行首 `结论：` | 交付件第 160 行 `结论：PASS（…）`（`C1_delivery_conclusion_line=true`） | 通过 |
| C2 | 只读 URI | screen `_ro_conn` = `file:{DB_PATH}?mode=ro&immutable=1`；probe 同（`C2_ro_uri=true`）；无生产表写语句 | 通过 |
| C3 | 禁 `git add .`/`-A` | 父单 3 文件仍 `??` 未跟踪、staged 列表空（`C3_staged=[]`） | 通过 |
| C4 | m=731/α 不变 | JSON `frozen_params` m=731、α=6.839945280437756e-05、m'=647、α'=7.727975270479135e-05；台账 MD5 `26f508a122be1084b29c74d600fc5660`、`trial_cells=729` 复核前后一致 | 通过 |
| C5 | 方向 positive 不翻向 | JSON `direction=positive`、`flip_allowed=false`；名册两格同；构造器 `FLIP_ALLOWED = False`；两格 `all_pass=false` | 通过 |
| C6 | `seat_uid` 沿 AR-041 | 全表 `seat_uid='S'+OPERATEDEPT_CODE` 0 例外（`C6_uid_mismatch=0`）；伪码行 `seat_uid IS NULL` 8,484 行；institution 行全 `S0`（`C6_inst_not_S0=0`） | 通过 |
| C7 | `hm_map` 不进主判 | screen 与构造器中 `hm_map|label_dict|alias` 0 命中；主数据源仅 `stock_lhb_seat_history` | 通过 |
| C8 | 样本底不降门槛 | `MIN_EVENTS_PER_FACTOR = 60`、JSON `min_events_per_factor=60`、`n < 60` 时 fail-closed 打印并退出 | 通过 |
| C9 | 无事件不补零 | 构造器 `return None` 5 处；名册 `zero_fill=false`；`caliber=event_cohort` | 通过 |
| C10 | 禁姓名哈希 | screen/构造器 `seat_name` 0 命中；`hashlib.md5` 仅用于文件 MD5 与 determinism hash（不含姓名） | 通过 |
| C11 | trailing 只用 `trade_date<e` 行 | 构造器 `bisect_left(trading_days, e)` 后取 `idx-1`；screen `_preload_hot_seat_index` 用 `trailing_window(td, e)`；抽样 10 个事件日窗口均 `start < end < e`（`C11_sample_window_violations=0`） | 通过 |
| C12 | 交付件 Evidence Matrix MD5 与实物一致 | 交付矩阵 6 行（解释器+E1–E5）产物均在 `data/sldev073/evidence/`，逐行 MD5/size 复核一致（`C12_all_match=true`） | 通过 |

## 四、发现与非阻断观察

1. **R1（非阻塞，派单已列）PIT 过滤偏差**：`_collect_events`（screen line 218）取 IS 窗口内 `stock_lhb_seat_history` 全部 `(code, e)`（31,831），未过 `stock_tradability` PIT 过滤；因此 screen 两格 `n_events` 为 17,930 / 30,231，而 probe PIT 有效事件为 10,437 / 17,318。两套口径均 ≥60，结论方向一致（两格均负结果不通过），记录待守门人裁决是否后续补 PIT 过滤重算。
2. **R2（非阻塞，派单已列）C-2 源表偏差**：`_compute_c1_c2_values` 中 C-2（`dzjy_inst_net_30d`）取自 `stock_lhb_seat_history` 派生而非 `stock_dzjy_detail`，仅用于 G7 相关性诊断；本批 `corr_max` = 0.607315 / −0.270390，均 ≤0.8，不影响主判。
3. **R3（非阻塞，派单已列）decay 默认值**：screen lines 522/524 样本不足时 `decay` 默认 0.5，可能掩盖 G6；本批两格实算 decay = 2.367570 / 5.848625，均 >0.5，未触发默认分支。
4. **复跑对父单 JSON 的副作用（已处置）**：`screen` 每次运行会重写 `data/sldev073/screen_result.json`（仅 `timestamp` 变化，归一化 MD5 一致）。本次 QA 复跑后将父单原件字节还原（MD5 仍 `f8d6ba7a94181739662c495139458484`，E5 已核），复跑产物另存 `data/slqa174/screen_result_rerun.json`。

## 五、三必答声明

- **数据口径声明**：只读访问 `data/fusiontrader.db`（`file:...?mode=ro&immutable=1`）的 `stock_lhb_seat_history`、`stock_daily`、`trade_calendar`；未写库、未改表、未动 `data/trials_ledger.json`（MD5 `26f508a122be1084b29c74d600fc5660` 复核前后一致）；`data/slqa174/` 仅新增，未删除任何文件；父单 `data/sldev073/screen_result.json` 复跑后已还原原字节。
- **指标来源声明**：全部指标来自本会话亲跑产物 `data/slqa174/`（`E1_calibrate.txt`–`E10_probe.txt`、`screen_result_rerun.json`、`orig_screen_result.json`、`probe_profile.json`、`data/slqa174/recompute_screen.py`、`data/slqa174/check_compliance.py`、`data/slqa174/check_det.py`、`data/slqa174/evidence_matrix.md`），命令与产物见 Evidence Matrix；未引用未复核的二手数值。
- **未成交·未执行记录声明**：本单为只读 R11 复核，不涉及下单/成交/资金执行；无未成交或未执行记录需要声明。

## Evidence Matrix

<!-- evidence_gen:v1 rows=9 fp=0f21e998b0428f5c0bb887822f3e255a -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | data/slqa174/E0_interpreter.txt | 1798849009 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | .venv/bin/python scripts/sldev073_sl4_screen.py calibrate | [E1_calibrate] rc=0，5.2s，首行：[calibrate] SL-DEV-073 · SL-4 席位轴 screen 冻结校验 | data/slqa174/E1_calibrate.txt | 1798849022 | 1213 | 2738863be08f6089103c661a061ea59e |
| E2 | bash data/slqa174/run_screen_restore.sh | [E2_screen] rc=0，177.7s，首行：[screen] SL-DEV-073 · SL-4 席位轴 event-based screen | data/slqa174/E2_screen.txt | 1798849199 | 4817 | da7db3ee042053b2d81ea547416ce313 |
| E3 | .venv/bin/python -m pytest tests/test_sldev073_sl4.py -v | [E3_pytest] rc=0，2.1s，首行：============================= test session starts ============================== | data/slqa174/E3_pytest.txt | 1798849202 | 3815 | 50038a6cbf056e5893a7d290f72c4fa7 |
| E4 | .venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md | [E4_delivery_check] rc=0，0.2s，首行：[evidence_gen] --check 通过：虚拟团队/流转/交付-SL-DEV-073-SL4席位轴screen执行-开发.md 为生成器产物（标记/指纹/摘要格式一致） | data/slqa174/E4_delivery_check.txt | 1798849202 | 321 | 3cead70d65a995b3081000b0866c68b1 |
| E5 | bash data/slqa174/check_md5.sh | [E5_md5] rc=0，0.0s，首行：67306ff918ef28dd737deb46ad299d0d scripts/sldev073_sl4_screen.py | data/slqa174/E5_md5.txt | 1798849202 | 1005 | 36fbc1d08701bb1d18ff4dd73c2bc2d0 |
| E6 | .venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check | [E6_pit_check] rc=0，22.4s，首行：[pit-check] preloading hot seat index ... | data/slqa174/E6_pit.txt | 1798849224 | 270 | 855935bf50f3f0109937df09a7b2b991 |
| E7 | .venv/bin/python data/slqa174/recompute_screen.py | [E7_recompute] rc=0，104.9s，首行：{ | data/slqa174/E7_recompute.txt | 1798849329 | 2579 | e4717a753c5c99dea56d96162a67568d |
| E8 | .venv/bin/python data/slqa174/check_compliance.py | [E8_compliance] rc=0，2.2s，首行：{ | data/slqa174/E8_compliance.txt | 1798849331 | 3765 | 3a33d542a0aae0f6fe3b149e3cc565b7 |
| E9 | .venv/bin/python data/slqa174/check_det.py | [E9_determinism] rc=0，0.1s，首行：orig_timestamp=2027-01-02T07:02:15.247372 | data/slqa174/E9_det.txt | 1798849331 | 275 | 338bee7422d3c768725d3380ccb13466 |
