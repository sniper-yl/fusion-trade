# 复核报告 · DS-QA-049 · 独立复核 DS-DE-119（抽查机制制度化 · 月度自动告警作业落地）（测试/质量）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件/脚本）
> **复核单**：`派单-DS-QA-049-独立复核-DS-DE-119抽查机制制度化月度作业-测试质量.md`（派单-DS-DE-119 mtime 2026-11-20 17:47:47）
> **复核对象**：`交付-DS-DE-119-抽查机制制度化月度自动告警作业落地-数据工程.md`（mtime 2026-11-21 19:45:45）+ `scripts/dsde119_monthly_spotcheck.py` + `data/dsde119/` 全证据 + Windows 计划任务实况
> **取证隔离**：`data/dsqa049/`（`qa_verify.py` + `qa_evidence.json` + `task_state_measured.json`，全程只读，不改交付件/脚本/台账/生产库/计划任务）
> **结论定级**：**PASS_WITH_CAVEAT（作业建成与 V1~V8 机制真实 · V8 差异字段描述不准 · 首跑失败未披露 · 缓存无 TTL 风险）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单-DS-DE-119（11-20 17:47:47）< 脚本/证据（11-21 19:3x~19:43）< 交付 19:45:45 < 派单-DS-QA-049 19:5x < 本报告 20:2x | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | `data/dsqa049/qa_verify.py` 一键重跑输出 `qa_evidence.json`；计划任务实况由 PowerShell 独立导出 | ✅ |

**独立重跑命令**：
```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
$PY data/dsqa049/qa_verify.py
# 输出 data/dsqa049/qa_evidence.json
```

**取证隔离说明**：
- 独立进程 NeoData 可达性由**我自己的子进程**（`subprocess` + 剥 `CODEBUDDY_MCP_CONFIG`）于 2026-11-21 20:14:39 真实调用产出（`circulating_shares=1250081601`、`query_time=2026-11-21 20:14:39`），未引用交付件 `precheck_probe.json`。
- 计划任务实况由 PowerShell 工具独立导出 `task_state_measured.json`，未采信交付件 XML 摘要。
- V8 一致性由我编写的递归 diff 脚本对 5 份 `run_*.json` 逐字段比对产出。

---

## 一、常规七项复核

### 项1 · 开工前置自检 5 项 —— PASS

`data/dsde119/precheck.json` 独立读取：`verdict=ALL_GREEN`、`proceed=true`，5 项状态全 `GREEN`：

| # | 自检项 | 状态 | 独立核实 |
|---|---|---|---|
| 1 | 抽查源凭证持久化 + 独立进程可达 | GREEN | ✅ 凭证落 `config/neodata_connector.json`；**我独立复现**：剥 env 后子进程 jsonrpc 返回 `http 200`、`600519.SH circulating_shares=1250081601`、`query_time=2026-11-21 20:14:39`（秒级） |
| 2 | connectivity 双验 | GREEN | ✅ http=200 + `query_time` 秒级 + `metadata.timestamp` 齐备 |
| 3 | 阈值 0.1% 一致 | GREEN | ✅ 代码 `REL_THRESHOLD = 0.001` 硬编码（独立核验） |
| 4 | 只读边界 | GREEN | ✅ 代码 `mode=ro`（独立核验） |
| 5 | 不依赖 DS-DE-118 | GREEN | ✅ 独立作业，`data/dsde118/` 未动 |

**判定**：PASS。DS-DE-116 同型崩溃风险（会话环境变量依赖）已实测消除。

---

### 项2 · R1~R6 实现 —— PASS

代码级独立核查（`scripts/dsde119_monthly_spotcheck.py`）：

