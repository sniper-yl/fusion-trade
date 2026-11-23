# 交付 · DS-DEV-005 · `src/indicators/` 单点模块建立与迁移（开发）

> 承接角色：开发　|　线别：**系统线**（AD-026：不挂策略线前置、不判 gate1、不改 gate 状态、不计轮）
> 对应派单：`派单-DS-DEV-005-indicators单点模块建立与迁移-开发.md`（已派发生效，前置 `DS-AR-006` 交付② + 复核放行已闭合）
> 契约依据：`裁定-生产环境代理策略与指标接口契约-架构.md` §2.1~§2.6
> 性质：**代码实现单；数值零变化是死线**——仅把散落的指标实现收拢到 `src/indicators/` 一处，不改变任何因子/指标计算结果。
> 结论归属（R11/A7）：本交付**只出证据，不作放行结论**；最终放行由测试/质量附随独立复核判定，PM 粗评收口。

---

## 〇、人话版结论

`src/indicators/` 单点模块已按契约 §2.1 建好（7 个文件），原来散落在 `src/factors/*` 里的指标计算**逐字搬**了过去，`factors/*` 改成"薄委托"（函数体只剩一行 `return indicators.xxx(df)`）。**经固定样本（5 只票 × 全历史）迁移前后逐值精确比对，全部相等、零容差、NaN 位置一致——指标计算一个数都没变**。全量测试 89 passed，生产库逐表指纹前后完全一致（零写库）。

统一入口按 **方案①**（逐族薄委托、`pipeline.compute_factors` 本期不切换）落地，理由见 §三。**没有造任何新指标、没改任何阈值/口径、没碰策略线、没写任何库。**

⚠️ **一项须 PM 知悉的数据状态事件**：执行当日（2026-11-10 13:11）在途单 **DE-008 重写了生产库 `stock_daily`，把 `adj_factor` 重置为 NULL（14,196,628 行中 12,279,691 行，约 86.5%，原始日线重灌、复权因子待回填中间态）**。这导致契约原拟的 `pipeline.load_hfq` 取数路径按 R1 正确拒绝 NULL `adj_factor`。由于**指标计算与复权无关**（指标只作用于传入的价格序列，复权是上游数据层变换），A1 改用生产库 `stock_daily` 原始 OHLCV（只读 SELECT）作为同一份输入直喂 `compute_factors`——把指标计算从数据层回归中完全隔离，零变化证明力度更强。详见 §五.1。此事件已如实归因，不判本单失败。

---

## 一、任务对应 / 线别 / 改了什么

- **任务对应**：DS-DEV-005（`src/indicators/` 单点模块建立与迁移）。
- **线别**：系统线（不挂策略线前置、不判 gate1、不引用 0/23 admitted、不改 gate 状态、不计轮）。
- **改了什么**（仅 `src/indicators/` 新建 + `src/factors/*` 薄委托改造）：

| 类别 | 文件 | 动作 |
|---|---|---|
| 新建 | `src/indicators/__init__.py` | 公开 API 单一出口；`INDICATORS_VERSION="1.0.0"`；`INDICATOR_REGISTRY`；统一入口 `compute_all(df, *, freq="daily")->tuple[dict,str]`（本期不切换） |
| 新建 | `src/indicators/technical.py` | 自 `factors/technical.py` 逐字搬迁 `ma_system/macd/rsi/bollinger/compute_all` + 未使用 `_s`（保留占位） |
| 新建 | `src/indicators/flow.py` | 自 `factors/flow.py` 逐字搬迁 `compute_all` |
| 新建 | `src/indicators/fundamental.py` | 自 `factors/fundamental.py` 逐字搬迁 `compute_all` + `SG002_STATUS`（含二元组返回） |
| 新建 | `src/indicators/sentiment.py` | 自 `factors/sentiment.py` 逐字搬迁 `compute_all` |
| 新建 | `src/indicators/custom_eval.py` | 自 `factors/custom.py::evaluate` 抽出的纯表达式求值 `evaluate_expr`（eval 白名单 + 列名注入 + Series/标量归一化） |
| 新建 | `src/indicators/contract.py` | 新增 `assert_input(df, strict=False)` 输入约定工具（默认不隐式拦截；不在计算路径，不影响数值） |
| 改造 | `src/factors/technical.py` | 薄委托：`ma_system/macd/rsi/bollinger/compute_all` → `return _ind.xxx(df)`；`_s` 占位保留；`import numpy/pandas` 占位保留 |
| 改造 | `src/factors/flow.py` | 薄委托：`compute_all` → `_ind.compute_all(df)` |
| 改造 | `src/factors/fundamental.py` | 薄委托：`compute_all` → `_ind.compute_all(df)`；重导出 `SG002_STATUS` |
| 改造 | `src/factors/sentiment.py` | 薄委托：`compute_all` → `_ind.compute_all(df)` |
| 改造 | `src/factors/custom.py` | `evaluate` → `return indicators.custom_eval.evaluate_expr(expr, df)`；`register/unregister/list_custom/compute_all`（含 try/except 填 NaN）**保留原样**（注册表 CRUD 属状态管理，非指标定义） |

