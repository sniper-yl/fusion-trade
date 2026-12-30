# 裁定：SL-AR-043

> **单号**：SL-AR-043（#5091，策略线）｜**派单回合**：SL-449｜**承接角色**：架构（AR 段）｜**attempt**：1
> **派单件**：`虚拟团队/流转/派单-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`
> **性质**：只读口径裁定（`writes_tables=[]`；零写库、零改码、零回测/OOS、不消耗试验格/R3）
> **触发依据**：纲领 `06-协议格式.md` §8.2 闸 3（`:254` 同一验收补交 2 次仍交不出 → 禁止第 3 次补交，强制升级架构二选一「不可达 / 改标准」）；`SL-DEV-065` 第 2 次实质补交 `.4` 经 R3 粗评 FAIL（`粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md:60` F1–F4）
> **只读口径**：所有生产库查询均经 `file:data/fusiontrader.db?mode=ro&immutable=1` 只读 URI + `PRAGMA query_only=ON`；解释器 `.venv/bin/python` = CPython **3.14.10**；0 行写生产库、0 复制生产库

## 三必答声明

- **数据口径声明**：本件全部数据事实来自主库只读 URI 查询（`factor_validation_results`、`custom_factor_registry`、`factor_pool_scale`、`selection_results`、`signals`、`universe_snapshot`）与仓内只读文件（`data/trials_ledger.json`、`src/` 源码、R3 粗评、SL-AR-042 裁定）；未改任何库表、未造数、未补零；`window_end` 全 NULL 与 `caveat not calibrated` 按「无证据不消费、默认拒绝」口径处理。
- **指标来源声明**：G1 双门（`IC≥0.03 且 RankIC≥0.03`）、负向翻转五条件、多重检验 `m=trial_cells=170` 均引自 `裁定-SL-AR-042-检验管线口径裁定-架构.md:21-24`；`window_end` 口径引自 `src/selection/weight_adaptive.py:149-152`；未新增指标、未改阈值、未翻转方向、未新增试验格。
- **未成交·未执行记录声明**：本裁定未执行任何数据库写入、代码改动、回测或 OOS；未下单、未成交、未产生任何交易记录；所有「新建/改法」均为对新承接单的契约要求，不构成本件执行。

---

## 一、主裁定（闸 3 二选一）

### 1.1 主选 **A：改标准（按「机制正对照 vs 生产终态」分层收口，不放宽门槛）**；不选 B 不可达

**结论**：主选 **A 改标准**。具体含义是把「保持有效已准入正对照」这一旧表述拆成两层可执行验收标准，而不是放宽任何口径门槛：

- **A 层 · 机制正对照（隔离夹具）**：在隔离临时夹具库（`/tmp` 或 pytest `tmp_path`，用 `storage.init_schema` 建最小库，注入 `custom_factor_registry` 登记行、`factor_pool_scale` 放行 caveat、合规 `factor_validation_results` 行）中，构造同时满足五重过滤 + `is_latest=1` + G1 双门 + `window_end≤as_of` 的合成行 → 代码必须产出 `label="admitted"`、权重、评分与信号（入口白名单放行）。用于证明门禁「不误杀合规输入」。
- **B 层 · 生产终态（生产真库只读）**：生产真库当前五重过滤 23 行全部不合格（20 双负 + 3 异号、0 双正、`window_end` 全 NULL）+ 最新 `factor_pool_scale.caveat` 含 `not calibrated` → **预期终态 = 全 pending / `no_valid_data`、0 信号**；`pipeline.main` 不得写 `signals`，`engine.__main__` 必须输出「未校准，仅供研究」。这是止血的正确终态，**不得**把「生产真库必须产出已准入正对照信号」当作验收项。

