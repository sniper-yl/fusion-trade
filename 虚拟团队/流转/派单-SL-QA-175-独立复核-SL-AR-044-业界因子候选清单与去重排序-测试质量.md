---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_dzjy_detail, stock_dzjy_factor, stock_l4_fund_flow_eastmoney, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, board_history, concept_membership, sector_heat_calendar, announcement_raw, stock_disclosure_schedule, daily_market_cap, share_capital, stock_consensus_eps, stock_gdhq_change, stock_gdhq_factor, stock_limit_up, stock_zhaaban, stock_xdxr_event, stock_unlock, stock_st_period, stock_yjyg_report, stock_yjkb_report, stock_industry, factor_validation_results, custom_factor_registry]
  external_source: ""
  workspace_paths: []
  parallel_ok: false
---

# 派单：SL-QA-175 · R11 独立复核 SL-AR-044（业界因子候选清单与去重排序）

> **单号**：SL-QA-175　**索引**：#5115　**台账回合**：SL-515
> **派发角色**：策略线守门人　**承接角色**：测试/质量（QA）
> **任务性质**：R11 独立复核（**只读复跑 + 去重抽核 + 可得性抽测 + C1–C12 合规核查**；不改代码、不写库、不占 dev 通道）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-515，2027-01-02）**
> **父单**：SL-AR-044（#5114，业界因子候选清单与去重排序 · 架构，粗评 PASS）
>
> **批准链**：用户 2027-01-02 微信交办（SL-NEXT-FACTOR-CANDIDATES）；前置已结案：无
> **父单派单**：`虚拟团队/流转/派单-SL-AR-044-业界因子候选清单与去重排序-架构.md`

---

## 〇、G-4 冻结指纹（执行前逐行核对，5 行）

| # | 文件 | 大小 | MD5 |
|---|---|---|---|
| G-4-1 | `虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | 37,498 | `c7ac8ef4d04192d34adaf433d648cc90` |
| G-4-2 | `虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md` | 11,432 | `148870790940531266e8f62a6faa498f` |
| G-4-3 | `虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md` | 11,248 | `fd60d7898c51428db8e54665a0d6abbd` |
| G-4-4 | `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10,471 | `f8e2c316a16ab4d4881376bcbee98987` |
| G-4-5 | `data/trials_ledger.json`（trial_cells=731，**本单不得改**） | 4,420 | `a54e73e851c27a8443de14319318d3f8` |

## 一、任务范围

R11 独立复核 SL-AR-044：**只读复跑 + 去重抽核 + 可得性/样本底抽测 + C1–C12 合规**。独立工作目录/证据（`data/slqa175/` 或 `_evidence/` 自建子目录），不改代码、不写库、不占 dev 通道。

**父单交付物**（受理已验 MD5）：

| 文件 | 大小 | MD5 | 说明 |
|---|---|---|---|
| `虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | 37,498 | `c7ac8ef4d04192d34adaf433d648cc90` | 裁定件（结论 PASS_WITH_CAVEAT） |
| `虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/` | — | — | ar 证据目录（probe 脚本 + evidence/E1–E11） |
| `虚拟团队/流转/_queue/outbox/SL-AR-044.1/` | — | — | outbox 原件（勿改） |

**裁定件结果概述**（粗评已验）：8 家族 × 3 构造 = 24 项；去重精确命中已试 0（E9 可复算）；10 项可行 + 1 项事件子集待复算 + 13 项 fail-closed；Top 8 建议切片（F1-1/F1-3/F2-2/F2-3/F3-3/F3-1/F1-2/F8-1）；m=731 / α 不动、不冻结。

## 二、复核要点（对照父单派单 §三 A1–A6）

- A1 家族覆盖与四要素；A2 去重可复算（E9 + 抽 ≥10 条）；A3 可得性实测与排序；A4 样本可行性 fail-closed 双口径；A5 证据链与三必答；A6 红线（零写库/零改码/零回测/不改 trials_ledger）。

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1（阻塞）**：E1–E11 独立复跑
  - 父单验收命令 E1–E11 全部 rc=0，stdout 实质与 ar 证据逐字节一致（允许 evidence_gen 包裹尾行 `--- stderr ---` 差异）
  - `.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` rc=0
- **A2（阻塞）**：去重抽核 ≥10 条
  - 独立复跑 `_evidence/SL-514-SL-AR-044-候选清单/dedup_audit.py` 输出实质一致（baseline tried factor_ids=489、精确命中已试=0）
  - 从 24 项候选抽 ≥10 条（至少含全部 Top 8 与 2 条 fail-closed 项）逐条核「新/近亲/已试」判定与近亲锚点写明情况；`已试` 误保留即 FAIL
- **A3（阻塞）**：数据可得性抽测
  - 抽 ≥5 张表（建议 stock_lhb_seat_history / stock_dzjy_detail / stock_tradability / stock_daily / sector_heat_calendar）只读实测行数/日期区间/覆盖股票数，与裁定件 §三.2 表一致
  - 全程只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`；分钟线库禁全表扫（本单不访问）
