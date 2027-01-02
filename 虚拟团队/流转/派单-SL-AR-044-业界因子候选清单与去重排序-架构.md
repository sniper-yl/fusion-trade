---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_lhb_hm_map, stock_lhb_seat_label_dict, stock_lhb_seat_alias, stock_dzjy_detail, stock_dzjy_factor, stock_l4_fund_flow_eastmoney, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, board_history, concept_membership, sector_heat_calendar, announcement_raw, stock_disclosure_schedule, daily_market_cap, share_capital, stock_consensus_eps, stock_gdhq_change, stock_gdhq_factor, factor_validation_results, custom_factor_registry]
  external_source: ""
  workspace_paths: []
  parallel_ok: true
---

# 派单：SL-AR-044 · 业界因子候选清单与去重排序 · 架构

> **单号**：SL-AR-044　**索引**：#5114　**台账回合**：SL-514
> **派发角色**：策略线守门人　**承接角色**：架构（SL-AR-* 段，票 role=ar / stage=check）
> **任务性质**：只读调研 / 文档单（**只出裁定件**：零写库、零改码、零回测/OOS、不消耗试验格、不改 `data/trials_ledger.json`）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-514，2027-01-02）**
> **批准链**：用户 2027-01-02 微信交办（借鉴业界成熟因子通用方案、不拘一格尽快找到可用因子，剩下按顾问意见）；登记表 `config/approved_next_steps.json` 条目 `SL-NEXT-FACTOR-CANDIDATES`；前置已结案：无
> **R11**：适用（去重正确性与数据可得性事实直接决定下一批预注册冻结，派单人另取号派发 QA 只读复核）
> **时长预算（墙钟）**：4 小时　**失败升级**：同单实质打回 2 次 → 暂停重投，先旗舰预审诊断（`scripts/flagship_prereview.py`）
> **澄清通道**：执行遇含糊/口径冲突先问常驻守门人并等答复（答复落补充件/台账）；默认 2 小时无答复按保守口径先行（不写库、不扩范围、可回滚），交付件标注「澄清未答·保守口径」，验收时派单人追认或打回（05 §十五.5）

## 📋 派单前置状态核实表（立单时填写）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 白名单检查 | `grep SL-AR-044 虚拟团队/白名单.md` | 否（常规单） | 守门人 2027-01-02 |
| 读索引实行 | `grep -n "SL-AR-044" 虚拟团队/流转/00-任务闭环索引.md` | 无同主题在办单（#5114 本回合新立） | 守门人 2027-01-02 |
| 读台账最新回合 | `tail -3 虚拟团队/05-台账.md` | 末回合 SL-513（SL-QA-174/SL-DEV-073 结案） | 守门人 2027-01-02 |
| 读交付件 mtime | 新单无交付件 | — | 守门人 2027-01-02 |
| hm_map 专项 | `grep SL-AR-044 registry notes` | 不涉及 | 守门人 2027-01-02 |

## 〇、G-4 冻结指纹（执行前逐行核对，不符即停手报守门人）