**不选 B（不可达）的理由**：约束集合 S 在机制层完全可达——正确实现是有限、明确的代码修复（`as_of=None` fail-closed、五重过滤 SQL、键名统一、`pipeline` 门禁、CLI 未校准标识、隔离构建 UI 取证），无需放宽五重过滤 / G1 / 方向 / 试验格任何约束；`.4` 的失败是 F1–F4 实现缺陷（`粗评-…R3.md:60-115`），不是标准不可达。唯一不可满足的是「生产真库存在真实合规正对照」这一旧表述，按 A 收口掉即可。

### 1.2 直答：生产 20 双负 3 异号、`window_end` 全 NULL 且禁翻转/不耗试验格前提下，是否存在任何不放宽约束的真实截面正对照来源？——**无**

**只读查询证据**（`factor_validation_results`，`is_latest=1 AND code='CROSS_SECTION' AND evaluation_method='CALIBRATED_CROSS_SECTIONAL' AND holding_period='h5' AND level_tag='advice'`）：

| 指标 | 实测值 |
|---|---|
| 五重过滤命中行数 | **23** |
| `passed=1` 行数 | **0** |
| IC/RankIC 同为正（双正） | **0** |
| 双负（IC<0 且 RankIC<0） | **20** |
| 异号（3 项） | `boll_width` ic=0.0040 / rankic=−0.0279；`limit_streak` ic=0.0361 / rankic=−0.0011；`limit_up_flag` ic=0.0291 / rankic=−0.0010 |
| `window_end` 非空 | **0/23（全 NULL）** |
| `decision_date` 非空 | **0/23（全 NULL）** |

- 全库 `is_latest=1` 中 `ic≥0.03 且 rankic≥0.03` 仅 3 行：`alpha101_040`（h20）、`gtja191_144`（h20）、`gtja191_171`（h5），但三者 `evaluation_method` 均为 `rolling_cross_sectional`（旧口径、非 `CALIBRATED_CROSS_SECTIONAL`），**不满足五重过滤**，不得作正对照（否则即 R3 F2 的口径混杂错误）。其中 `gtja191_171` 正是 `custom_factor_registry` 唯一登记行，而它在五重过滤下命中 **0 行**——「仅登记名称」不构成准入证据。
- 最新 `factor_pool_scale`（id=56，ts=`2026-11-12T12:26:42.379992`）`caveat` = `IC method not calibrated: ...; cross-sectional thresholds (0.03/0.5/2.0) not recalibrated; not a valid admission basis (D-9). Pending universe expansion.` → 生产全库阻断。
- 方向翻转须走 SL-AR-042 负向翻转五条件并预注册新因子、`m+1`；本单禁翻转、不耗试验格（`data/trials_ledger.json` 当前 **m=170** 不变）。

**结论**：真实正对照来源 = **无**；正对照只能来自隔离夹具合成；生产终态只能是 pending / 0 信号。

---

## 二、五重过滤与准入口径（写死规则）

### 2.1 五重过滤：**确认**，并补全为七项 SQL WHERE 硬过滤

准入查询 `factor_validation_results` 必须同时硬过滤（SQL `WHERE`，不得只在 Python 层后过滤）：

1. `factor = :name`（`custom_factor_registry` 登记名）
2. `is_latest = 1`
3. `code = 'CROSS_SECTION'`
4. `evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'`
5. `holding_period = 'h5'`
6. `level_tag = 'advice'`
7. `window_end IS NOT NULL AND trim(window_end) <> '' AND window_end <= :as_of`
8. `ic IS NOT NULL AND rankic IS NOT NULL AND ic >= 0.03 AND rankic >= 0.03`（G1 双门、同为正、不取绝对值）

外加前置：`custom_factor_registry` 已登记该因子 + caveat 放行（§2.4）+ `as_of` 显式（§2.5）。`passed` 不得作准入代理（DS-DEV-353 口径保留：`passed` 保留原值、不消费）。

### 2.2 G1 双门与方向（`direction=+1` 既有口径）