| 要求 | 代码实测 | 判定 |
|---|---|---|
| R1 范围：两抽查单作业编排 | `spotcheck_adjust()`（local_tdx adj_factor vs sina hfq-factor）+ `spotcheck_mktcap()`（东财 daily_market_cap vs **NeoData MCP market_cap**） | ✅ 源已按 SL-214 R1 改 NeoData |
| R2 月度触发 + 脚本内门槛 | Windows Daily 触发器 + `should_run_monthly()` + `last_run_month.txt` | ✅ |
| R3 留痕 run_/audit_/error_ | `run_{ts}.json` / `audit_{ts}.json` / 全局异常写 `error_{ts}.json`（含 `stack_trace`） | ✅（附 CAVEAT-3：per_code 级 ERROR 不产 error_ 文件） |
| R4 告警 | `[ALERT] AUDIT N 项差异>0.1%，已留痕 audit_*.json` + stdout 摘要 | ✅ |
| R5 口径 0.1% 硬编码 | `REL_THRESHOLD = 0.001` | ✅ 未放宽 |
| R5 禁造数 | **精确核验**：无 `import random`、无 `random.xxx(`、无 `def simulate`/`simulate*(`；`simulate` 一词仅出现在 **代码注释**（L22「无 random/simulate」） | ✅ 零造数 |
| R5 禁写「双源交叉验证通过」 | `pm088_declaration` 字段显式声明「复权/流通均为单源+定期外部抽查，非双源互验，禁写『双源交叉验证通过』」；全文无该表述作为结论 | ✅ PM-088 合规 |
| R6 只读 | `mode=ro`；**代码零写 SQL**（无 `INSERT INTO`/`UPDATE`/`DELETE FROM`/`CREATE TABLE`/`DROP TABLE`） | ✅ 只写 data/ 留痕 |

**判定**：PASS。

---

### 项3 · V8 一致性（核心主张）—— PASS（数据值层面），但差异字段描述不准确

**我做的是递归全字段 diff**（非仅 summary 比对），结果如下。

#### 手动基线 `run_193726` vs 独立进程 `run_194033`

| 维度 | 独立实测 |
|---|---|
| **差异字段总数** | **15 处** |
| **业务数据值差异** | **0 处** |
| 差异字段分布 | `ext_query_time` × 12（12 只标的的 NeoData 查询时刻）、`as_of` × 1、`ts` × 1、`trigger_mode` × 1 |
| summary | 双方均 `compared=10 / audit=2 / not_run=0 / errors=0 / total_codes=12` |
| 选取标的 | 12 只完全相同（`selection.codes` 逐项一致） |
| AUDIT 明细 | 双方均 sh.688237 `rel=0.003125`、sz.002881 `rel=0.179721`，逐值相同 |
| 复权事件匹配 | `events_main/events_external/events_matched` 及 `matched_events_detail` 逐值相同 |

#### 交叉验证（我额外做的两组）

| 对比 | 差异总数 | 非元数据差异 |
|---|---|---|
| 手动 vs 独立进程（force） | 15 | **0** |
| 手动 vs 真计划任务 `run_194333` | 15 | **0** |
| 独立进程（force） vs 真计划任务 | 14 | **0** |

**结论：业务数据值零差异，V8「自动跑 = 手动跑」在数据层面成立且经三组交叉验证。**

#### 但差异字段描述三方均不准确

| 来源 | 声称的差异 | 实测 |
|---|---|---|
| 交付件 §四 V8 | 「**唯一差异** `ext_query_time`」 | 15 处：ext_query_time×12 + as_of + ts + trigger_mode |
| PM 粗评 | 「差异仅 `as_of` + `trigger_mode` **两处**」 | 同样遗漏 ts 与 12 处 ext_query_time |
| 我的实测 | **15 处差异，全部为时间戳/触发模式类元数据，业务数据值 0 差异** | — |

**性质判定：表述不严谨，非造假。** 交付件所称「唯一差异 ext_query_time」应理解为「唯一**非显而易见**的差异」——`ts`/`as_of` 是运行时刻必然不同、`trigger_mode` 是 V8 对比的自变量本身，这三者属"设计上就不同"；但严格来说交付件与 PM 粗评的措辞都不完整。

**裁定（回应关注点①）：不影响一致性结论。** 15 处差异**无一涉及业务数值**（股本、市值、复权因子、rel_diff、AUDIT 判定全部逐值相同），一致性结论成立。

**建议更正**：交付件 §四 V8 改为「**15 处差异，全部为运行时刻（ts/as_of）、NeoData 查询时刻（ext_query_time×12）、触发模式（trigger_mode）三类元数据；业务数据值零差异**」。

---

### 项4 · 首跑 errors=12 说明 —— **基线确实干净，但披露不充分**