- **A4（阻塞）**：样本底双口径抽核
  - 抽 ≥5 项复算「30 日窗 all/inc ≥50 票期数（全期 204 / 2020+ 84）」与裁定件一致
  - 抽核 13 项 fail-closed 判定中 ≥5 项（如 F4-1 PIT 8/204、F5-1 2020+ inc 38/84、F8-3 13/10），判定不得被 all 口径掩盖
- **A5（阻塞）**：交付形式
  - 首行 `# 裁定：`、行首 `结论：`（加粗允许）；三必答字面含 `数据口径声明`/`指标来源声明`/`未成交·未执行记录声明`
  - `## Evidence Matrix` 七列含 `解释器` 行（版本只写 3.14.10）；E1–E11 mtime/size/MD5 与实物一致
- **A6（阻塞）**：C1–C12 合规 + 原始行重算
  - C1 结论行格式、C2 只读 URI、C3 禁 git add ./-A、C4 冻结 m=731/α 未改（`md5sum data/trials_ledger.json` = `a54e73e851c27a8443de14319318d3f8`）、C5 无翻向/降门槛、C6 hm_map/label_dict/alias 禁判史期身份、C7 无评分/买卖指令输出、C8 样本底 fail-closed 不凑数、C9 无补零、C10 分钟线库零访问、C11 事件锚 PIT（as_of/filing_date/plan_announce_date）、C12 evidence MD5 与实物一致
  - 原始行重算：候选主表 24 行中抽 ≥8 行逐列重算一致

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：文献出处抽核：Crossref DOI 抽 ≥3 条实检（HTTP 200 + 题名一致）；「未查证·待核」项如实记录
- **R2（非阻塞）**：定向检索非穷尽声明与 AR-040 承接完整性记录
- **R3（非阻塞）**：Top 12 排序主观权重（⑤机理匹配度）记录；不冻结任何 m/α

### 结论分级

- **PASS**：A1–A6 全 PASS → 复核报告结论 `PASS`
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项
- **FAIL**：任一 A 项不成立；fail-closed

## 四、交付物

| 交付物 | 路径 |
|---|---|
| 复核报告 | `虚拟团队/流转/复核报告-SL-QA-175-独立复核-SL-AR-044-业界因子候选清单与去重排序-测试质量.md` |
| 证据 | `data/slqa175/`（独立复跑输出；只增不删） |

## 五、红线摘要

R1 禁前视；R2 只读生产库（只读 URI）；R3 复权口径唯一；R6 禁改冻结口径/m/门槛（本单 m=731 不动）；R7 禁 git add ./-A；R11 独立复核。**不改 `data/trials_ledger.json`；不改 outbox 与 ar 证据原件**。

## 六、验收命令清单

| 编号 | 命令 | 期望 |
|---|---|---|
| E1 | `.venv/bin/python -V` | rc=0，3.14.10 |
| E2 | `md5sum data/trials_ledger.json` | `a54e73e851c27a8443de14319318d3f8` |
| E3 | `.venv/bin/python 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/dedup_audit.py` | rc=0，baseline tried=489、精确命中=0 |
| E4 | `.venv/bin/python -u 虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/probe_availability.py` | rc=0，与裁定件 §三.2 一致 |
| E5 | `.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | rc=0 |

---

*派单：策略线守门人 · 2027-01-02 · SL-515 · R11 独立复核 SL-AR-044*