- G1 沿用 SL-AR-042 §〇 第 2 条（`裁定-SL-AR-042-…md:22`）：`IC≥0.03 且 RankIC≥0.03`（双门、不取绝对值）。
- 方向：本单不翻转；`scoring_policy.FACTOR_META` 23 项 `direction` 恒 `+1`。准入要求验证行方向与因子评分方向一致（即 `ic`、`rankic` 同为正）；负向 / 异号一律不准入，**禁止** `abs(IC)`、**禁止**对单期取绝对值再平均。
- 负向翻转属 SL-AR-042 §〇 第 1 条五条件（IC 与 RankIC 同为负且同号、`|RankIC|≥0.03`、经济学可反向解释、整体乘 −1 重算、预注册新因子 `m+1`），**本单不适用、不消耗试验格**；未来需要则另立单。

### 2.3 时点字段 schema 与非空核查

- 只读 `PRAGMA table_info(factor_validation_results)` 实查：含 `window_end`（TEXT 可空）、`decision_date`（TEXT 可空）、`is_latest`（INTEGER NOT NULL）、`evaluation_method`、`level_tag`、`holding_period`、`code`；**无 `direction` 列**（方向由 `FACTOR_META.direction` 与 G1 正号体现）。
- 非空核查（只读）：五重过滤 23 行 `window_end` NULL **23/23**、`decision_date` NULL **23/23**；全表 `window_end` NULL 1337 行。
- 准入时点判据**唯一用 `window_end`**（非空且 `≤ as_of`）；`decision_date` 不作准入门（全 NULL，强加即全阻）；不得以 `ts` 替代 `window_end`。
- 无前视论证：`window_end = T_last_closed + H`（`src/selection/window_end_caliber.py`，`src/selection/weight_adaptive.py:149-152`），`window_end ≤ as_of` 保证验证窗口内全部未来收益在决策日 `as_of` 前已收盘可得；`window_end IS NULL` 视为无证据，不消费（宁缺不造，R1）。

### 2.4 caveat 判定：默认拒绝 + 允许清单精确放行

保留 caveat 短路，但不得用「黑名单子串」判定（文案微调可能意外解锁）。规则写死：

- 取 `factor_pool_scale` 最新行（`ORDER BY id DESC LIMIT 1`）；无行 / `caveat` 为 NULL / 空串 → **阻断**（全因子 `pending`）。
- 仅当 `caveat.strip() == "calibrated_ok"`（新增常量 `CAVEAT_UNLOCK_TOKEN = "calibrated_ok"`）时放行；任何其他文本（含 `not calibrated`、`not a valid admission basis`、任意文案微调）一律**阻断**。
- 现状最新 caveat 为长句（含 `not calibrated`）→ 生产全库阻断 → 全 pending / 0 信号。未来真校准须显式把最新行 caveat 写为该精确 token（留痕可审计）。

### 2.5 `as_of` 契约（fail-closed，无前视）

- 签名：`_admitted_factor_set(db_path, as_of=None)`、`compute_scores(panel, db_path, top_n=10, as_of=None)`、`run(codes, db_path=..., top_n=10, as_of=None)`。
- **`as_of=None`（或空 / 不可解析）唯一合法行为 = fail-closed**：`_admitted_factor_set` 返回空集；`compute_scores` 返回 `(空 DataFrame, PENDING_LABEL, {})`；`run` 返回 `selected=[]`、`label=PENDING_LABEL`、`weights={}`，写 0 行 `selection_results`、0 行 `signals`。**删除** `if as_of is None: return set(names)`；严禁 `as_of=None` 退化为按 registry 名称直通。
- 调用方必须显式传 `as_of`（ISO 日期 `YYYY-MM-DD`）：CLI 入口 `--as-of` 优先；未传时从只读库 `SELECT MAX(rebalance_date) FROM universe_snapshot WHERE included=1` 取（列存在时）；取不到即 `as_of=None` → fail-closed，不用 `today` 兜底、不造数。
- 比较式：`window_end <= as_of`（含等号，字符串 ISO 日期比较）。

