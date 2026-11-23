# 复核报告 · SL-DEV-010 · A6 两融主线深挖（独立复核 · 测试/质量）

> **产出会话：测试/质量（真独立会话，非 PM/守门人自兼、非本项目编排的子代理）**
> **被复核交付**：`虚拟团队/流转/交付-SL-DEV-010-A6两融主线深挖-开发.md`（开发 2026-11-14 00:5x）
> **派单**：`虚拟团队/流转/派单-SL-DEV-010-A6两融主线深挖-开发.md`（#162，2026-11-13 23:42）
> **复核时间**：2026-11-14 09:3x（晚于派单 23:42 与交付 00:5x，R11 时序满足）
> **复核方式**：只读重跑 `data/sl-dev010/` 产物 JSON + 只读诊断脚本 + 只读 grep/mtime 核验；**未重跑 `lock.py`/`prototype_sl010.py` 全量评估**（保护 ledger 时间戳 00:01:35 不被覆盖），未跑 IC、未写 registry、未判 gate、未改任何代码/库/交付件/派单/粗评。
> **解释器**：`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`（禁止裸 `python`，PATH 默认 3.13 缺依赖）
> **关键声明**：**不采信 01:0x 自审报告、不采信开发自述、不采信 PM 粗评结论**，本报告全部基于自行重跑。

---

## 一、复核结论：**有条件通过（Conditional Pass）**

派单 §三 **六项验收标准全部实质性满足**，开发交付的数字**自洽、可复现、零漂移**；PM 粗评点名的 **4 个重点（D1 秩亏归因 / D4 嵌套子集 / 与 008 差异归因 / 零越权）经独立重跑全部成立**。但发现 **2 个非阻断缺陷（B1 数字高估、B2 src 自述过期）**，其中 B2 使"零越权·不改 src"一条**在复核当下无法独立复现**，需守门人做一次并行会话归因后方可正式关闭——故不给"无条件通过"。

> **本复核不构成 gate 判定，也不改变交付结论的定位**：A6 方向为真、长持有期更显著，但 0/36 入围（|ICIR|≤0.42<0.5），"稀疏 margin 初步假设、待 DS-DE-043 连续逐日重跑"的定性**正确且已首屏声明**。

---

## 二、逐项验收判据表（对齐派单 §三 六项）

| # | 验收项 | 通过标准（派单 §三） | 测试/质量独立实测 | 结论 |
|---|---|---|---|---|
| 1 | 网格预锁 | `trials_ledger.json` 含 36 格、时间戳早于结果、locked=true | ledger `matrix_cells_count=36`、36 格全枚举；`locked_before_evaluation=true`；ledger `generated_at=00:01:35` **早于**首个结果 `candidate_results.generated_at=00:20:48`（锁早 19 分钟）；`prototype_sl010.main()` 启动即校验 `ledger.matrix_cells == 代码常量 want_cells`，不等则 `raise RuntimeError` 拒跑 | ✅ 通过 |
| 2 | 全格产出 | 36 格齐全、无遗漏、无事后增格 | `candidate_results.cells` = 36 键，与 ledger `matrix_cells` 逐字相同；`summary.n_computed=36`、`n_insufficient=0`；`run.log` 打印 36 行全列示 | ✅ 通过 |
| 3 | 多重检验诚实 | Bonferroni 分母=36 已用；36 格全列示 | `bonferroni.n=36`、`alpha_adjusted=0.05/36=0.001389`；**独立重算 `sig_bonf36` 计数=13**（与交付/JSON 一致）；交付 §一 表格 **36 行全列**（含 23 个不过线格），无挑格；另附 0.003125 / 0.0125 参照线 | ✅ 通过 |
| 4 | 零越权 | 只读、不写库、不改 src、不发预注册、不判 gate、不触样本外 | `grep alpha158 data/sl-dev010/*.py` 仅 4 处**声明性字段/文档串**（`no_alpha158:True`/`touched_alpha158:False`/docstring），**无 import、无计算路径**；`custom_factor_registry` 当前 **0 行**；`zero_write_evidence.boundary` 全 false；5 个脚本 `write_sql_hits=[]`、生产库连接均 `mode=ro`；fingerprint 28 表零改动。**例外见缺陷 B2**（src 两文件在派单后被并行会话改动，使"不改 src"自述当下不可复现） | ⚠️ 有条件通过（B2） |
| 5 | 零改动证明 | `fingerprint_diff.json` 28 表 zero_change；`zero_write_evidence.json` 生产库未写 | `fingerprint_diff`: `before=28/after=28/changed_tables=[]/zero_change=true`；`zero_write_evidence`: `wrote_production_db=false`、`custom_factor_registry_rows=0`、`stock_daily` 最大交易日仍 `2026-11-06`、生产库 mtime `2026-11-13 20:02:25`（早于派单） | ✅ 通过 |
| 6 | 局限声明 | 首屏明示稀疏 margin + 待 DS-DE-043 | 交付首屏标签 + `candidate_results.caveat_first_screen` + `trials_ledger.caveat` **三重声明**；§八给出连续数据重跑清单 | ✅ 通过 |

