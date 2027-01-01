# 复核报告：SL-QA-173 · 独立复核 SL-DE-156（SL-4 席位轴构造）· 测试质量

结论：PASS_WITH_CAVEAT——A1–A6 阻塞判据全 PASS、C1–C12 合规全通过、原始行重算 24/24 一致；非阻断观察 3 条（只读 URI 未带 `immutable=1`、probe 复跑覆写 `data/slde156/` 但 MD5 与复跑前一致、hot seat 预载查询无日期范围但走索引），不影响放行。

- 单号：SL-QA-173｜索引 #5112｜台账回合 SL-510｜父单 SL-DE-156（#5110）｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：`src/factors/sl4_lhb_seat.py`（6,211 B）、`scripts/slde156_lhb_seat_probe.py`（18,035 B）、`tests/test_slde156_lhb_seat.py`（12,640 B）、交付件 `虚拟团队/流转/交付-SL-DE-156-SL4席位轴构造-数据工程.md`（6,821 B）
- 基线：`master@cb1697e2f2646ce9c1809744ab3c02152b6ca4ea`（`git cat-file -t` = commit；3 文件在工作区仍为未跟踪态 `??`，入库归守门人）
- 解释器：`.venv/bin/python -V` = Python 3.14.10（E0）
- 复核方式：纯只读复跑（A1–A6）+ 从 `stock_lhb_seat_history` 原始行独立重算 F + C1–C12 机械核查；独立证据落 `data/slqa173/`（只增不删），未改代码、未写库、未动 `data/trials_ledger.json`。

## 一、冻结参数与 G-4 指纹核验（E1）

派单 §〇 G-4 列 7 件指纹逐件核对，MD5 与字节数**全部一致**：