### 2.6 运行时 `factor_status` 状态枚举与信号放行白名单

枚举（每因子 / 每行）：**`admitted` / `pending` / `no_valid_data`**。

产生条件（按优先级）：

1. **全局阻断 → 全因子 `pending`**：`as_of is None`；或最新 `factor_pool_scale` 缺失 / caveat 未精确放行。→ `label=PENDING_LABEL`、`selected=[]`。
2. **逐因子（仅全局放行且 `as_of` 显式时）**：
   - 五重过滤 + `is_latest=1` 行不存在，或存在但全部 `window_end` 为 NULL / 空 → `no_valid_data`（不准入、不补零）；
   - 存在 `window_end <= as_of` 且 `ic>=0.03` 且 `rankic>=0.03` 的行 → `admitted`；
   - 其余（双负 / 异号 / 未达阈值 / `window_end > as_of`）→ `pending`。
3. **行级（selected 行）**：该行在 `admitted` 因子中无任何非 NaN 值 → `factor_status="no_valid_data"`，score 置 NaN（不补 0），不进 `selected`、不产信号；否则 `factor_status="admitted"`（仅当全局 `label="admitted"`）。

`label`（返回 / 落库标签）：存在 ≥1 个 `admitted` 因子且 `as_of` 显式且 caveat 放行 → `"admitted"`；否则 `PENDING_LABEL`（沿用现有字符串，不改下游 `selection_results.factor_library_status` 取值）。

**信号放行白名单 = 仅 `{"admitted"}`**；`pending` / `no_valid_data` / 缺失键 / `None` / 空串 / 未知值一律不产信号（缺状态禁信号，fail-closed）。

### 2.7 与 SL-AR-042 的衔接

- **G1 双门**：直接沿用 SL-AR-042 §〇-2（`IC≥0.03 且 RankIC≥0.03`，双门不取绝对值），本单不改阈值。
- **负向翻转五条件**（SL-AR-042 §〇-1）：本单不触发、不改方向、不乘 −1、不预注册新因子。
- **多重检验校正**：`m` 唯一来源 R6 `trial_cells` 台账 `data/trials_ledger.json`，当前 **m=170**（135 账本 A + 35 账本 B，SL-DE-153 用户裁定）；`α_Bonf=0.05/m`。本单不新增试验格（m 仍 170）；`m+1` 仅未来方向翻转 / 新因子预注册时适用。

---

## 三、代码契约判据（可直接写验收断言）

### 3.1 状态键名统一

- 运行时状态键**统一为 `"label"`**（`compute_scores` 三元组第 2 位；`run()` 返回 dict 的 `"label"`；`selection_results.factor_library_status` 存同值）。
- **禁止**用 `level_tag` 作运行时状态键：`level_tag` 是 `factor_validation_results` 的证据层级列（取值 `advice` / `B3_POINTINTIME` / `B1_ROLLING`），语义不同；`.4` patch 在 `generator.__main__` 写 `res.get("level_tag") != "admitted"` 属键名错配（R3 F3，`粗评-…R3.md:94`）。
- 行级状态键**统一为 `"factor_status"`**（selected 行携带），取值同 §2.6 枚举；`generate_signals` 白名单读 `factor_status`。
- 返回契约映射：`compute_scores` → `(out_df, label, weights)`，`out_df` 必含 `score`、`rank`、`code`、`factor_status` 列；`run` → `{"batch","label","selected","weights"}`，`selected` 元素含 `factor_status`。

### 3.2 各入口契约