---

## 三、PM 粗评点名 4 个重点的独立核查证据

### 重点 1 · 秩亏归因（D1）—— 独立复现，成立；但"回 ~167"高估

**方法**：写只读诊断脚本（放系统临时目录 `C:/Users/Administrator/AppData/Local/Temp/d1_rank_check.py`，不进仓库、不写库/ledger、不算 IC），复用 `_pools_cache.pkl` 避免重建池，**逐期复刻 `preprocess._ols_residual` 的联合设计矩阵**（`[1, log_mv, 行业哑变量(drop_first)]`），对三频每一期判 `matrix_rank(X[ok]) < X.shape[1]`，并统计零方差哑变量列数、单例行业数、以及"丢弃零方差列后是否恢复满秩"。

**独立实测结果**（与交付 §四 比对）：

| 频率 | 交付称秩亏期 | **独立重算秩亏期** | 交付称剔期合计 | 独立分类（pool_too_small_or_empty / 秩亏 / ok） |
|---|---|---|---|---|
| daily | 79 | **79** ✅ | 109 | 30 / **79** / 488（=597） |
| weekly | 20 | **20** ✅ | 29 | 9 / **20** / 138（=167） |
| monthly | 31 | **31** ✅ | 41 | 10 / **31** / 158（=199） |

**根因确认**：
- 全部秩亏期 **`zero_dummy_cols ≥ 1` 恒成立**（每期至少 1 个哑变量列在 `ok` 子集内整列为 0）；
- 典型样本：`T=2011-03-21, rank=36, n_cols=37, n_singleton_ind=20`；`T=2011-02-24, rank=37, n_cols=38, n_singleton_ind=19`——**秩亏列数 = 单例行业（该行业仅 1 只票）被剔后整列归零**，与交付"某行业仅 1 只票且该行被剔→哑变量整列归零→rank<n_cols"**逐字吻合**；
- **`rankdef_all_recoverable = true`（三频全部）**：丢弃零方差哑变量列后 `matrix_rank` 恢复满秩。**确证这是"可修的数值实现问题"，非数据缺失**。

**对开发两点定性的裁定**：
1. "可修数值实现问题（丢零方差列）"——**定性正确**，独立复现支持；
2. "修后 weekly 可回到 ~167 期"——**方向对、但数字高估**。独立测算 `projected_valid_if_fixed`：weekly = **138 + 20 = 158**，daily = 488 + 79 = **567**，monthly = 158 + 31 = **189**。weekly 的另 9 期是 `pool_too_small_or_empty`（池为空/过小，与秩亏无关、丢零列不可修），**故 weekly 上限是 ~158，不是 ~167**。→ 记为**缺陷 B1**（非阻断）。

### 重点 2 · 嵌套子集（D4）—— 独立验证，全部成立

**方法**：直接读 `candidate_results.reb_overlap` + `periods_by_freq`，独立校验子集关系与次数/年，并复核 Bonferroni 方向。