| 核查项 | 独立实测 |
|---|---|
| 首跑 `run_193614` summary | `compared=10 / audit=2 / not_run=0 / **errors=12** / total_codes=12` |
| 首跑 adjust ERROR 数 | **12/12**（全部标的） |
| 错误原因（去重） | 仅一条：`No module named 'akshare'` |
| 基线 `run_193726` summary | `errors=0` |
| 基线 adjust 状态 | 12/12 全部成功（`COMPARED`） |
| sina 缓存生成时刻 | 19:37:47 ~ 19:38:08（对应 `run_193726` 的执行窗口，证明该轮真实调用了 akshare 并落缓存） |

**架构层面可解释**：`sina_factors()` 内 `import akshare as ak`，用 PATH 裸 python（3.13，无 akshare）时 import 失败 → 被 `spotcheck_adjust` 外层 `except` 捕获 → 记 `status=ERROR` → 累加 `summary.errors`。改用项目解释器 `pythoncore-3.14-64`（含 akshare）后即正常。

**裁定（回应关注点②）：**

1. **最终基线确实干净** —— ✅ 确认。`run_193726` 起 errors=0，且 `run_194033` / `run_194206` / `run_194333` 三份后续 run 全部 `errors=0`，12/12 adjust COMPARED。基线可信。

2. **披露不充分** —— ⚠️ 交付件**全文未提及首跑失败**。独立核查：
   - `"errors=12"` 未出现
   - `"193614"` 未出现
   - `"裸 python"` / `"PATH"` 未出现
   - `"akshare"` 仅在 §三「解释器用项目全路径 pythoncore-3.14-64 **含 akshare**」出现一次（是正向陈述配置正确，非负向披露踩坑）

   → 交付件只呈现了「调度注册用对了解释器」这个结果，**省略了"第一次跑错了 12 个 ERROR 才改对"这个过程**。

3. **性质：披露不足，非造假。** R7 要求「任何'已完成/已修复'的结论必须有实测证据」，本单最终结论（V1~V8 满足）有证据支撑，不构成造假；但执行过程中的失败轮次属应披露的执行事实，省略后会让读者误以为一次跑通，**降低了过程可追溯性**。

4. **附带发现（CAVEAT-3）**：首跑 12 个 per_code 级 ERROR **没有生成任何 `error_*.json`**（目录内 0 个 error 文件）。代码设计上 `error_*.json` 只在全局异常时写（L357~362），per_code 级 ERROR 仅进 `run_*.json` 的 `per_code` 字段。交付件 R3 声称「`error_*.json`（stack_trace，不写库）」容易让人以为任何 ERROR 都有独立留痕——**实际不成立**，需更正或在代码中补 per_code ERROR 的独立留痕。

**建议**：交付件补一段「执行过程记录」，如实写明首跑 errors=12（缺 akshare）、改用项目解释器后 errors=0；同时明确 `error_*.json` 的触发条件（仅全局异常）与 per_code ERROR 的留痕位置（`run_*.json.per_code`）。

---

### 项5 · 计划任务实况 —— PASS

PowerShell 独立导出（`task_state_measured.json`）：

| 核查项 | 实测 | 交付件/PM 声称 | 判定 |
|---|---|---|---|
| 任务存在 | `found=true` | 已注册 | ✅ |
| State | `Ready` | Ready | ✅ |
| LastTaskResult | `0` | 0 | ✅ |
| LastRunTime | `2026-11-21 19:43:22` | 未列（对应 `run_194333`） | ✅ 吻合 |
| NextRunTime | `2026-11-22 18:30:00` | 11-22 18:30 | ✅ |
| MissedRuns | `0` | 未列 | ✅ 无异常 |
| 运行账号 | `SYSTEM` / `ServiceAccount` / `Highest` | SYSTEM 最高权限 | ✅ |
| 触发器 | `DailyTrigger` @ `18:30` 每日，`daysInterval=1`，Enabled | 日触发 18:30 | ✅ |
| StartWhenAvailable | `True` | 未列 | ✅ 错过补偿在位 |
| ExecutionTimeLimit | `PT2H` | 未列 | ✅ 够用（本轮 ~1.5 分钟） |
| 解释器 | `...\pythoncore-3.14-64\python.exe` | 项目全路径含 akshare | ✅ |
| 参数 | `scripts\dsde119_monthly_spotcheck.py --scheduled` | 同 | ✅ `--scheduled` 正确传入（`trigger_mode=scheduled` 生效） |
| WorkDir | `D:\文档\WorkBuddy\FusionTrader` | 未列 | ✅ |