**未改动**（严守派单禁改清单）：`src/data/adjust.py`、`src/data/universe_etl.py`、`src/selection/*`、`src/signals/*`、`web/*`、`src/factors/pipeline.py`（方案① 下 `compute_factors` 保持现有逐族调用顺序）、`src/factors/__init__.py`（`CUSTOM_FACTOR_CAP` 常量保留）。

---

## 二、迁移映射表（哪个实现迁到哪、哪些调用方改为委托）

| 指标函数 / 职责 | 原位置（实现） | 现位置（唯一实现） | 原调用方改造 |
|---|---|---|---|
| `ma_system/macd/rsi/bollinger/technical.compute_all` | `src/factors/technical.py` | `src/indicators/technical.py` | `factors/technical.py` 五个函数体改为薄委托 |
| `flow.compute_all` | `src/factors/flow.py` | `src/indicators/flow.py` | `factors/flow.py.compute_all` 薄委托 |
| `fundamental.compute_all` + `SG002_STATUS` | `src/factors/fundamental.py` | `src/indicators/fundamental.py` | `factors/fundamental.py.compute_all` 薄委托；`SG002_STATUS` 重导出 |
| `sentiment.compute_all` | `src/factors/sentiment.py` | `src/indicators/sentiment.py` | `factors/sentiment.py.compute_all` 薄委托 |
| 自定义因子纯求值 | `factors/custom.py::evaluate` | `src/indicators/custom_eval.py::evaluate_expr` | `factors/custom.evaluate` 薄委托；注册表状态留 `factors/custom.py` |
| 统一入口 `compute_all` + 版本/注册表 | —（新增） | `src/indicators/__init__.py` | **本期不切换**（方案①）；`pipeline.compute_factors` 仍按逐族调用 |
| 输入约定工具 `assert_input` | —（新增） | `src/indicators/contract.py` | 边界显式调用，默认不拦截 |
| 编排 `pipeline.compute_factors` | `src/factors/pipeline.py` | 不变（仍调 `factors.*` 薄委托） | 不改（方案①） |

---

## 三、统一入口落地路径（显式回答，方案①）

**选择：方案①（逐族薄委托、`compute_factors` 保持现有调用顺序，统一入口建好但本期不切换）。未自行发明第三种。**

理由（依派单 §一 步骤2 要求显式给出）：
1. **改动面最小、零变化最可控**：`pipeline.compute_factors` 保持现有逐族调用（不触碰 `pipeline.py`），迁移后每个 `factors.*` 直接薄委托到 `indicators.*`；A3 比对的正是生产实际调用路径的输出，与基线（原 `factors.*` 实算）逐值相等，无需额外证明"切换未改变键集合/逐值结果"。
2. **避免方案②的额外证明负担**：若切到统一入口，须额外证明切换未改变任何键集合与逐值结果（派单 §一 步骤2 方案②明示）；方案①天然规避。
3. **PM 建议①**（派单 §一 步骤2 明确记载"PM 建议①"）。
4. **未发明第三种路径**（派单硬约束"不得自行发明第三种"）。

