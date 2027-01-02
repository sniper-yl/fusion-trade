# 复核报告：SL-QA-175 · 独立复核 SL-AR-044（业界因子候选清单与去重排序）· 测试质量

结论：PASS_WITH_CAVEAT——A1–A6 阻塞判据全 PASS、C1–C12 与 R1–R3 全通过、17 项去重抽核与 14 行语义重算全部一致；非阻断观察 4 条（裁定件 F2-3/F8-1 样本底「all 192/204」实为 ≥30 口径、≥50 口径为 172/204；fail-closed 计数 14/13/12/10 四处口径不一致；probe_literature.py 复跑有写副作用；IS 窗仅 26 期）

- 单号：SL-QA-175｜索引 #5115｜父单 SL-AR-044｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：`虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md`（37,498 B / MD5 `c7ac8ef4d04192d34adaf433d648cc90`）、ar 证据目录 `虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/`、outbox `虚拟团队/流转/_queue/outbox/SL-AR-044.1/`
- 独立证据目录：`data/slqa175/`（只增不删；33 个基线文件快照见 `data/slqa175/ar_outbox_baseline.json`）
- 解释器：`.venv/bin/python -V` = Python 3.14.10（E0）

## 一、G-4 冻结指纹与只读基线（E1）

| 文件 | size | MD5 | 结果 |
|---|---:|---|---|
| 裁定-SL-AR-044-…-架构.md | 37498 | `c7ac8ef4d04192d34adaf433d648cc90` | 一致 |
| 预注册-SL2全量过筛冻结-守门人.md | 11432 | `148870790940531266e8f62a6faa498f` | 一致 |
| 预注册-C2-dzjy_inst_net_30d冻结-守门人.md | 11248 | `fd60d7898c51428db8e54665a0d6abbd` | 一致 |
| 预注册-SL4-lhb席位轴冻结-守门人.md | 10471 | `f8e2c316a16ab4d4881376bcbee98987` | 一致 |
| data/trials_ledger.json | 4420 | `a54e73e851c27a8443de14319318d3f8` | 一致，`r6_ledger.trial_cells=731` |

- 领票时快照 ar outbox + ar 证据目录 33 个文件（size/MD5），交付前 E11 复查：`changed=[] missing=[] extra=[]`。
- 证据 E1：`data/slqa175/E1_g4.txt`（783 B / `8b8a9d07028d25b98fadeb8ff07b00be`，ALL_OK=True）。

## 二、阻塞判据 A1–A6

| 判据 | 做法与实测 | 结果 |
|---|---|---|
| A1 复跑 | E1–E11 独立复跑（命令与 ar 相同，输出改写到 `data/slqa175/rerun/`，不碰 outbox 原件），11/11 rc=0 且 stdout 与 ar 证据逐字节一致；`evidence_gen --check 裁定…md` rc=0（E2） | PASS |
| A2 去重 | 抽 17 条（含 Top 8 全部 + fail-closed 4 条 F4-1/F8-3/F5-1/F6-2）独立重算：与 489 个已试 id 精确命中均 0；关键词组库命中与 E9 记录一致；新/近亲标签、锚点、差异写明；无 `已试` 误保留；E9 解析 24 行（E3） | PASS |
| A3 可得性 | 16 张表 79 项只读实测断言（全表行数/去重码数/日期范围 vs 裁定 §三.2；24 项 IS 窗计数 2024-11-01..2026-11-20；LHB as_of=次交易日 372086/372086；dzjy_factor IS 均值 0.5075；stock_industry 4 快照 2026-11-11..12-29 / 5,674 码；stock_unlock 358 日期；share_capital 6,043 change_date；xdxr 71 report_period）全一致；全程 `file:data/fusiontrader.db?mode=ro&immutable=1` + `PRAGMA query_only=ON`（E4） | PASS |
| A4 样本底 | 自写 30 日窗算法（as-of 204 PIT 调仓期，2020+ 84 期；`[rb-29, rb]` 日历日、`included=1` 取 inc、≥50 票计期、中位 `sorted[len//2]`）复算 14 项，14/14 与裁定一致；7 项 fail-closed 的 2020+ inc≥50 期数均 <60（F4-1 8、F5-1 38、F5-2 21、F6-1 0、F6-2 46、F8-2 0、F8-3 10），未被 all 口径掩盖；PIT 对齐核 l4 8/204、sector 204/204、stock_industry 4、disclosure 7 快照（E5） | PASS |
| A5 形式 | 首行 `# 裁定：`；第 9 行行首 `结论：`（PASS_WITH_CAVEAT）；三必答字段字面齐；`## Evidence Matrix` 标记 rows=11 fp=`a326fc8a6e21ad511a69e52894a4e512`、12 行七列（解释器 + E1–E11）、mtime/size/MD5 逐行与实物一致；解释器行版本只写 3.14.10、命令 `.venv/bin/python -V`；hm_map/label_dict 仅作禁用词出现；m=731 与 ≥60 均在文（E6） | PASS |
| A6 合规+重算 | C1–C12 见第三节；原始行重算 14 行（Top 8 + F4-1/F8-3/F6-2/F7-1/F5-1/F2-1）154 项断言全 OK（名称、去重标签、锚点可辨、差异改写、可得性、难度、方向、机理、风险级/理由、可行类、依赖格引用实测数）（E9） | PASS |

