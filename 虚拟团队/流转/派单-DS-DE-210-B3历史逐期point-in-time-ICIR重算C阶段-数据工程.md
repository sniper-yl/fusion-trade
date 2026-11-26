# 派单：DS-DE-210 · B3 历史逐期 point-in-time ICIR 重算（C 验证子集）

> **单号**：DS-DE-210　**索引**：#440　**台账回合**：PM-620
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：落库执行（C 阶段小批量；协调线 PM 结案）　**立单时间**：2026-11-26 15:1x
> **优先级**：P1（C 通过后才谈 A 全量 204 D）
> **依据**：AR-065 §3.2/§六条件⑥（B3 立项）+ AR-064 Q1/Q3（decision_date 字段与 source 隔离）+ 用户 2026-11-25 10:5x 拍板「先 C 后 A」
> 📌 提示词见会话正文（本文件只留占位注记；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-620 亲验，mode=ro）

| 核查项 | 实测 | 结论 |
|---|---|---|
| 索引 #404 B3 立项 | 已立项·范围已拍板「先 C 后 A」·落库待 AR-064 | 本单=解阻后执行 C |
| DS-AR-064 裁定 | `裁定-DS-AR-064-…-架构.md` 已到账：Q1=A（加 `decision_date TEXT`）、source 区分 `b3_pointintime` | 前置满足 |
| `factor_validation_results` schema | **29 列，含 `decision_date`**（PM 亲查 PRAGMA） | ✅ 在位 |
| UNIQUE 部分索引 | `ux_fv_factor_hp_source_decision_date`（`UNIQUE(factor,holding_period,source,decision_date) WHERE window_end IS NOT NULL`） | ✅ 在位 |
| 现有 B1 行 | static `post_close` 1337 行（decision_date=NULL）；`rolling_icir` 4 行（D∈09-30/10-30）；`rolling_cross_sectional` 3 行（D=11-20） | 互不覆盖，B3 用独立 source |
| universe_snapshot 2026 D 轴 | 12 个调仓日：… 2026-08-31 / **09-30** / **10-30** / **11-13** / **11-20** | C 阶段候选已明确 |
| 管道 | `scripts/dsde159/rolling_icir_pipeline.py`（B1 端到端已验证）；`window_end` 口径模块 DEV-016 在位 | ✅ 可复用 |
| 白名单 | 非白名单 | 常规 |
| 三源一致性 | 索引=台账=库面 schema | ✅ 一致 |
| 派单前脚本 | `bash scripts/pre_dispatch_check.sh DS-DE-210` → 允许（EXIT=0；脚本 §3 Windows 路径，mtime 已人工补核） | 通过 |

**PM 裁定（本单）**：C 阶段允许落库；**A 阶段（204 D≈597 行）不在本单授权内**，须 C 对拍通过后另行派单。

---

## §一 任务目标

对选定的 **3~5 个历史决策日 D**，逐期重算「窗口截至 D 当日已闭合」的 ICIR（point-in-time，无前视），落 `factor_validation_results`，并与 IS/gate1 历史基线对拍，验证 B3 链路与口径正确。

- 因子×周期（3 组）：`alpha101_040@h20`、`gtja191_144@h20`、`gtja191_171@h5`
- 预期行数：3~5 D × 3 因子 = **9~15 行**
- 口径：`window_end = T_last_closed + H 个交易日 ≤ D`（公式推导，禁手填；复用 DEV-016 `window_end_caliber`）
- 来源标记：`source='b3_pointintime'`（AR-064 §Q1 注，与 B1 隔离）

---

## §二 执行步骤

### R-1 D 选择（3~5 个，须给可比依据）

- 从 `universe_snapshot` 的 D 轴选取，优先「有 IS/gate1 历史基线可比」的截面。
- **至少包含 1 个全窗口闭合日**，用于复现静态 gate1（建议候选：**2026-09-30**（is_end）、**2026-10-30**、**2026-11-20**；允许替换，但每个 D 必须写明：基线来源（文件/表/行）、预期关系、选择理由）。
- D 清单在交付件 §一固定，后续不得随意增删。

### R-2 逐期截断重算（复用管道，不改口径）

- 复用 `scripts/dsde159/rolling_icir_pipeline.py` 的截断重算逻辑，对每个 D 只使用 `T ≤ window_end` 的截面数据；**不得改指标定义、不得改引擎取数、不得手算填值**。
- 每行须输出：`factor`、`holding_period`、`source='b3_pointintime'`、`decision_date=D`、`window_end`、`icir`（及管道既有其他字段）、`ts=实际写入时间`（**禁回填 ts**）。
- 每 D 记录推导证据：`T_last_closed`、`H`、`window_end`、参与截面数/股票数。