| 命题 | 交付称 | **独立实测** | 结论 |
|---|---|---|---|
| weekly ⊂ daily | 167 ⊂ 597 | `weekly_in_daily=167` = weekly 总数 167（**全嵌套**） | ✅ |
| monthly ⊂ daily | 199 ⊂ 597 | `monthly_in_daily=199` = monthly 总数 199（**全嵌套**） | ✅ |
| 三频并集 = daily | 597 | `union=597` = daily 总数 597 | ✅ |
| weekly 比月度稀疏 | 10.1 < 12.0 次/年 | `per_year: daily 36.0 / weekly 10.1 / monthly 12.0`，weekly(10.1) **<** monthly(12.0) | ✅ |
| 36 格不独立 → Bonferroni 按 36 偏保守 | 方向正确 | weekly/monthly 全嵌套于 daily、并集=daily，三频**共用同一批调仓日**→格间检验统计量正相关→按 36 校正**只会更严、不会放宽**，方向正确 | ✅ |

### 重点 3 · 与 SL-DEV-008 数字差异归因 —— 成立，非口径漂移

**方法**：独立读 `data/sl-dev008/candidate_results.json`（不信交付转述）取出 008 同格数字与其池定义；用 `t ≈ |ICIR|·√(n−1)` 做反事实分解。

| 口径 | 池 | \|ICIR\| | \|t\| | n | 独立取数 |
|---|---|---|---|---|---|
| 008 `A6_buy_to_balance` weekly·5日 | `full_market_mv30` | 0.2559 | 3.3072 | 167/167 | ✅ 与交付一致 |
| 010 `weekly\|V0\|h5` | `research_universe_v1`（严格池） | 0.2365 | 2.778 | 138/167 | ✅ |

**归因验证**：
- **池确已变更**：008 用 `full_market_mv30`，010 用 `research_universe_v1` → 兑现交付"池更严"归因。
- **两单各自满足同一 t↔ICIR↔n 关系**：008 `0.2559·√166=3.297`（实际 3.307）、010 `0.2365·√137=2.768`（实际 2.778），**两者相对同一公式的偏差均 <0.01** → 口径连续、无漂移迹象。
- **ICIR 降幅 0.0194**，落在交付所引 SL-DEV-007 D1"严格池使 |ICIR| 降 0.001~0.019"区间上沿，**量级吻合**。
- **反事实分解**：仅降 n（167→138，池不变）→ t≈2.995；仅降 ICIR（n 不变）→ t≈3.047；两者叠加 → t≈2.768 ≈ 实际 2.778。**t 从 3.31→2.78 由"池更严 + fail-closed 剔 29 期"共同解释，归因充分**。
- 故交付"两者 p 值不可直接对比、可比的是方向与量级"的提醒**正确**。

### 重点 4 · 零越权 —— 实质通过；src mtime 一条因并行会话不可复现（B2）

| 检查 | 命令/来源 | 结果 |
|---|---|---|
| 未 import/未计算 alpha158 | `grep -n alpha158 data/sl-dev010/*.py` | 仅 4 处：`lock.py:237 no_alpha158:True`、`prototype_sl010.py:19`(docstring)、`prototype_sl010.py:463`(note 字段)、`verify_zero_write.py:108 touched_alpha158:False`。**无 import 语句、无计算调用** ✅ |
| 不改 src | `find src -name "*.py" -newermt "2026-11-13 23:42"` | **2 文件在派单后被改**：`alpha158_registry.py`@00:59:43、`factors/__init__.py`@00:59:48 ⚠️（见 B2） |
| 不写 registry | 只读查 `custom_factor_registry` 行数 | **0 行** ✅ |
| 不写生产库 | `fingerprint_diff` / `zero_write_evidence` | 28 表 `zero_change=true`、`changed_tables=[]`、`wrote_production_db=false` ✅ |
| 不发预注册/不判 gate/不触样本外 | `zero_write_evidence.boundary` | `issued_preregistration/judged_gate/touched_oos` 均 `false`；`evaluation_scope.oos_sealed=true`、`in_sample_only=true` ✅ |

**B2 归因判定（测试/质量意见）**：两处改动发生在 **00:59:43/48**，晚于交付(00:5x)与零写取证(00:51:32)，且 SL-DEV-010 的 5 个脚本 `write_sql_hits=[]`、无任何 src 写路径、其执行窗口(00:01~00:51)也早于 00:59。文件名（`alpha158_registry.py`/`__init__.py`）指向 **alpha158 架构线**，与派单"158 因子禁入 IC"的隔离要求一致。**故判定为并行 alpha158 会话所致，非本单越权**；但这使交付 §七"src 未改、最新 mtime 23:10 < 23:42"的**自述在复核当下已过期、无法独立复现**。→ 建议：守门人正式受理前，向 alpha158 架构会话确认 00:59 那次提交归属，即可关闭 B2（**非阻断，不推翻任何结论**）。