## 三、C1–C12 与 R1–R3 合规（E6/E7/E10）

| 项 | 核查 | 结果 |
|---|---|---|
| C1 | 结论行行首 `结论：`、格式合规 | 通过 |
| C2 | 探针只用只读 URI；本单不访问分钟线库 | 通过 |
| C3 | `git diff --cached` 为空，无 staged 条目 | 通过 |
| C4 | trials_ledger MD5 未变、trial_cells=731 | 通过 |
| C5 | 无翻向/降门槛提案；≥60 门槛保留 | 通过 |
| C6 | hm_map/label_dict/alias 仅作禁用判据史期身份出现 | 通过 |
| C7 | 无评分/买卖指令输出（排除否定语境后零命中） | 通过 |
| C8 | fail-closed 集合 10 项（candidates.json 字面）全部如实标出 | 通过 |
| C9 | 无补零/填充（排除「不补零」否定语境后零命中） | 通过 |
| C10 | 分钟线库未被探针引用，裁定声明未访问 | 通过 |
| C11 | 事件锚 as_of/filing_date/plan_announce_date 已声明；R1 禁前视 | 通过 |
| C12 | 交付矩阵 MD5 与实物逐行一致（E6） | 通过 |
| R1 | Crossref 实检 5/5 HTTP 200，DOI 与父记录一致（Bernard-Thomas 10.2307/2491062、Chen et al 10.3386/w24014、block trade 10.2139/ssrn.5256653、limit-down 10.1016/j.irfa.2022.102265、MAX 10.3386/w14804）；父 literature_crossref.txt 20 行 | 记录 |
| R2 | 定向检索非穷尽声明与 SL-AR-040 承接在文 | 记录 |
| R3 | 排序依据（含主观权重）在文；不冻结 m/α | 记录 |

- 证据：E6 `data/slqa175/E6_format_check.txt`（18 OK）、E7 `data/slqa175/E7_compliance.txt`（1828 B）、E8 `data/slqa175/E8_literature_spotcheck.txt`（5 OK）、E10 `data/slqa175/E10_c_r_items.txt`（1012 B）。

## 四、非阻断观察（不影响结论，建议结案入库前/预注册评审时留意）