- **`compute_scores(panel, db_path, top_n=10, as_of=None)`**：按 §2.5/§2.6；`as_of=None` → `(empty_df, PENDING_LABEL, {})`；不写库。
- **`run(codes, db_path=..., top_n=10, as_of=None)`**：透传 `as_of`；`label != "admitted"` 或 `selected` 为空 → **不写 `selection_results`（0 行）**；**永不写 `signals`**；写库只 `INSERT` 新 batch（不 UPDATE/DELETE 旧行）；返回键 `"label"`。
- **`pipeline.main()`**：`--as-of`（或 `MAX(rebalance_date) WHERE included=1` 派生，缺失 fail-closed）；仅当 `res["label"]=="admitted"` 且每个 selected 行 `factor_status=="admitted"` 才调用 `generate_signals` / `persist_signals`；否则 **0 行写 `signals`**（不调用 persist 或 `persist([])`）；打印 `label` 与 `verification_status`。
- **`generator.__main__`**：门禁读 `res["label"]` 与行 `factor_status`（不再读 `level_tag`）；仅 `admitted` 才 `persist`；pending → 0 行 signals。
- **`engine.__main__`**：**必须**在 stdout 输出含精确文本 `未校准，仅供研究` 的一行（如 `verification_status: 未校准，仅供研究`），无论 `label` 为 admitted 或 pending；并保留 `label:` 行。
- **`s14.py` 适配层**：不得丢弃 label（现 `sel, _label, _weights = compute_scores(...)`，`src/scheduler/s14.py:110-113`）；传显式 `as_of`；仅 `label=="admitted"` 且行 `factor_status=="admitted"` 才 `generate_signals`；pending → 0 条有效信号（既有 `verification_status` 三态照常展示，不把 pending 写成有效信号）。
- **`backtest/engine.py` 适配层**：同上（现 `scored, _discarded_label, _weights = compute_scores(...)`，`src/backtest/engine.py:136-141`）；不得忽略 label 后直接 `generate_signals`；pending → 空选股 / 0 信号；不得用 `as_of=None` 绕过。
- **脚本入口正对照放行**：合规夹具（§1.1 A 层）下 `label="admitted"`、`pipeline.main` 写 signals（仅 admitted 行）、`generator.__main__` 放行、`engine.__main__` 仍输出「未校准，仅供研究」标识。

### 3.3 写库与 N5 重入契约

- **写边界**：`run()` 只可写 `selection_results`（研究展示表）；`signals` 表只允许 `pipeline.main` / `generator.__main__` 在 `label=="admitted"` 且行 `factor_status=="admitted"` 时经 `generate_signals` 白名单写入；`run()` 永不写 `signals`。
- **pending / `as_of=None` / caveat 阻断 / 空结果**：`selection_results` **0 行**、`signals` **0 行**（不写占位行）。
- **admitted**：`selection_results` 写 selected 行（`factor_library_status="admitted"`）；`signals` 仅 admitted 行。
- **N5 可测判据**：
  - **N5-1 空结果重入幂等**：pending 夹具下连续执行 `pipeline.main` 两次 → `selection_results` 行数 +0、`signals` 行数 +0。
  - **N5-2 旧批次只读**：写入新 batch 前后，旧 batch（既有 id 范围）逐行内容哈希不变；无 UPDATE/DELETE。
  - **N5-3 忽略 label 的调用方**：直接调用 `generate_signals(res["selected"])`（pending 行或无 `factor_status` 键 / 值非 admitted）→ 返回 `[]`；调用方丢弃 label 也不产信号。
  - **N5-4 admitted 夹具重入**：同输入两次 `generate_signals` 返回结果集完全相同（确定性）；`persist` 对同日同 `(code, signal_type)` 去重（已存在则跳过），重复跑 `signals` 行数不增。

### 3.4 C4 界面实显证据标准（禁 `npm run build` 下可执行）