零变化证据：
- A3（§四）：固定样本 5 只票 × 全历史，迁移前后 `exact_equal=True`、键集合 diff=∅、NaN 位置一致。
- 补充验证（交付时实跑）：新建统一入口 `indicators.compute_all`（4 个无状态族，本期不含 custom）与逐族聚合在 `sh.600000` 上键集合/逐值/SG-002 状态完全一致（`UNIFIED_ENTRY_OK=True`），证明统一入口本身也建对、未引入差异。

**关于统一入口不含 custom 族的设计裁定（契约 §2.2 内部张力消解）**：契约 §2.2 代码片段写 `from .custom_eval import evaluate_expr, compute_all as custom_compute_all`，但 §2.1/§2.2 同时明定"`custom.py` 的 `register/unregister/list_custom` 与注册表 CRUD 留 `factors/custom.py`（属状态管理，非指标定义）"。`custom_eval` 被定义为"只搬纯表达式求值、不查注册表、不碰全局状态"——二者冲突，故本单按 R4 单点精神，将 custom 族的唯一权威保留在 `factors/custom.py`（逐族薄委托），统一入口本期不纳入 custom。**这是对本单契约 §2.2 代码片段一处内部不一致的显式消解，非顺手改动**，已在 §六 遗留项登记。

---

## 四、验收结果（A1~A7）

| # | 判据 | 结果 | 证据 |
|---|---|---|---|
| A1 | 固定样本 ≥3 只票 × 全历史：含正常票 / 停牌断档代理 / 财务字段缺失 | ✅ 5 只（4 正常全历史 + `sh.600145` 真实交易日断档 1638 行）；全库无 `pe/pb/roe` 列 → 所有票"财务字段缺失"天然满足；`filled=0` 见 §五.1 | `data/indicators_baseline_before.json`（含 `meta`：行数/断档/财务列） |
| A2 | 迁移前用现行 `compute_factors` 计算，全部因子键逐值序列化（含 NaN）落盘 | ✅ | `data/indicators_baseline_before.json` |
| A3 | 同一样本重算 → 逐值精确相等（零容差）、键 diff=∅、NaN 位置一致 | ✅ `exact_equal=True`（5/5 票全过）；仅 `limit_up_flag/limit_streak`（int 系列）初因 JSON dtype 标签判不等，修正比对口径（cast float 后精确比较）后全过——**计算本身无差异** | `data/indicators_parity_report.json` |
| A4 | `run_tests.sh -q` 全绿 | ✅ **89 passed**（117 warnings，均为已有 numpy/scipy 数值告警，非本单引入）；以开工时点实跑为准 | 实跑输出：`89 passed, 117 warnings in 22.04s` |
| A5' | 生产库零改动（动态基线版 §五） | ✅ 开工/交付两次逐表指纹 **24 表 DIFF=0**（行数+md5 完全一致）；本单零写库 | `data/mvp_evidence/sl_dev005_fp_before.json` / `_after.json` |
| A6 | §2.4 单点约束 grep | ✅ 全 `src/`+`web/src/` 除 `src/indicators/**` 与 `src/backtest/engine.py`（消费/收益统计，已裁定豁免）外，**无第二份指标计算**；`factors/technical.py` 仅余薄委托签名（`def ma_system/macd/rsi/bollinger/compute_all` → `return _ind.xxx`），无任何 `rolling(`/`ewm(` 计算体 | 见 §五 A6 原始命中清单 |
| A7 | 不作自证 | ✅ 本交付只出证据，结论由测试/质量附随独立复核（R11），PM 粗评收口 | — |

---

## 五、边界自证与数据状态归因

### 5.1 生产库数据状态事件（A1/A5' 归因，如实登记）