1. **裁定件 F2-3 / F8-1 可行性格「all 192/204」口径写错（非阻断）**：裁定 §三.2 表 F2-3 行与 F8-1 行写「30 日窗 all **192/204**、inc 126/204，2020+ all 83/84、inc 74/84」，但 192/204 是 ar 证据 E7 中 `>=30` 票的期数，`>=50` 票口径为 **172/204**（E7 原文 `[limit_down_30d] >=30:192/204 >=50:172/204 2020+>=50:83/84 median=171`）。QA 独立复算同为 all 172/204、inc 126/204、2020+ 83/84·74/84、中位 171/66（E5）。`可行（all+inc）` 判定不受影响（2020+ inc 74/84 ≥ 60），仅样本底数字与口径列不一致，建议守门人评审时以 172/204 为准。
2. **fail-closed 计数四处口径不一致（非阻断）**：结论行写「24 项中 14 项 … fail-closed」；§三.2 统计行写「10 项可行 + 1 项事件子集待复算 + 13 项边缘/不可行 fail-closed」；§四 写「不可入 Top（fail-closed）13 项」但只枚举 12 个 id（F4-1/2/3、F5-1/2/3、F6-1/2、F7-3、F8-2/3、F3-2）；candidates.json `feasible_60` 字面 `不可行·fail-closed` 恰为 10 项。精确对账：24 = Top 12（F1-1,F1-3,F2-2,F2-3,F3-3,F3-1,F1-2,F8-1,F2-1,F6-3,F7-1,F7-2）+ 不入 Top 12（10 项 fail-closed + F3-2 去重风险高 + F7-3 近亲高）；candidates.json 标「可行」14 项。建议后续引用时统一为「10 项 fail-closed、12 项不入 Top（含 2 项可行但风险高）、14 项可行」，避免把 12 写成 13、把 12 写成 14。
3. **probe_literature.py 复跑有写副作用（非阻断）**：该脚本会就地写 `literature_crossref.json` 到 ar 证据目录；QA 未原样复跑，而是自写检索脚本 E8 并把结果写到 `data/slqa175/literature_spotcheck.json`，ar 证据 33 个文件基线前后零变化。
4. **IS 窗期数事实**：IS 窗 2024-11-01..2026-11-20 内 PIT 调仓期仅 26 期，「IS 窗内 ≥60」不成立（裁定 §〇.2 已明示）；评估日历以 2020+ 84 期为准，与裁定一致。

## 五、三必答声明

- **数据口径声明**：只读访问 `data/fusiontrader.db`（只读 URI `file:...?mode=ro&immutable=1`，`PRAGMA query_only=ON`），不写任何表、不改任何文件、不改 trials_ledger；分钟线库未访问。样本底口径 = `universe_snapshot_pit` 204 期（2010-01-29..2026-11-20，2020+ 84 期），30 日 as-of 窗 `[rb-29, rb]` 日历日、`included=1` 取 inc、≥50 票计期。
- **指标来源声明**：全部指标来自裁定件 §三.2/§四/§五 与其 Evidence Matrix E1–E11，经 QA 独立复跑（逐字节一致）与独立重算（E3/E4/E5/E9）核对；m=731、α_Bonf=6.83994528e-05 取自 trials_ledger 与裁定件，未改动。
- **未成交·未执行记录声明**：本复核为纯只读文档复核，无回测、无下单、无成交、无执行记录；不产出评分/买卖指令。

## 六、边界自查与红线

- 未改代码、未改 `data/trials_ledger.json`、未改 outbox 与 ar 证据原件（33 文件 E11 复查零变化）；未 `git add`/commit；无 SQL 写语句；未触碰在办任务库副本。
- QA 产物全部落在 `data/slqa175/`（只增不删）与本报告（+ outbox 同副本）。
- R1 禁前视、R2 只读 URI、R3 复权口径未涉及、R6 m=731 未动、R7 无 git add ./-A、R11 独立复核已执行。

## Evidence Matrix