**判定**：PASS。调度注册真实、参数正确、`--scheduled` 使月度门槛生效。

---

### 项6 · 抽查结果如实性 —— PASS

| 核查项 | 独立实测 |
|---|---|
| 总标的 | 12 只（大/中/小盘各 4，市值升序三等分等距取，确定性规则） |
| 复权因子 | 12/12 `COMPARED`（无 AUDIT，无 R2 触发） |
| 流通市值 | 10 `COMPARED` + **2 `AUDIT`** |
| AUDIT 明细（全部 5 份 audit 文件一致） | sh.688237 `rel_diff=0.003125`（0.31%）、sz.002881 `rel_diff=0.179721`（17.97%） |
| AUDIT 定性 | 均标 `review_direction="限售/质押扣除口径分歧（对照巨潮/公司公告核实）"` |
| 是否自行裁决 | ❌ 未裁决。交付件 §五 明确「属口径分歧真实信号非噪声，转人工复核，本作业不自行裁决」 |
| 是否冒充达标 | ❌ 未冒充。§五 标题明确「**非达标判定**」 |

**判定**：PASS。AUDIT 如实标注、未自行裁决、未冒充达标，符合 R5 与 PM-088。

---

### 项7 · 零越权 —— PASS

| 核查项 | 独立实测 | 判定 |
|---|---|---|
| 生产库 mtime | `2026-11-20 14:17:57`（未变） | ✅ 零写 |
| 代码零写 SQL | 无 INSERT/UPDATE/DELETE/CREATE/DROP | ✅ |
| `src/indicators/` 最大 mtime | `2026-11-13 17:11:30`（未改） | ✅ |
| 凭证不进 git | `config/neodata_connector.json` 在 `.gitignore`；凭证 md5 `fe0e81b5…` | ✅ |
| 凭证不落日志 | `run_*.json` 无 Authorization/Context 明文（仅 source 名） | ✅ |
| 未判 gate1 | 交付件声明 0/23，无判定动作 | ✅ |
| 未触 OOS / 未起子代理 / 未写复核报告 | 声明 + 证据目录无相关产物 | ✅ |
| **未碰 admission** | 交付件 §六 明确「DA-CMN-02/06 已 admitted（DE-134/135）；本单不升不降」；`run.admission_note` 字段同 | ✅ |
| 未动 `data/dsde118/` | 交付件 §六 声明；`data/dsde118/` 存在且本单未写入 | ✅ |

**判定**：PASS。

---

## 二、两项关注点裁定（派单 §四）

### 关注点① V8 差异字段措辞 —— **不影响一致性结论，但三方描述均需更正**

- **实测 15 处差异，业务数据值 0 差异**
- 交付件称「唯一 ext_query_time」、PM 称「as_of + trigger_mode 两处」，**两者都不完整**：实际为 `ext_query_time×12 + as_of + ts + trigger_mode`
- **一致性结论成立**：差异全部是运行时刻/查询时刻/触发模式三类元数据，无一涉及股本、市值、复权因子、rel_diff、AUDIT 判定
- **三组交叉验证加强结论**：手动 vs 独立进程 vs 真计划任务，任意两两对比非元数据差异均为 0

### 关注点② 首跑 errors=12 —— **基线确实干净，但披露不充分**

- **基线干净**：`run_193726` 起 errors=0，后续 `194033/194206/194333` 三份全部 errors=0、12/12 adjust COMPARED；sina 缓存 mtime 19:37:47~19:38:08 佐证该轮真实调用了 akshare
- **披露不充分**：交付件全文未提首跑失败（无 `errors=12`、无 `193614`、无 `裸 python`/`PATH`）；仅正向陈述「解释器用项目全路径含 akshare」，省略了"跑错 12 个 ERROR 才改对"的过程
- **性质：披露不足，非造假**（最终结论有证据支撑，但过程可追溯性受损）
- **附带发现**：12 个 per_code ERROR 未生成任何 `error_*.json`，与交付件 R3「`error_*.json`（stack_trace）」的表述存在理解落差