| 文件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/预注册-SL2全量过筛冻结-守门人.md` | 11432 | 1798770496 | `148870790940531266e8f62a6faa498f` |
| `虚拟团队/流转/预注册-C2-dzjy_inst_net_30d冻结-守门人.md` | 11248 | 1798819599 | `fd60d7898c51428db8e54665a0d6abbd` |
| `虚拟团队/流转/预注册-SL4-lhb席位轴冻结-守门人.md` | 10471 | 1798834098 | `f8e2c316a16ab4d4881376bcbee98987` |
| `data/trials_ledger.json` | 4420 | 1798850546 | `a54e73e851c27a8443de14319318d3f8` |

## 一、背景与已发生事实（守门人实测，直接采信；可抽查复核）

1. **用户交办（2027-01-02 微信）**：借鉴业界成熟因子通用方案、不拘一格尽快找到可用因子，剩下按顾问意见。本单是「候选清单与去重排序」第一步，**不预注册、不跑 screen**。
2. **已试现状 `m = 731`**（`data/trials_ledger.json` `r6_ledger.trial_cells`，本回合核 md5 `a54e73e851c27a8443de14319318d3f8`）：
   - 170 基线（`m_cum=170`，SL-DE-153 C3 选项 A 写死）；
   - 473（批次 `SL2-IS-FULL-01`，SL-DEV-070 段 3 全量过筛，passed 0 / rejected 473，含不可计算 7 格）；
   - 84（SL-DEV-062 组合层历史补计，与 C-1 同批：SL-DEV-071 批次 `SL2-C1-01` m_batch=85，其中 84 补计 + 1 格 C-1）；
   - 1（`SL2-C2-01`，SL-DEV-072，`dzjy_inst_net_30d` 1 格，0/1）；
   - 2（`SL2-SL4-01`，SL-DEV-073，`lhb_inst_net_ratio` + `lhb_hotseat_follow`，0/2）。
   - **全部批次结果均为未过门槛**（无因子通过 Bonferroni 门槛，如实报告、未降门槛、未翻向）。
3. **已试格清单来源**：`预注册-SL2全量过筛冻结-守门人.md`（473 格全量因子名/定义清单）+ `预注册-C2-dzjy_inst_net_30d冻结-守门人.md` + `预注册-SL4-lhb席位轴冻结-守门人.md`（2 格定义）；`交付-SL-AR-040-路线A_PIT候选审计与路线B_业界信号检索预注册规格-架构.md` 已有一次业界信号检索与预注册规格（**必须承接、不得重做或漏读**）；`交付-SL-AR-041-龙虎榜席位历史回补口径裁定-架构.md`（seat_uid / seat_type / 伪码 NULL / 机构专用 S0 / 游资走标签层 / as_of=次一交易日）仍有效。
4. **主库 `data/fusiontrader.db`（73 表）实测可得的数据域**（只读 URI 实测，供排序参考；逐表行数/日期区间/股票覆盖由本单实测后写入交付件）：龙虎榜席位史 `stock_lhb_seat_history`（约 256 万行 / 2005-01-19–2026-12-25 / 5,490 票）、`stock_lhb_hm_map`、`stock_lhb_seat_label_dict`、`stock_lhb_seat_alias`、大宗 `stock_dzjy_detail` / `stock_dzjy_factor`、资金流 `stock_l4_fund_flow_eastmoney`、日线 `stock_daily`、可交易性 `stock_tradability`、PIT 池 `universe_snapshot_pit` / `universe_tradable_pit`、`stock_st_history`、`trade_calendar`、连板 `board_history` / `board_calendar`、概念 `concept_membership` / `concept_block`、板块热度 `sector_heat_calendar`、公告 `announcement_raw`、预约披露 `stock_disclosure_schedule`、市值 `daily_market_cap`、股本 `share_capital`、一致预期 `stock_consensus_eps`、股东户数 `stock_gdhq_change` / `stock_gdhq_factor`、行业 `industry_tree` / `stock_industry` 等。
5. **分钟线库 `data/store_str_minute_history.db`（约 82G）**：禁全表扫 / `count(*)` / `integrity_check`，只准只读 URI `file:...?mode=ro&immutable=1` 按日期范围查；本单**默认不查**，如确需只能按日期范围取样并在交付件写明查询边界。

## 二、任务范围（只调研 + 实测 + 排序；零写库、零改码、零回测）

1. **业界因子家族梳理**：覆盖量价、资金流、龙虎榜席位、连板梯队、涨跌停微观结构、大宗交易、融资融券、北向、业绩预告/公告事件、股东户数/解禁、概念板块热度、隔夜跳空/波动率、财务质量等主流成熟家族；每家族给出学界/业界通行构造（至少 3 条），外部检索须给出处与检索日期（05 §九）。
2. **与已试 m=731 逐项去重**：对每条候选判定 `去重结论 = 新 / 近亲 / 已试`；`已试` 不得作为候选保留；`近亲` 必须写明与已试格的差异（窗口/构造/方向/样本），并提示过拟合风险；**禁止以改名、改窗、翻向把已试因子重新包装为「新」**。给出可复算的核对方法（如对 473 格清单做关键字/表名/构造映射），供 QA 抽查复算。
3. **数据可得性实测**：每条候选标 `可得性 = 已有 / 需补 / 缺`，附只读实测证据（表行数、日期区间、覆盖股票数、字段名）；`需补` 写明补什么、谁补（数据工程另单）；`缺` 写明缺口。
4. **排序**：按数据可得性（本项目自攒：龙虎榜席位史、连板、资金流、涨跌停、大宗优先）与构造难度排序，输出候选排序表（建议 ≥10 项，Top ≥8 供下一批 ≤8 格预注册参考），每条标 `构造难度 = 低 / 中 / 高`。
5. **每项必含四要素**：①数据依赖（表.字段）；②预期信号逻辑（方向 + 经济机理）；③过拟合风险（高/中/低 + 理由）；④样本可行性初判（事件数/截面股票数估计、是否可期 ≥60 样本底，fail-closed）。
6. **给下一批预注册的建议切片**（只建议、不冻结）：若只取 ≤8 格，先做哪些家族、每格取哪个构造。
7. **已知弱项规避建议**：SL-4 三处非阻断观察（`_collect_events` 缺 `stock_tradability` PIT 过滤、G7 的 C-2 口径取自龙虎榜席位表而非 `stock_dzjy_detail`、`decay` 数据不足静默默认 0.5）在后续构造中须规避；如候选涉及同类问题须写明。

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

| 编号 | 级别 | 判据 |
|---|---|---|
| A1 | 阻塞 | 家族覆盖：≥6 个业界成熟因子家族，每家族 ≥3 条候选构造；每条含数据依赖（表+字段+实测行数/日期区间/覆盖股票数）、预期信号逻辑（含方向）、过拟合风险（高/中/低 + 理由）。 |
| A2 | 阻塞 | 去重完整性：对照 m=731（473 格清单 + C-1/C-2/SL-4 定义）逐项判 `新/近亲/已试`；保留候选不得为 `已试`；`近亲` 差异写明；给出可复算核对方法，QA 抽 ≥10 条复算一致。 |
| A3 | 阻塞 | 可得性实测与排序：每条候选标 `可得性=已有/需补/缺`（附只读实测行数/日期区间/股票数）与 `构造难度=低/中/高`；输出排序表 Top ≥8，并说明排序依据。 |
| A4 | 阻塞 | 样本可行性：每条候选给事件数/截面股票数估计与 ≥60 样本底可行性初判（不可计算须 fail-closed 标注，不得用默认值掩盖）。 |
| A5 | 阻塞 | 证据链：交付件 `## Evidence Matrix` 为七列格式（含 `解释器` 行），由 `scripts/evidence_gen.py` 生成（`--check` PASS）；全部事实数字来自只读实测命令；三必答字面含 `数据口径声明`、`指标来源声明`、`未成交·未执行记录声明`；分钟线库禁全表扫。 |
| A6 | 阻塞 | 红线：零写库（只读 URI）、零改码、零回测/OOS、不消耗试验格、不改 `data/trials_ledger.json`（md5 核不变）；交付件文件名 `裁定-SL-AR-044-*.md` 且首行 `# 裁定：`；不输出评分/买卖指令。 |