- **构建隔离**：只许输出到独立目录，不得写 `web/dist`：`cd web && npx vite build --outDir dist-verify --emptyOutDir`（或 `--outDir /tmp/ft-ui-verify`）；交付件写明构建命令、输出目录、产物清单与哈希；现网 `web/dist` 不动（AGENTS.md §七、`03-开发规范.md:462` 约束 2）。
- **渲染取证**：用隔离产物起本地静态服务（如 `.venv/bin/python -m http.server <port> --directory web/dist-verify` 或 `vite preview` 指向该目录），用仓库已依赖的 Playwright（headless）访问并采集**三态**：
  1. 有结果（夹具 admitted）；
  2. 无有效项（no_valid_data）；
  3. 存量批次（历史 `selection_results` 只读）。
- **每态证据必须包含**：渲染后 DOM 可见文本快照（含精确 `未校准，仅供研究` 文案）+ 截图文件 + 对应 Web API JSON 原文（`verification_status` 三态）+ 报告 / CLI 输出原文；证据落盘并给 mtime/size/MD5。
- **禁止**以源码 grep / 文字推断代替界面实显（R2/R3 已明确）；截图须可见渲染内容，非 HTML 源码。

---

## 四、后续承接路径（二选一：另立新 `SL-DEV-*`；严禁第 3 次补交）

### 4.1 原 `SL-DEV-065` 处置

- `SL-DEV-065`（#5089）：**停止补交，严禁第 3 次 dev 补交 / 恢复原 dev 票**（闸 3：`06-协议格式.md` §8.2 `:254`；R2/R3 末段）。主表 #5089 保持「执行中」并挂 `arch_escalation` HOLD；后续由守门人按 `01-状态与流程定义.md:77` 走「暂缓 / 结案评审」处置（架构不代签结案、不改状态、不改索引他行）。
- `SL-QA-162`（#5090）维持「暂缓」，不派 R11。
- `.4` 已封章 13 文件 patch 不再补交；新单须对 clean HEAD 重新 `git apply --check`，不得把未过审 patch 直接当已验收。

### 4.2 新单最小范围（另立新 `SL-DEV-*` 号，由守门人取号）

**可继承保留项（R3 判定真实有效，直接继承、不重做）**：

1. `generate_signals` 函数白名单（仅 admitted 产信号）——按 §3.1 改用 `factor_status` 键；
2. 空行 `no_valid_data` 不补零；
3. 显式 `as_of` 且 `window_end` 非空时方向 / 窗口过滤——按 §2.1/§2.5 补全五重过滤与 fail-closed；
4. 水平量与重复组零叠权（`scoring_policy.py`：`ma_20` 与 `boll_mid` 等价原式、重复组不叠权）；
5. 两组等价原式对照；
6. Web API 三态 `verification_status` 与旧记录只读；
7. 13 文件范围干净（patch 基线 `master@c3ba010e` 范围约束）。

**必改文件与判据清单（最小）**：

1. `src/selection/engine.py`：`_admitted_factor_set` 删 `as_of=None` 直通、加五重过滤 SQL + `window_end` 非空且 ≤ as_of + G1 双门 + caveat 默认拒绝精确 token；`compute_scores` 透传 as_of、`label` / 行 `factor_status` 按 §2.6；`run` 透传 as_of、pending 写 0 行；`engine.__main__` 输出 `未校准，仅供研究`。
2. `src/selection/pipeline.py`：加 `--as-of`（或 `MAX(rebalance_date)` 派生，缺失 fail-closed）；`label=="admitted"` 且行 `factor_status=="admitted"` 才 `generate_signals` / `persist_signals`；否则 0 行 signals。
3. `src/signals/generator.py`：`__main__` 门禁改读 `label` / `factor_status`（删 `level_tag` 误读）；`generate_signals` 白名单读 `factor_status`；`persist` 幂等去重。
4. `src/scheduler/s14.py`、`src/backtest/engine.py`：不丢 label、传显式 as_of、pending 不产信号。
5. `src/selection/scoring_policy.py`：保留 23 项元数据（`direction` 恒 +1、`disposition`）与零叠权。
6. 测试：夹具正对照 + 反例（双负 / 异号 / 非五重口径 / 窗口未来 / `window_end` NULL / `as_of=None` / 忽略 label / 重入幂等）+ 入口契约断言（pipeline / generator.__main__ / engine.__main__ / s14 / backtest）。
7. C4：隔离构建 + Playwright 三态实显 + API JSON + 报告原文。