---

## 四、数字自洽抽验

### 4.1 §一 36 格表格 vs `candidate_results.json`（抽 6 格，覆盖头部/中位/尾部/正值格）

| 格 | 交付 §一 (\|ICIR\|/\|t\|/p/n有效/n总/剔/sig36) | 独立比对 JSON | 结论 |
|---|---|---|---|
| `weekly\|V0\|h20` | 0.4197 / 4.913 / 2.54e-06 / 137 / 167 / 29 / ✓ | 全等 | ✅ |
| `daily\|V3\|h20` | 0.3941 / 8.679 / 6.1e-17 / 485 / 597 / 109 / ✓ | 全等 | ✅ |
| `daily\|V0\|h5` | 0.2416 / 5.336 / 1.46e-07 / 488 / 597 / 109 / ✓ | 全等 | ✅ |
| `weekly\|V0\|h5` | 0.2365 / 2.778 / 6.23e-03 / 138 / 167 / 29 / ✗ | 全等 | ✅ |
| `monthly\|V2\|h20` | 0.0485 / 0.606 / 5.46e-01 / 156 / 199 / 42 / ✗ | 全等 | ✅ |
| `monthly\|V1\|h5` | 0.0094 / 0.118 / 9.06e-01 / 158 / 199 / 41 / ✗ | 全等 | ✅ |

`abs_icir` 容差 5e-5、`abs_t` 容差 5e-3、`p` 相对误差 <2%——**6 格全部一致**。

### 4.2 IC 符号统计（逐格核，未简化为"全负"）

| 交付称 | **独立重算** | 结论 |
|---|---|---|
| 18 个水平值格(V0/V3)全负 | 水平值格 18 个，负 **18**，`全负=True` | ✅ |
| V1/V2 共 18 格 = 14 负 4 正 | 动量/z 格 18 个，负 **14**、正 **4** | ✅ |
| 合计 32/36 负 | 负 **32** / 36 | ✅ |
| 4 正值全落 monthly、量级微弱、全不显著 | `monthly\|V1\|h5 +0.0094`、`h10 +0.0387`、`h20 +0.0443`、`monthly\|V2\|h10 +0.0466`；\|ICIR\| max **0.0466**；`sig36` 全 **False** | ✅ |

### 4.3 零漂移（主跑 vs `_rerun/`）

`candidate_results.json`（00:20:48）vs `_rerun/candidate_results.json`（00:46:06）：剥离 `generated_at` 后 **逐字段全等，逐格逐字段差异数 = 0**。结构性原因成立——输入是冻结 parquet `data/sl-dev005/margin_em_daily.parquet`（mtime 11-13 12:33、597 天、932,500 行），非实时库。✅

### 4.4 关键计数汇总（独立重算 vs 交付）

| 项 | 交付 | 独立重算 |
|---|---|---|
| sig@Bonferroni(36)=0.001389 | 13 | **13** ✅ |
| 入围(\|ICIR\|>0.5 且 \|t\|>2) | 0 | **0** ✅ |
| n_computed / n_insufficient | 36 / 0 | **36 / 0** ✅ |
| 最高 \|ICIR\| | 0.4197 (`weekly\|V0\|h20`) | **0.4197** ✅ |
| best_by_abs_t | — | `daily\|V3\|h20`（\|t\|=8.679）✅ |

---

## 五、可复跑命令与输出（只读，未覆盖 ledger / 未跑全量评估）