| 件 | 字节 | MD5 | 一致 |
|---|---|---|---|
| 预注册 `预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 | `f8e2c316a16ab4d4881376bcbee98987` | 是 |
| 名册 `附件-SL4-lhb席位轴预注册名册-守门人.json` | 2,000 | `566d9c56c7a208e0d32cf23b9715b2ea` | 是 |
| `data/trials_ledger.json` | 3,780 | `26f508a122be1084b29c74d600fc5660` | 是 |
| 交付 `交付-SL-DE-156-SL4席位轴构造-数据工程.md` | 6,821 | `d0e973b8b8f1378ebcdbcbcbc225993a` | 是 |
| `src/factors/sl4_lhb_seat.py` | 6,211 | `2119abf89c126f1254103e3f14c4e8b2` | 是 |
| `scripts/slde156_lhb_seat_probe.py` | 18,035 | `ba68616698d05ccd3b886864289230a2` | 是 |
| `tests/test_slde156_lhb_seat.py` | 12,640 | `2af168779b08c2b37b18450e52c2dc0d` | 是 |

冻结值核对：名册 `totals` 为 `m_batch=2 / m_cum=729 / m=731 / alpha_bonf=6.839945280437756e-05 / m_prime_ex84=647 / alpha_sensitivity_ex84=7.727975270479135e-05`，与派单 §二一致；台账 `r6_ledger.trial_cells=729` 复核前后未变（E8 `C4_ledger_md5`、`C4_trial_cells`）。

## 二、A1–A6 阻塞判据（逐项）

| 项 | 判据 | 实测 | 判定 |
|---|---|---|---|
| A1 | calibrate rc=0、11/11 PASS；pytest 17/17 | E2：`[calibrate] 11/11 PASS, 0 FAIL`；`17 passed in 0.13s`；rc=0 | PASS |
| A2 | pit-check `as_of_mismatch=0`（≥500 抽样） | E5：`checked=500 mismatches=0 pit_pass=True`，rc=0；`qa_pit_check.json` 50 条抽样示例 trailing `2024-05-07~2024-10-31`（均 < e） | PASS |
| A3 | 代码审计无生产库写语句；`sldev069_panel_screen.py sl1-regression` rc=0、`all_match=true` | E8：`C2_write_lines_in_probe` 全部落在 `cmd_calibrate` 的 `:memory:` 夹具段内（`C2_writes_all_in_memory_fixture=true`），构造器 `C2_factor_write_hits=[]`，测试写语句仅在 `:memory:` 夹具；E3：sl1-regression rc=0、`"all_match": true` | PASS |
| A4 | probe 两格有效事件 10437/17318 ≥60、F 范围合法 | E4（374.7s）：`lhb_inst_net_ratio: 10437 valid events (≥60: PASS)`、`lhb_hotseat_follow: 17318 valid events (≥60: PASS)`；profile：inst F∈[−0.9047579401591244, 0.6269944816209551] 含于 [−1,1]，hotseat F∈[8.819287903815672e-05, 1.0] 含于 [0,1]，`min_events_pass=true` 两格，事件日 499/499 | PASS |
| A5 | `evidence_gen --check` 交付件 rc=0；第二次 calibrate 归一化 MD5 一致 | 交付件 `--check` 通过（`[evidence_gen] --check 通过：…为生成器产物（标记/指纹/摘要格式一致）`，rc=0）；E7：`run1_normalized_md5=run2_normalized_md5=7e1fcf8d43dca5f9fd7ca9876a75bf24`、`identical=True` | PASS |
| A6 | ≥10 原始行重算 F 一致 + C1–C12 合规 | E6：inst 12 条 + hotseat 12 条（按 `(e, code)` 等距抽样）`recomp_f == probe_f`（容差 1e-12），`mismatch=0`；E8：`ALL_OK=True`，C1–C12 逐项见 §三 | PASS |

补充核对：`pit_check.json` summary `{checked: 500, as_of_mismatch: 0, pit_pass: True}`；`probe` 事件文件与复跑前 dev 产物 `probe_profile.json` / `probe_lhb_*_events.json` 逐件 MD5 一致（确定性，见 §四-2）。

## 三、C1–C12 合规（E8）

| 项 | 要求 | 实测 | 判定 |
|---|---|---|---|
| C1 | 交付件行首 `结论：` | 交付件含行首 `结论：PASS——…`（`C1_delivery_conclusion_line=true`） | 通过 |
| C2 | 只读 URI | probe `_connect()` = `file:{DB_PATH}?mode=ro` + `PRAGMA query_only=1`（`C2_ro_uri=true`、`C2_query_only=true`）；`C2_ro_immutable=false` 见 §四-1 | 通过（附注） |
| C3 | 禁 `git add .`/`-A` | 3 文件 `??` 未跟踪、staged 列表空（`C3_staged=[]`）；无批量入库痕迹 | 通过 |
| C4 | m=731 / α 不变 | 台账 MD5 `26f508a122be1084b29c74d600fc5660`、size 3,780、`trial_cells=729`；预注册含 729/731/α 全精度/647/α' 全精度（`C4_*` 全 true） | 通过 |
| C5 | 方向 positive 不翻向 | 名册两格 `direction="positive"`、`flip_allowed=false`；构造器 `FLIP_ALLOWED = False` | 通过 |
| C6 | `seat_uid` 沿 AR-041 | `C6_uid_mismatch=0`（非空 `seat_uid = 'S'+OPERATEDEPT_CODE` 全表 0 例外）；`C6_null_rows=8484`（伪码行保留 NULL）；`C6_inst_not_S0=0`（institution 行全 `S0`） | 通过 |
| C7 | `hm_map` 不进主判 | 构造器与 probe 中 `hm_map|label_dict|alias` 出现 0 次（`C7_*_in_factor/probe=0`）；源表仅 `stock_lhb_seat_history` + `trade_calendar` | 通过 |
| C8 | 样本底不降门槛 | `MIN_EVENTS=60`、`HOT_SEAT_LOOKBACK=120`、`HOT_SEAT_MIN_NET_BUY=3`，与预注册/派单一致 | 通过 |
| C9 | 无事件不补零 | 构造器 `return None` 4 处；名册 `zero_fill=false`；calibrate 两条「无事件→None不补零」PASS | 通过 |
| C10 | 禁姓名哈希 | 构造器+probe `hashlib|md5|sha1|sha256|hash(` 0 命中（`C10_hash_hits=0`） | 通过 |
| C11 | trailing 只用 `trade_date<e` 行 | 构造器 `bisect_left(trading_days, e)` 后取 `idx-1`；E6 重算 12 条 hot 事件窗口末端全部 `< e`（`C11_trailing_end_lt_e_violations=0`） | 通过 |
| C12 | 交付件 Evidence Matrix MD5 与实物一致 | 交付矩阵 7 行（解释器+E1–E6）产物路径均在 `outbox/SL-DE-156.1/evidence/`，逐行 MD5/size 复核一致（`C12_all_match=true`） | 通过 |

## 四、发现与非阻断观察

1. **只读 URI 未带 `immutable=1`（非阻塞）**：预注册 §六.3 写只读 URI `file:...?mode=ro&immutable=1`，probe `_connect()` 实际为 `file:{DB_PATH}?mode=ro` + `PRAGMA query_only=1`（`C2_ro_immutable=false`）。`mode=ro` 已保证只读、`query_only=1` 再兜底，本次复核期间亦无写库；`immutable=1` 仅声明「假定文件不变」，缺失不影响只读性，判 C2 通过，建议后续脚本统一口径。
2. **probe 复跑写回 `data/slde156/`（非阻塞）**：脚本 `OUT_DIR` 硬编码 `data/slde156`，本次 QA 复跑覆盖了该目录 3 个 probe 产物；复跑前已把原 4 个 JSON 备份到 `data/slqa173/orig_slde156/`，复跑后逐件 MD5 与备份完全一致（`probe_profile.json` `61463d4784de64ca76aeb435341235c0`、inst `c697319284492aa4e3821142cbdc5a93`、hot `a2380bb351662f56795757b766b5faa4`、pit `03daaa3e8926eff7da9c395bece7fd4f`），内容无漂移。
3. **hot seat 预载查询无日期范围（非阻塞）**：`_preload_hot_seat_index` 用 `WHERE seat_uid IS NOT NULL AND seat_uid <> 'S0' AND net_amt > 0 GROUP BY trade_date, seat_uid`（无日期范围，但走 `idx_lhb_seat_hist_uid_date` 索引、非分钟线库全表扫），probe 整跑 374.7s 可接受；单事件查询走 `idx_lhb_seat_hist_code_date`。
4. **交付件/代码 3 文件仍为未跟踪态**：`src/factors/sl4_lhb_seat.py`、`scripts/slde156_lhb_seat_probe.py`、`tests/test_slde156_lhb_seat.py` 在当前 HEAD（ea50ba60）下仍为未跟踪状态（`??`），属守门人结案入库范围（本复核只读不代入库）。

## 五、三必答声明

- **数据口径声明**：只读访问 `data/fusiontrader.db`（`file:...?mode=ro` + `PRAGMA query_only=1`）的 `stock_lhb_seat_history`、`trade_calendar`；未写库、未改表、未动 `data/trials_ledger.json`（MD5 `26f508a122be1084b29c74d600fc5660` 复核前后一致）；`data/slqa173/` 仅新增，未删除任何文件。
- **指标来源声明**：全部指标来自本会话亲跑产物 `data/slqa173/`（`E1_g4.txt`、`E2_calibrate_pytest.txt`、`E3_sl1.txt`、`E4_probe.txt`、`E5_pit.txt`、`E6_recompute_F.txt`、`E7_determinism.txt`、`E8_compliance.txt`、`E0_interpreter.txt`、`qa_probe_*.json`、`qa_pit_check.json`、`data/slqa173/recompute_F.py`、`data/slqa173/check_det.py`、`data/slqa173/check_compliance.py`、`evidence_matrix.md`），命令与产物见 Evidence Matrix；未引用未复核的二手数值。
- **未成交·未执行记录声明**：本单为只读 R11 复核，不涉及下单/成交/资金执行；无未成交或未执行记录需要声明。

## Evidence Matrix

<!-- evidence_gen:v1 rows=8 fp=ecc5a84d492008a4c3bddea5e0375b9c -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | data/slqa173/E0_interpreter.txt | 1798839099 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
| E1 | bash data/slqa173/check_g4.sh | [E1_g4_fingerprints] rc=0，0.1s，首行：f8e2c316a16ab4d4881376bcbee98987 10471 虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md | data/slqa173/E1_g4.txt | 1798839103 | 796 | eebcbf3895320c717ab74badf9db8af4 |
| E2 | .venv/bin/python scripts/slde156_lhb_seat_probe.py calibrate && .venv/bin/python -m pytest tests/test_slde156_lhb_seat.py -q | [E2_calibrate_pytest] rc=0，1.1s，首行：[PASS] 端点·不上榜→None | data/slqa173/E2_calibrate_pytest.txt | 1798839104 | 848 | ab924f4abed222b12251aedadba4944f |
| E3 | .venv/bin/python scripts/sldev069_panel_screen.py sl1-regression | [E3_sl1_regression] rc=0，2.3s，首行：{ | data/slqa173/E3_sl1.txt | 1798839107 | 1855 | d44cb591bb6b256f3d408ede4b724eb3 |
| E4 | .venv/bin/python scripts/task_singleton.py run --tid SL-QA-173 -- .venv/bin/python scripts/slde156_lhb_seat_probe.py probe | [E4_probe] rc=0，374.7s，首行：[probe] trading days: 620 (DATA_START=2024-05-01) | data/slqa173/E4_probe.txt | 1798839481 | 903 | e5b9f4a20cb14e9096cddcc378ec5195 |
| E5 | .venv/bin/python scripts/slde156_lhb_seat_probe.py pit-check | [E5_pit_check] rc=0，18.2s，首行：[pit-check] preloading hot seat index ... | data/slqa173/E5_pit.txt | 1798839500 | 270 | 855935bf50f3f0109937df09a7b2b991 |
| E6 | .venv/bin/python data/slqa173/recompute_F.py | [E6_recompute_F] rc=0，8.4s，首行：{ | data/slqa173/E6_recompute_F.txt | 1798839508 | 4359 | ca2020c2397ece3e5f2a26356d241b4c |
| E7 | .venv/bin/python data/slqa173/check_det.py | [E7_determinism] rc=0，0.4s，首行：run1_normalized_md5=7e1fcf8d43dca5f9fd7ca9876a75bf24 | data/slqa173/E7_determinism.txt | 1798839508 | 201 | b750193e3c1c31b0ebde8bde062b7d04 |
| E8 | .venv/bin/python data/slqa173/check_compliance.py | [E8_compliance] rc=0，2.2s，首行：{ | data/slqa173/E8_compliance.txt | 1798839511 | 2820 | 94d65b9d042fb23868782f05fbe409f6 |