---

## 三、复核新增发现（交付件与 PM 粗评均未覆盖）

### 3-1 · 【CAVEAT】sina 因子缓存无 TTL，月度自动化放大陈旧风险

**代码事实**（`sina_factors()`）：
```python
ck = CACHE / f"{sym}_sina_hfqfactor.json"
if ck.exists():
    return json.loads(ck.read_text(encoding="utf-8"))   # ← 无 mtime/TTL 判定，永久复用
```

**独立实测**：12 份缓存全部生成于 `2026-11-21 19:37:47~19:38:08`，代码内**无任何 mtime 校验**（`cache_no_ttl_in_code=true`）。

**风险机理**：
- 缓存内容为除权事件表（5~24 行，最新事件日期如 sh603035 停在 `2026-06-09`）
- 主源窗口覆盖 `2025-11-21 ~ 2026-11-06`（232 行逐日）
- **若某票在缓存生成后发生新的除权除息**，抽查源仍返回旧事件表 → 主源出现新事件而外部无佐证 → 误报 `R1t「主源事件外部无佐证」` AUDIT；或反向漏判

**性质与责任边界**：
- 该实现**沿用自 `slde115_spotcheck_v2.py`**（同样 `if ck.exists(): return`），非本单新引入
- 但本单把「手动抽查」升级为「月度自动」，手动时可由人清理缓存、自动化后缓存**只增不更新**，**风险被结构性放大**
- 属 CAVEAT 而非 FAIL：本单交付范围是"制度化落地"，不是"修复 slde115 缓存缺陷"

**建议**（供 PM/守门人决策）：
1. 给 `sina_factors()` 加缓存 TTL（如 7 天）或按 `trade_date` 校验新鲜度
2. 在 `run_*.json` 中记录每个标的的缓存 mtime，便于事后判断抽查是否基于陈旧数据
3. 下一次真实月度跑（12 月首个交易日）前人工清理一次 `data/dsde119/cache/`

### 3-2 · 【信息】月度标记已写入 2026-11，11-22 触发将被 SKIP

| 项 | 实测 |
|---|---|
| `last_run_month.txt` | `2026-11`（mtime 19:43:59，与 `run_194333` 同刻写入） |
| 当前月 | `2026-11` |
| 含义 | **11-22 18:30 的每日触发将被月度门槛 `[SKIP]` 退出**；下一次真实月度抽查产出落在 **12 月首个交易日** |

**说明**：这不是缺陷——`run_194333` 是 `--scheduled` 正式跑，按设计写入月份标记（L324~328 `if TRIGGER_MODE == "scheduled" and not FORCE_RUN`）。但需明确告知：**11-22 至 11-30 的日触发都会静默 SKIP**，不要误以为"任务没在跑"。建议 PM 在跟踪项中记录「下次真实抽查产出 = 12 月首个交易日盘后」。

### 3-3 · 【小项】

- `TRIGGER_MODE` / `FORCE_RUN` 定义为模块级变量、在 `if __name__` 内重新赋值——**在当前单文件直跑场景下正确**（模块级全局生效）；但若未来被 import 复用会失效。属可维护性提示，非缺陷。
- `should_run_monthly()` 中 `if today >= first_td or latest >= first_td` 的 `or` 条件使判定偏宽松（月末兜底意图），与注释一致，无问题。

---

## 四、结论：PASS_WITH_CAVEAT

### 逐项汇总

| # | 复核项 | 判定 | 关键依据 |
|---|---|---|---|
| 1 | 开工前置自检 5 项 | **PASS** | `verdict=ALL_GREEN`；独立进程 NeoData 我方复现 `http 200` + `circulating_shares=1250081601` + 秒级 query_time |
| 2 | R1~R6 实现 | **PASS** | 两抽查单作业编排、NeoData 改源、月度门槛、run_/audit_ 留痕、0.001 硬编码、零 random/simulate、零写 SQL、PM-088 声明在位 |
| 3 | V8 一致性 | **PASS**（数据值） | 15 处差异全部元数据，业务数据值 0 差异；三组交叉验证（手动/独立进程/真计划任务）非元数据差异均 0 |
| 4 | 首跑 errors=12 | **PASS**（基线干净）| 基线及后续三份 run 全部 errors=0、12/12 adjust COMPARED |
| 5 | 计划任务实况 | **PASS** | Ready / LastResult=0 / NextRun=11-22 18:30 / SYSTEM+Highest / Daily 18:30 / `--scheduled` / 项目解释器 |
| 6 | 抽查结果如实性 | **PASS** | 12 标的中 2 AUDIT 如实标注、未自行裁决、明确「非达标判定」 |
| 7 | 零越权 | **PASS** | 生产库 mtime 未变 / 零写 SQL / src 未改 / 未碰 admission / dsde118 未动 |