新单验收须重跑五重过滤 SQL 单测、G1 双门、fail-closed、键名、写库边界、N5、C4 实显；不得再出现 F1–F4。

---

## 五、风险与边界

- **只读边界**：全部只读 URI + `PRAGMA query_only=ON`；零写库、零改码、零回测/OOS、零复制生产库；未触碰 DS-* 系统线、索引他行、他单交付；未消耗试验格（m=170 不变）；未改方向。
- **现状风险**：当前 HEAD（未合 `.4`）`_factor_library_status` 为全局标签（`src/selection/engine.py:57`），无逐因子过滤；`pipeline.main` 无 label 门禁（`src/selection/pipeline.py:14-16`）；`run()` 仍每批写 30 行 `selection_results`（最新批 `S3-20261229203423`，全 `factor_library_status="factor library pending admission (all factors uncalibrated)"`）；`signals` 表 1005 行无门禁写入。修复落地前生产主链仍非 fail-closed；本裁定不授权任何写库/改码，落地须新单走流程。
- **文案风险**：`factor_pool_scale` 最新 caveat 未来若被微调，按 §2.4 默认拒绝只会继续阻断（安全方向）；真正解锁须显式写 `calibrated_ok` 并经数据工程审批。
- **`decision_date` 全 NULL**：不作准入门，避免误阻；未来若需入契约，另案在数据字典定口径。
- **权限边界**：架构不代签结案、不判 gate、不派单；本件只出裁定。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | grep -c "FAIL" 虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md | 11 行含 FAIL；R3 实质粗评 FAIL，闸 3 触发，保留项 5 处 | 虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md | 1798610739 | 22868 | baac8d05a0ee86414da7e6ab8d6f1880 |
| E2 | grep -c "入weights=True" 虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe2_r3_output.txt | 5 行入权重：1 正对照加 4 项非五重口径误准入，含 h20、个股、非 advice、其它 evaluation_method | 虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe2_r3_output.txt | 1798610119 | 3318 | 92a55a37a73ebd45cf2a689fce34eae0 |
| E3 | grep -n "return set(names)" 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch | 114 行 return set(names)；F1 as_of=None 直通，缺五重过滤，level_tag 键错配见 F3 | 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch | 1798609250 | 49059 | fe449a1a8b5319c8004c99f4402f11d6 |
| E4 | grep -n "def compute_scores" src/selection/engine.py | 86 行 compute_scores；142 行 run；当前 HEAD 无 as_of 参数，返回键 label | src/selection/engine.py | 1797925409 | 8665 | 3e45b4a4d3cf91ecd60fd9d0e2e1baec |
| E5 | grep -c "scoring_policy" 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md | 4 处 scoring_policy；13 文件清单与保留项在件 | 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md | 1798609358 | 8764 | 39864ad9fc03a1f89faf8e24a0c3862b |
| 解释器 | .venv/bin/python -c 'import sys;print(sys.version.split()[0])' | 3.14.10 | 虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md | 1798610739 | 22868 | baac8d05a0ee86414da7e6ab8d6f1880 |

---

## 改动文件清单

- 新增：`虚拟团队/流转/_queue/outbox/SL-AR-043.1/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（本件）
- 新增：`虚拟团队/流转/裁定-SL-AR-043-SL3止血二次补交不达标止损与口径裁定-架构.md`（同稿副本）
- 未改任何代码 / 脚本 / 配置 / 数据；`data/` 与凭证不入 git；架构不 commit/push，由结案人统一提交。

*架构 · 2026-12-30 · SL-AR-043（#5091）*