### R-3 写库（六步 + AR-063）

- 先 `wal_checkpoint(TRUNCATE)` → 取 sha256 前后指纹 → 写入 → fp_diff。
- fp_diff target **仅** `factor_validation_results`，`unexpected=[]`。
- 不删任何既有行；静态行（decision_date=NULL）与 B1 行不受影响。

### R-4 幂等自证

- 同 D 重跑一次（或内存库同键 INSERT 测试），必须因 `ux_fv_factor_hp_source_decision_date` 被拒/跳过，**行数不增**；附证据。

### R-5 前视自证（≥1 个 D）

- 取 1 个 D，用「物理截断 D 之后数据」的输入重算（临时只读数据集/查询过滤），值与落库行**逐位一致**（容差按管道 float 精度），证明未使用 D 后信息。

### R-6 与 IS/gate1 基线对拍

- 全窗口闭合 D：B3 逐期值须复现静态 gate1 / 对应 baseline（如 D=11-20 与 `rolling_cross_sectional`、static `post_close` 同值关系），逐因子给差值。
- 非全闭合 D：给出与基线的差值并解释（因窗口截断不同），同时用 R-5 前视自证兜底。
- 任一对拍不符 → **停手报 PM**，不得用"调参/放宽容差"掩盖。

---

## §三 验收门槛

- [ ] 行数 9~15，`source='b3_pointintime'`，`decision_date` 与 D 一一对应，`ts` 为实际写入时间
- [ ] `window_end` 全部由公式推导（附每 D 的 T_last_closed/H/window_end 证据），无手填
- [ ] 全窗口闭合 D 复现静态/baseline；逐因子差值表
- [ ] 幂等自证：重跑 0 新增
- [ ] 前视自证：截断重算与落库值一致
- [ ] fp_diff 仅 fv、`unexpected=[]`；既有 1344 行未删未改
- [ ] 未回填 ts、未造数、未改指标定义/引擎
- [ ] 取证 `data/dsde210/` 可复跑

---

## §四 禁止事项（本单最易踩）

- ❌ **不得执行 A 阶段**（204 D 全量）：本单只授权 C（3~5 D）
- ❌ 不回填 ts（AR-064）、不造数（无闭合截面宁缺不造）
- ❌ 不改指标定义（`cross_section/validation/factor_cube`）、不改引擎取数（归 DEV-016）
- ❌ 不判 gate/admission/OOS、双口径禁混合（SL-AR-009）
- ❌ 不装包、不常驻、不起子代理、不 `git add`
- ❌ 不动静态行（decision_date=NULL）与 B1 行；不删任何行

---

## §五 交付物

| # | 落点 | 内容 |
|---|---|---|
| 1 | `scripts/dsde210/` | C 阶段执行脚本（六步可复跑）+ 幂等/前视自证脚本 |
| 2 | `data/dsde210/` | D 选择依据、每 D 推导证据、fp_before/fp_after/fp_diff、幂等证据、前视自证、对拍表 |
| 3 | `虚拟团队/流转/交付-DS-DE-210-B3历史逐期point-in-time-ICIR重算C阶段-数据工程.md` | 交付报告（含 D 清单、逐期表、对拍、边界声明） |

---

## §六 业界参考 + 本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| point-in-time / as-of 回测 | 量化平台通行「决策日只看当日已闭合数据」，zipline Pipeline / 聚宽 / 米筐均按 as-of join 截断 | **【照搬】** 逐 D 截断重算，禁止全窗口值冒充历史值 |
| 幂等写入 | 业务唯一键 + UNIQUE 约束防重复行 | **【照搬】** 沿用 AR-064 的 `(factor,hp,source,decision_date)` 部分唯一索引 |
| 写库可审计 | 前后快照 + 行级 diff | **【适配】** SQLite WAL 先 checkpoint 再取指纹，fp_diff 锁定单表 |

---

## §七 后续流程

1. 数据工程交付 → PM 亲验（抽 2 个 D 复跑值、核 decision_date/唯一键/fp_diff）。
2. 涉批量数据写库 → **必派 R11**（预计 DS-QA-119），通过后 C 阶段结案。
3. C 通过后，由 PM 另立 A 阶段派单（204 D≈597 行）；本单不得自行扩量。

---

## §八 Git 结案提交锁定（四字段）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交 |
| 任务编号 | DS-DE-210（索引 #440；DE 段 209→210 已核号） |
| 结案判据 | §三验收门槛全过 + R11 复核 PASS + PM 亲验 |
| 交付物边界 | `scripts/dsde210/` + `data/dsde210/` + 交付件 + 9~15 行 fv 写入；不得动其他表/代码 |

---

*PM 派单 · 2026-11-26 PM-620 · DS-DE-210（B3 C 阶段）*