```bash
P="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"   # 禁裸 python（PATH 3.13 缺依赖）
cd "D:/文档/WorkBuddy/FusionTrader"

# 1) 预锁/全格/计数/嵌套/零漂移/IC符号/§一抽验 —— 只读 JSON 比对（本复核主用）
$P -c "import json; d=json.load(open('data/sl-dev010/candidate_results.json',encoding='utf-8')); \
  print(len(d['cells']), d['summary'], d['reb_overlap'], d['bonferroni'])"

# 2) 主跑 vs _rerun 零漂移
$P -c "import json; a=json.load(open('data/sl-dev010/candidate_results.json',encoding='utf-8')); \
  b=json.load(open('data/sl-dev010/_rerun/candidate_results.json',encoding='utf-8')); \
  print({k:(a['cells'][k]==b['cells'][k]) for k in a['cells']})"

# 3) 零越权 grep
grep -n "alpha158" data/sl-dev010/*.py          # 仅声明性字段
find src -name "*.py" -newermt "2026-11-13 23:42"   # → B2 两文件

# 4) D1 秩亏归因（只读诊断，复用 _pools_cache.pkl，不算 IC）
$P "C:/Users/Administrator/AppData/Local/Temp/d1_rank_check.py"

# 5) 008 同格数字独立取数
$P -c "import json; c=json.load(open('data/sl-dev008/candidate_results.json',encoding='utf-8'))['candidates']['V4']['A6_buy_to_balance']; print(c['icir'],c['t_value'],c['cross_section_periods'],c['pool'])"
```

**关键输出摘录**：`sig36=13 shortlist=0`；`weekly_in_daily=167 / monthly_in_daily=199 / union=597 / per_year{daily:36.0,weekly:10.1,monthly:12.0}`；零漂移 `逐格逐字段差异数=0`；D1 `daily 秩亏=79 / weekly=20 / monthly=31`，`rankdef_all_recoverable=true`，`projected_valid_if_fixed{daily:567,weekly:158,monthly:189}`；008 `icir=-0.2559 t=-3.3072 n=167 pool=full_market_mv30`；`custom_factor_registry=0 行`。

---

## 六、缺陷清单

| # | 缺陷 | 严重度 | 是否阻断 | 处置建议 |
|---|---|---|---|---|
| **B1** | 交付 §四.1/§六 称"修 D1 后 weekly 可从 138 回到**约 167** 期"，**数字高估**。独立测算：修秩亏仅回收 20 期→**158**；另 9 期是 `pool_too_small_or_empty`（池空/过小，丢零列不可修）。daily 上限 ~567、monthly ~189（同因 pool_too_small 残留）。方向（可修、回收显著）正确，仅 weekly 终点数字偏乐观。 | 低（记录性偏差，不影响"D1 值得修"的结论） | **否** | 后续 D1 修复单把 weekly 预期改为 **~158**（daily ~567 / monthly ~189），并注明残留 pool_too_small 期不可回收 |
| **B2** | 交付 §七 + `zero_write_evidence.src_integrity` 称"src 未改、最新 mtime 23:10 < 派单 23:42"。**复核当下不可复现**：`alpha158_registry.py`@00:59:43、`factors/__init__.py`@00:59:48 在派单后被改。**判定为并行 alpha158 架构会话所致、非本单越权**（改动晚于本单执行窗口 00:01~00:51、本单脚本 `write_sql_hits=[]`、无 src 写路径）。 | 中（证据时效性，非实质越权） | **否**（不推翻结论） | 守门人正式受理前向 alpha158 架构会话确认 00:59 提交归属；确认与本单无关即可关闭。本复核不据此判"越权" |

> 无阻断缺陷。无"数字造假 / 挑格 / 事后增格 / 写库 / 判 gate"类严重违规。

---

## 七、复核者备注

1. 本复核**只读**：未重跑 `lock.py`/`prototype_sl010.py` 全量评估（保护 ledger 时间戳 00:01:35 不被覆盖、避免 15 分钟重算），未跑 IC、未写 registry、未判 gate、未改 src/交付/派单/粗评/任何库。D1 诊断脚本落在系统临时目录、**未进仓库**。
2. 验收项 4 因 B2 给"有条件通过"，其余 5 项给"通过"。**六项均无实质违规**；B1/B2 均非阻断。
3. 对交付核心结论（A6 方向为真、持有期越长越强、分母无关、0/36 入围、待 DS-DE-043 重跑）——**独立复核支持，无需修订**；仅 B1 的 weekly 期数预期需下调。
4. 唯一需守门人补一步动作的是 B2 的并行会话归因；补齐后本单可从"有条件通过"转为"通过"。

---

**复核人**：测试/质量（真独立复核会话）　|　**结论**：有条件通过（B1/B2 非阻断）
**落盘**：`虚拟团队/流转/复核报告-SL-DEV-010-A6两融深挖-独立复核-测试质量.md`