### §三-B 非阻塞观察项（R1–R3，记录不阻塞）

- **R1（非阻塞）**：业界方案出处完整度：公开文献/研报/开源因子库/券商因子库给出处名 + 日期；查不到的标「未查证·待核」（05 §九）。
- **R2（非阻塞）**：对已知弱项（PIT 过滤、C-2 口径、`decay` 默认值）给出规避建议并落到具体候选。
- **R3（非阻塞）**：下一批 ≤8 格预注册的建议切片（只建议不冻结，守门人定）。

### §三-C 分级表

| 编号 | 级别 | 说明 |
|---|---|---|
| A1 | 阻塞 | 家族覆盖与四要素 |
| A2 | 阻塞 | 去重完整性（可复算） |
| A3 | 阻塞 | 可得性实测与排序 |
| A4 | 阻塞 | 样本可行性 fail-closed |
| A5 | 阻塞 | 证据链与三必答 |
| A6 | 阻塞 | 红线与交付格式 |
| R1 | 非阻塞 | 出处完整度 |
| R2 | 非阻塞 | 弱项规避建议 |
| R3 | 非阻塞 | 下一批切片建议 |

### 结论分级

- **PASS**：A1–A6 全 PASS
- **PASS_WITH_CAVEAT**：A1–A6 全 PASS、存在不影响结论的记录项
- **FAIL**：任一 A 项不成立；fail-closed