### CAVEAT 三条

1. **V8 差异字段描述三方均不准确**（交付件「唯一 ext_query_time」、PM「两处」、实测 **15 处**）。**不影响一致性结论**（业务数据值 0 差异）。建议交付件更正为「15 处差异全为 ts/as_of/ext_query_time×12/trigger_mode 三类元数据，业务数据值零差异」。

2. **首跑 errors=12 披露不充分**。基线确实干净（已确认），但交付件全文省略了失败轮次。属披露不足非造假。建议补「执行过程记录」段；同时更正 R3 对 `error_*.json` 的表述（实际仅全局异常触发，per_code ERROR 只进 `run_*.json.per_code`）。

3. **sina 因子缓存无 TTL，月度自动化放大陈旧风险**。沿用 slde115 实现（非本单新引入），但自动化后缓存只增不更新，可能导致除权事件误判/漏判。建议加 TTL、在 run_*.json 记录缓存 mtime、下次真实跑前清缓存。

### 附：需明确告知的运维事实

`last_run_month.txt = 2026-11` → **11-22 至 11-30 的每日触发将静默 SKIP**，下一次真实月度抽查产出在 **12 月首个交易日盘后**。这不是故障，但需避免误判"任务没在跑"。

### 边界（严格按派单 §四）

- **复核放行 ≠ 抽查达标 ≠ 改 admission**
- 2 项 AUDIT（sh.688237 rel=0.31%、sz.002881 rel=17.97%）属限售/质押扣除口径分歧，**待人工复核**，本次不作判定
- **DA-CMN-02 / DA-CMN-06 维持 admitted**（DE-134/135），复签权归守门人；本复核未碰 admission
- 抽查源/口径/处置调整归守门人；本复核只认证「作业建成 + V1~V8 + 自动=手动一致性真实」
- gate1 仍 0/23、OOS 未触
- 未改主表状态行、未写库、未起子代理、未改交付件/脚本/计划任务

---

## 五、依据链

- `派单-DS-QA-049-独立复核-DS-DE-119抽查机制制度化月度作业-测试质量.md`（§三常规七项 / §四边界）
- `交付-DS-DE-119-抽查机制制度化月度自动告警作业落地-数据工程.md`（mtime 19:45:45）
- `派单-DS-DE-119`（mtime 11-20 17:47:47）
- 需求规格 `SL-214`；`裁定-SL-AR-021`（AR-052）；`裁定-SL-212` §五.3
- `scripts/dsde119_monthly_spotcheck.py`（L56~67 凭证加载 / L63~82 月度门槛 / L124~143 NeoData / L146~163 sina 缓存——**无 TTL 证据** / L249~337 主流程 / L341~363 入口）
- `data/dsde119/`：`precheck.json` / `precheck_probe.json` / `run_*.json` ×5 / `audit_*.json` ×5 / `cache/*.json` ×12 / `last_run_month.txt` / `task_export_*.xml`
- Windows 计划任务实况（PowerShell 独立导出 `data/dsqa049/task_state_measured.json`）
- `data/dsqa049/qa_verify.py` + `qa_evidence.json`（本次独立复核取证全链路，含 15 处递归 diff、三组交叉验证、缓存 TTL 核查）
- `01-红线与约束.md` R1/R5/R7/R11；PM-088；`系统线任务派单编号规则.md` §五.2

---

*测试/质量独立复核 · 2026-11-21 20:2x · DS-QA-049 · 结论 PASS_WITH_CAVEAT（作业建成与 V1~V8 机制真实 · V8 差异字段描述不准 · 首跑失败未披露 · 缓存无 TTL 风险）· R11 三机械校验过、证据可复跑、常规七项全 PASS*