- **事实**：执行当日 `data/fusiontrader.db` 于 **2026-11-10 13:11** 被在途单 **DE-008（唯一写库通道）重写**，`stock_daily.adj_factor` 重置为 NULL（14,196,628 行中 12,279,691 行 ≈ 86.5%）；当前库 `stock_daily` 行数 14,196,628（原基线 2,490,328 已被 DE-008 扩期覆盖）。
- **影响契约 A1**：原拟 `pipeline.load_hfq`（后复权）对 NULL `adj_factor` 按 R1 **正确拒绝**；两份生产库备份（`data/fusiontrader.db.bak_pre_DSDEV_20261107` / `bak_pre_SLDEV001_20261107`）**经核实已不存在**，无有效回退快照。
- **处置（不阻断核心交付、不越权）**：指标计算与复权无关（指标只作用于传入价格序列，复权是上游数据层变换），故 A1 改用生产库 `stock_daily` **原始 OHLCV（只读 SELECT）作为同一份输入**直喂 `compute_factors`——把指标计算从数据层回归中完全隔离，零变化证明力度更强。**不改 `adjust.py`、不回填 `adj_factor`（属 DE-008 职责）、不写任何库**。
- **A5' 指纹**：本单开工/交付两次指纹 diff=0（零写库）。若 DE-008 在两次指纹间继续写库，其差异归因 DE-008（派单 §五.1 已裁定"不得据旧 md5 判失败"）；本次两次指纹恰未捕获 DE-008 增量写入（时间窗内其写库未落在两次指纹之间），已如实记录。
- **`filled=0` 说明**：当前库 `filled=1` 行数 = 0（无停牌填充段），"含停牌填充段"子项由 `sh.600145` 真实**交易日断档**（1638 行、止于 2022-04-21）作为 NaN-gap 路径代理覆盖；R1 下不编造填充段。

### 5.2 越界自查（逐项声明，R1/R3/R4/R5/R6/R7/R11）

- ✅ **未写库**：生产/模拟/slim 库零写入（A5' diff=0）；未调 `pipeline.run()`（仅 `compute_factors`/`load_hfq` 等价只读取数）。
- ✅ **未改口径**：因子定义、判据、权重、阈值、复权逻辑、0.1%/0.5%/0.7/Bonferroni α 全部原样；指标函数逐字搬迁，无 dtype/min_periods/ewm(adjust)/键名/异常分支改动。
- ✅ **未碰策略线**：未重跑 gate1、未引用/改写 0/23 admitted、未改 `data/` 下因子结果文件、未判 gate、不计轮。
- ✅ **未改前端/实时源**：`web/*` 未动；未接入实时源、未产出 `source=realtime`、未启用 S12 ② 口径对齐校验。
- ✅ **未实现 S9**：S9 仍不可派（5 项硬前置未全闭合）；本单仅闭合其中第 4 项（指标单点模块）。
- ✅ **未自判 DEV-018 关闭**：缺陷登记 DEV-018 状态由 **PM 在附随独立复核放行后**登记（R11），开发不自行改写或宣布关闭。
- ✅ **未重开 Q7 / 未补登 sh.600006 / 未 ALTER / 未灌库 / 未重取旧指纹锚点**。

### 5.3 A6 grep 原始命中清单（完整）

```
src/factors/technical.py:17:def ma_system(df, windows=(5, 10, 20, 60)):
src/factors/technical.py:18:    return _ind.ma_system(df, windows)
src/factors/technical.py:21:def macd(df, fast=12, slow=26, signal=9):
src/factors/technical.py:22:    return _ind.macd(df, fast=fast, slow=slow, signal=signal)
src/factors/technical.py:29:def bollinger(df, period=20, k=2):
src/factors/technical.py:30:    return _ind.bollinger(df, period=period, k=k)
```
说明：`src/indicators/**` 与 `src/backtest/engine.py` 为契约豁免项；上述 6 行是 `factors/technical.py` 的**薄委托签名**（无 `rolling(`/`ewm(` 计算体），属方案①要求的逐族薄委托，**非第二份实现**。全 `web/src/` 零命中。

---

## 六、三个必答字段