## 四、红线与约束（摘要，全文以 `纲领/04-红线与约束.md` 为准）

R1 禁前视；R2 只读生产库（只读 URI `file:...?mode=ro`）；R3 复权口径唯一；R6 禁改冻结口径 / m / 门槛 / 翻向；R7 禁 `git add .` / `git add -A`；R11 独立复核（本单适用）。**本单不写库、不改码、不改 `data/trials_ledger.json`**（本回合核 md5 `a54e73e851c27a8443de14319318d3f8`）。

## 五、交付物清单（提交锁定）

| 交付物 | 路径 | 要求 |
|---|---|---|
| 主交付件（裁定件） | `虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | 首行 `# 裁定：`；结论行行首 `结论：PASS` / `PASS_WITH_CAVEAT` / `FAIL`；含 `## Evidence Matrix`（七列 + `解释器` 行 + `evidence_gen` 标记）与三必答字面字段 |
| 机读候选名册（可选） | `虚拟团队/流转/_evidence/SL-514-SL-AR-044-候选清单/candidates.json` | 与主件一致；不进 `data/` |
| 证据目录 | 同上 `_evidence/SL-514-SL-AR-044-候选清单/` | 只读实测命令输出（表行数/日期区间/覆盖数/去重复算） |

交付流程：从自流转票盘认领 `SL-AR-044.1`（role=ar / stage=check），交付件写根目录与 `_queue/outbox/SL-AR-044.1/`（同 MD5），`scripts/queue_ticket.py seal` 封章（勿手写 DONE）。

## 六、验收命令清单

| 编号 | 命令 | 期望 |
|---|---|---|
| E1 | `.venv/bin/python -V` | 输出 3.14.x |
| E2 | `md5sum data/trials_ledger.json` | `a54e73e851c27a8443de14319318d3f8`（未改） |
| E3 | `.venv/bin/python scripts/evidence_gen.py --check 虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | rc=0（生成器产物） |
| E4 | `md5sum 虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md 虚拟团队/流转/_queue/outbox/SL-AR-044.1/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` | 两处一致 |
| E5 | 只读实测抽测（表行数/日期区间/股票覆盖，`file:data/fusiontrader.db?mode=ro`）与去重复算抽测 | 与交付件一致 |

## 七、Git 结案提交锁定四字段

| 字段 | 值 |
|---|---|
| 提交单位 | `SL-AR-044`（策略线，单号归属守门人入库） |
| 交付件 | `虚拟团队/流转/裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` + `_evidence/SL-514-SL-AR-044-候选清单/` |
| 归属 | 守门人按点名 add（禁 `git add .` / `-A`），`data/` 永不进 git |
| 结案人动作 | 粗评 → R11 独立复核 → 结案评审 → `sign close --who gk` |

---

*派单：策略线守门人 · 2027-01-02 · SL-514 · 业界因子候选清单与去重排序（SL-NEXT-FACTOR-CANDIDATES）*