<!-- evidence_gen:v1 rows=11 fp=811486afc0a18db5575adbe2a21b2e55 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | bash data/slqa175/e1_g4.sh | [E1_g4] rc=0，0.1s，首行：OK 虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md size=37498 md5=c7ac8ef4d04192d34adaf433d648cc90 | data/slqa175/E1_g4.txt | 1798883327 | 783 | 8b8a9d07028d25b98fadeb8ff07b00be |
| E2 | .venv/bin/python data/slqa175/e2_rerun_compare.py | [E2_rerun_compare] rc=0，0.3s，首行：OK E1: ar_rc=0 qa_rc=0 bytes_identical=True md5=e7b5af17318853f8de8047fa7d836412 | data/slqa175/E2_rerun_compare.txt | 1798883328 | 1265 | cd6eeed98b322edf2bc597be7194e9b4 |
| E3 | .venv/bin/python data/slqa175/e3_dedup_spot.py | [E3_dedup_spot] rc=0，1.1s，首行：spot_candidates=17 top8=8 failclosed_in_spot=['F4-1', 'F8-3', 'F5-1', 'F6-2'] | data/slqa175/E3_dedup_spot.txt | 1798883329 | 3059 | 2dd3046f49fee1037f279d6256e591db |
| E4 | .venv/bin/python data/slqa175/e4_tables_measure.py | [E4_tables_measure] rc=0，38.1s，首行：== A3.1 full-table rows / code_distinct / date range vs ruling == | data/slqa175/E4_tables_measure.txt | 1798883367 | 5982 | e07d18f167cac46e469c985b4769d9ca |
| E5 | .venv/bin/python data/slqa175/e5_window_recompute.py | [E5_window_recompute] rc=0，11.7s，首行：PIT dates=204 [2010-01-29..2026-11-20] 2020+=84 | data/slqa175/E5_window_recompute.txt | 1798883378 | 6519 | 62fcc141d4282326d6692d025d4e7fc4 |
| E6 | .venv/bin/python data/slqa175/e6_format_check.py | [E6_format_check] rc=0，0.1s，首行：OK first line is '# 裁定：' # 裁定：SL-AR-044 · 业界因子候选清单与去重排序 · 架构 | data/slqa175/E6_format_check.txt | 1798883379 | 1047 | 773f004badbdf6245d8dc0c324cb93ca |
| E7 | .venv/bin/python data/slqa175/e7_compliance.py | [E7_compliance] rc=0，0.2s，首行：OK ledger md5 unchanged a54e73e851c27a8443de14319318d3f8 | data/slqa175/E7_compliance.txt | 1798883379 | 1828 | 30b200e55c8cb73252a68b8b976e13d3 |
| E8 | .venv/bin/python data/slqa175/e8_literature.py | [E8_literature_spotcheck] rc=0，15.0s，首行：== R1 live Crossref spot-check (output redirected to data/slqa175) == | data/slqa175/E8_literature_spotcheck.txt | 1798883394 | 956 | a49a307a1420a6dac14c2735e2afb117 |
| E9 | .venv/bin/python data/slqa175/e9_row_recompute.py | [E9_row_recompute] rc=0，0.1s，首行：rows picked=14 (>=8 required) | data/slqa175/E9_row_recompute.txt | 1798883394 | 9175 | abc3d13f04737aeae8a610fbf31b8005 |
| E10 | .venv/bin/python data/slqa175/e10_c_r_items.py | [E10_c_r_items] rc=0，0.1s，首行：OK C3 no staged entries (git diff --cached empty) | data/slqa175/E10_c_r_items.txt | 1798883394 | 1012 | 2d250c85c105c0eeac5a1108b9d3051f |
| E11 | .venv/bin/python data/slqa175/e11_baseline_recheck.py | [E11_baseline_recheck] rc=0，0.1s，首行：baseline_files=33 changed=[] missing=[] extra=[] | data/slqa175/E11_baseline_recheck.txt | 1798883394 | 238 | 753c3e26fd41f75a308b2d76f9f7fb35 |
| 解释器 | .venv/bin/python -V | 3.14.10 | data/slqa175/E0_interpreter.txt | 1798883698 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