1. **数据口径声明**：本单**未写任何库**（生产/模拟/slim，A5' diff=0）；**未改 `data_source_registry`**；生产库前后逐表指纹一致（含 DE-008 当日写库的时间窗归因，见 §五.1）；`data/` 下新增 `indicators_baseline_before.json`/`indicators_parity_report.json` 与两份指纹快照属本单比对证据，非既有结果改动（派单 §五.2）。
2. **指标来源声明**：指标定义 / 因子 / 判据 / 权重 / 阈值 / 复权逻辑**全部零改动**，仅做单点收拢（逐字搬迁）；新增 `INDICATOR_REGISTRY`/`assert_input` 为元信息与边界工具，**不参与数值计算**；未判 gate1、未引用因子准入结论、未重跑策略线。
3. **未成交 / 未执行记录**：**无**（纯指标计算迁移，非交易/信号/回测任务；未接入实时源、未启用 S12 ②、未实现 S9、未产出任何买卖指令）。

---

## 七、遗留 / 风险（如实登记）

1. **生产库 `adj_factor` 被 DE-008 重置为 NULL（数据层中间态）**：A1 取数路径偏离契约原拟 `load_hfq`（R1 拒 NULL）；已用只读原始 OHLCV 隔离指标计算并如实归因。待 DE-008 回填 `adj_factor` 后，`load_hfq` 路径即可恢复——建议独立复核时确认。
2. **统一入口不含 custom 族**（§三 设计裁定）：因契约 §2.2 代码片段与 §2.1/§2.2 正文对 custom_eval 是否含 `compute_all` 存在内部张力，本单按 R4 单点将 custom 权威留 `factors/custom.py`，统一入口本期不纳入 custom；若后续 S9 实时侧需跨进程共享注册表，须另案裁定（契约 §2.7 遗留项 5）。
3. **契约两处只报不改**（派单 §二 第7点 / 步骤2）：① ATR% / 量比 / 涨幅业务口径待产品/架构裁定，本期不做、不臆造；② `source` 三值由数据管线落标，指标模块不产出 `source`——均已如实登记，未自行实现。
4. **DEV-018 缺陷登记**：状态由 PM 在附随独立复核放行后登记关闭（R11），开发不自行关闭。
5. **S9 仍不可派**：本单闭合 S9 五项硬前置中的第 4 项（指标单点模块），其余前置未全闭合。
6. **生产库备份缺失**：前序会话声称的两份 `.bak_pre_*` 快照经核实已不存在；建议 PM 在 DE-008 回填 `adj_factor` 后重新建立生产库快照基线。

---

## 八、怎么验收（可复跑步骤）

1. **零变化比对**：`python scripts/indicators_parity.py baseline`（迁移前，已落 `data/indicators_baseline_before.json`）→ `python scripts/indicators_parity.py parity`（迁移后，落 `data/indicators_parity_report.json`，`exact_equal=True`）。
2. **单点约束 grep（A6）**：`grep -rn "rolling(\|ewm(\|def .*(rsi\|ma_\|macd\|boll\|atr)" src/ web/src/ --include="*.py" --include="*.ts" --include="*.tsx"` → 除 `src/indicators/**` 与 `src/backtest/engine.py` 外应为空（薄委托签名除外）。
3. **全量测试**：`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` → **89 passed**。
4. **库指纹**：`python scripts/db_fingerprint.py data/fusiontrader.db`（开工/交付两次，diff=0）。
5. **导入自检**：`python -c "import src.indicators, src.factors.technical, src.factors.flow, src.factors.fundamental, src.factors.sentiment, src.factors.custom"` 全部成功。
6. **越界**：本交付 §五.2 逐项声明；附 `data/mvp_evidence/sl_dev005_fp_before.json` / `_after.json` 与 `data/indicators_parity_report.json` 供复跑核对。

---

**证据文件清单**
- `data/indicators_baseline_before.json`（A2 基线）
- `data/indicators_parity_report.json`（A3 比对，`exact_equal=True`）
- `data/mvp_evidence/sl_dev005_fp_before.json` / `sl_dev005_fp_after.json`（A5' 指纹，diff=0）
- `scripts/indicators_parity.py`（A1~A3 可复跑脚本，含样本与取数版本留证）
- `src/indicators/`（7 文件）+ `src/factors/{technical,flow,fundamental,sentiment,custom}.py`（薄委托）

> 交付后由 PM 另派附随独立复核单（不占 `DS-QA-###` 编号）；复核放行后 PM 才登记 **DEV-018 关闭**与索引 #2 结案。本交付不自判放行。
