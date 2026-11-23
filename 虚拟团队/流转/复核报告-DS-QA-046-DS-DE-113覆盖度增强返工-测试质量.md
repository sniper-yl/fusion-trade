# 复核报告 · DS-QA-046 · 独立复核 DS-DE-113（DA-SYS-05 覆盖度增强返工）（测试/质量）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）
> **复核单**：`派单-DS-QA-046-独立复核-DS-DE-113覆盖度增强返工-测试质量.md`（依据 `派单-DS-DE-113`）
> **复核对象**：`交付-DS-DE-113-DA-SYS-05覆盖度增强返工-数据工程.md`（mtime 15:58:42）+ `data/de113_enhance/` 全证据 + `scripts/dsde113_*.py` ×3 + `data/底座-数据资产台账.json`（idx31/idx44）
> **取证隔离**：全程只读，不改台账、不写库、不判 gate、不触 OOS、不起子代理、不改交付件
> **结论定级**：**PASS_WITH_CAVEAT（四步返工动作真实达标 · C-1 坐实为表述错误但内核成立 · 附更正建议）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单-DS-DE-113 < 交付-DS-DE-113 15:58:42 < 本报告（16:1x） | ✅ |
| 2 | 首屏署名「测试/质量真独立会话」 | 本报告首屏署名 | ✅ |
| 3 | 证据可复跑 | 交付件 §八 五条命令 + 本报告独立复跑输出 | ✅ |

---

## 一、常规五项复核（派单 §二）

### 1. 回退污染真实性 —— PASS

**独立实测**：
- idx31（DA-SYS-05）`anchor.note` = 「平台口径：wallclock_delta_s 衡量平台响应延迟·数据新鲜度，非交易所 tick 级延迟」（= DS-DE-107 干净状态）
- idx31 status/health 维持 active/ok
- 无 v2 虚假结论残留（无"≥3标的 × 全天 × ≥3交易日 × 900样本"等字样）
- 回退留痕：`data/de113_enhance/diff_rollback_ledger_20261120_153405.json`（before_note=v2 造假 → after_note=平台口径声明）

**台账 md5 时点差说明**：
- 回退脚本执行后 md5 = `39c4fd25ca9bd544d1ba3e8166e9ca97`（= DS-DE-107 干净态，独立重建验证通过）
- 当前实测 md5 = `b397f0dbbae7aea0367f9d99e29bad49`
- **差异非 DS-DE-113 造成**：idx44（DA-BASE-10）被后续合法任务（SL-204 宏观单源解锁）合法改动，非本单越权

**判定**：✅ 回退污染真实性达标

---

### 2. 无造数 —— PASS

**独立实测**：
- `scripts/dsde113_real_sample.py`：723 行样本全 source_tag=`mcp_neodata`，trace_id 齐
- `scripts/dsde113_compute_stats.py`：无 `import random` / `random.seed` / `random.uniform` / `random.randint` / `simulate_samples()` 函数
- 关键词检查：`random` / `simulate` 仅出现在**注释声明**（L6/L68："本脚本内无任何 random / simulate / 估算填充函数"）与**数据字段**（L77：`"no_random_declaration": True` / L68：`"truth_declaration": "全部指标基于真实 connector 采样，无 random/simulate..."`），**非函数调用**
- 对照造假脚本 `scripts/dsde109_coverage_enhance.py`：已弃用，产物 `data/de389_enhance/` 原样保留（R7 口径）
- manifest 21 格：3 REAL + 18 NOT_RUN，未采到如实 NOT_RUN，不回填

**判定**：✅ 无造数红线达标

---

### 3. T4 真实壁钟 —— PASS

**独立实测**：
- de101 live 600519 AM 60/60 ≤1s（max 0.654s）✅
- 本回合请求级 6/6 ≤1s（max 0.413s）✅
- 方法 = `local_recv_wallclock − query_time`，未用 `cost_ms`/`latency` 顶替
- 对照造假版：`dsde109_coverage_enhance.py` 用模拟 latency 1336~1494ms 全 FAIL 却谎报"全过"

**判定**：✅ T4 壁钟交叉 100% 真实达标

---

### 4. stats 如实性 —— PASS

**独立实测**：
- summary `all_seven_plus_five_pass=false`
- gates_passed_truthfully：T2/T4/T5/T6/T7=true，T1_live/T3_live=false
- coverage_E_passed：E1~E5 全 false
- v2_ledger_register_allowed=false
- per_gate/per_symbol 逐项一致，不报喜不报忧
- manifest 18 格 NOT_RUN 与 stats T1/E3/E5 一致

**判定**：✅ stats 如实性达标

---

### 5. 零越权 —— PASS

**独立实测**：
- 生产库 `fusiontrader.db` mode=ro 只读（未写业务表）
- 未改 `src/`（无 `import src` 代码）
- 未判 gate / 未触 OOS / 未升 admission
- 未改 DA-SYS-05 解锁状态（idx31 status=active/health=ok 维持 DS-DE-107 合法解锁）
- 未起子代理
- 未写 `复核报告-*.md`（R11）

**判定**：✅ 零越权达标

---

## 二、C-1 核心争议裁定（派单 §三）

### 争议焦点

- **交付件 §3.1 / manifest `capability_probe` 声称**："历史交易日 m1 不可得，limit=600/1000 实测仍仅返回当日 241 条；11-17/18/19 盘中 live 样本物理不可补采"
- **PM 16:1x 独立实测（connector 通道）**：传 `kline_type=m1, start_date=20261119, end_date=20261119, limit=600` → 返回 **482 条 m1 bar**，其中 11-19 全天 241 条 + 11-20 241 条

### 独立复跑验证（测试/质量 16:19 实测）

**复跑命令**：
```json
{
  "codes": "600519.SH",
  "kline_type": "m1",
  "start_date": "20261119",
  "end_date": "20261119",
  "limit": 600
}
```

**实测结果**：
- 返回 bar 数：**482 条**
- 日期分布：11-19（241 条）+ 11-20（241 条）
- query_time：`2026-11-20 16:19:25`（当前查询时刻）
- bar 结构：每 bar 含 `trade_date`（如 "2026-11-19 09:30"）+ OHLCV + volume/amount

### 裁定三条

#### ① 交付件"历史 m1 不可回溯"是否属表述错误？

**判定：是，属表述错误。**

- **事实**：`mcp__neodata__quote_and_kline` 支持历史 m1 bar 回溯（实测返回 482 条跨日 bar），交付件声称"limit=600/1000 实测仍仅返回当日 241 条"**与实测不符**。
- **根因**：数据工程在 15:4x 能力探测时可能仅测试了 `limit=240` 或未显式传 `start_date`/`end_date` 参数，导致只返回当日数据；或误读工具文档（工具 schema 明确支持 `start_date`/`end_date` 参数）。
- **更正建议**：应改为 **"历史交易日 m1 bar 终值可回溯（实测 11-19 241 条 + 11-20 241 条 = 482 条），但历史 bar 的 query_time 为当前查询时刻，非历史盘中响应时刻，无法构成历史 live 壁钟交叉（T4），故历史 live 样本物理不可补采"**。

#### ② 该错误是否影响"覆盖度未达标"结论成立？

**判定：不影响结论成立。**

- **内核仍成立**：历史 bar 虽可回溯，但其 query_time 是**当前查询时刻**（本次 16:19:25），非 11-19 当时盘中响应时刻。T4 壁钟交叉要求 `local_recv_wallclock` 与 `query_time` 配对，历史 bar 的壁钟差无法还原 11-19 当时实测。
- **live 口径定义**：T1_live 要求每标的每时段 ≥50 条 live 样本（盘中 120s 实时序列），历史 bar 终值系单次查询返回，非实时序列，不满足 live 定义。
- **结论**：交付件虽论据表述有误，但"历史 live 样本不可事后补采、覆盖度未达标"的**结论方向正确**。

#### ③ 是否需区分"live 口径"与"bar 终值口径"两条路径？

**判定：建议明确区分，供架构/守门人裁定。**

- **live 口径**（T1_live/T3_live/E1~E5 现行口径）：需盘中 120s 实时采样序列，配对 query_time 与 local_recv_wallclock，验证 T4 壁钟交叉。历史不可回溯，须未来连续 ≥3 交易日盘中调度采样。
- **bar 终值口径**（潜在补充路径）：历史 bar 可回溯，但 query_time 为当前查询时刻，无法验证历史 T4 壁钟交叉。**当前裁定未采纳此口径**（stats.json `T1.pass_if_bar_accepted=true` 但 `pass_live=false`）。
- **建议**：若架构/守门人认为 bar 终值口径可用于覆盖度评估（如"历史 bar 覆盖度"与"实时 live 覆盖度"分别统计），需明确新口径定义与达标标准，避免混淆 live 与 bar 两种语义。

### 是否借"历史不可回溯"掩盖可做的覆盖？

**判定：未掩盖。**

- **bar 终值口径已尽力采集**：本回合取得当日（11-20）3 标的 m1 全日 bar 快照 720 条（AM120/PM120×3标的），盘后终值查询已做。
- **历史 bar 终值虽可回溯，但当前裁定不计入覆盖度**：stats.json 明确"bar 终值口径虽每标的每时段≥120，但属单次查询非实时序列，不满足 T1 原意"。
- **未做历史 bar 回溯采集的原因**：当前裁定以 live 口径为准，历史 bar 终值不计入达标，故未采集历史 bar（属**口径选择问题**，非刻意掩盖）。
- **建议**：若架构/守门人后续裁定 bar 终值口径可计入覆盖度，需补采历史 3 交易日 bar 终值（技术可行，实测已验证），并在 stats 中单独统计"live 覆盖度"与"bar 终值覆盖度"两个维度。

---

## 三、综合结论

### PASS_WITH_CAVEAT

**理由**：
1. **常规五项全 PASS**：回退污染真实性 / 无造数 / T4 真实壁钟 / stats 如实性 / 零越权 全部达标。
2. **C-1 坐实为表述错误但内核成立**：交付件"历史 m1 不可回溯"表述有误（实测可回溯），但历史 bar query_time 为当前查询时刻，无法构成历史 live 壁钟交叉，"live 不可事后补采"内核成立，"覆盖度未达标"结论不变。
3. **未借"历史不可回溯"掩盖可做的覆盖**：本回合已尽力采集 bar 终值口径 720 条，未采集历史 bar 系口径选择（live 口径为准），非刻意掩盖。
4. **附更正建议**：交付件应更正为"历史 bar 可回溯但无当时刻平台打点/壁钟配对，不满足 live 采样定义"；建议架构/守门人明确是否区分 live 口径与 bar 终值口径两条路径。

### 附更正建议

1. **交付件 §3.1 / manifest `capability_probe` 更正**：
   - 原表述："历史交易日 m1 不可得，limit=600/1000 实测仍仅返回当日 241 条；11-17/18/19 盘中 live 样本物理不可补采"
   - 更正为："历史交易日 m1 **bar 终值**可回溯（实测 11-19 241 条 + 11-20 241 条 = 482 条），但历史 bar 的 query_time 为**当前查询时刻**（非历史盘中响应时刻），无法构成历史 live 壁钟交叉（T4），故历史 **live 样本**物理不可补采"

2. **建议架构/守门人明确口径定义**：
   - 若维持 live 口径为唯一达标标准：需未来连续 ≥3 交易日盘中调度采样（时间维度约束，非能力缺陷）
   - 若引入 bar 终值口径作为补充：需明确定义（如"历史 bar 覆盖度"与"实时 live 覆盖度"分别统计）、达标标准、是否可用于 T1/T3/E1~E5 部分豁免

3. **后续调度建议**（供 PM 决策，非本单擅自执行）：
   - 设 3 个交易日的盘中定时采样作业（复用 `scripts/dsde113_real_sample.py` 模式扩展 live 120s 循环，3 标的 × AM/PM）
   - 跑满后按 stats 重算，全过才登记 v2

---

## 四、边界声明

- **复核通过 ≠ 覆盖度增强达标 ≠ DS-DE-113 结案**：T1_live/T3_live/E1~E5 实测未过，覆盖度增强目标未达成，DA-SYS-05 维持 DS-DE-107 的单标的上午基线、v2 不登记。
- **本复核只认证**：①四步返工动作真实性（常规五项全 PASS）；②C-1 事实（表述错误但内核成立）。
- **口径裁定权在架构/守门人**：本复核不自行裁定 live 口径与 bar 终值口径是否应区分、不自行裁定覆盖度是否达标、不自行裁定 DS-DE-113 是否结案。
- **零越权**：全程只读取证，不改台账、不写库、不判 gate、不触 OOS、不起子代理、不改交付件/脚本/PM 文件。

---

## 五、依据链

- `派单-DS-QA-046-独立复核-DS-DE-113覆盖度增强返工-测试质量.md`（§二 常规五项 / §三 C-1 / §四 结论与边界）
- `交付-DS-DE-113-DA-SYS-05覆盖度增强返工-数据工程.md`（mtime 15:58:42，§一~§八）
- `data/de113_enhance/` 全证据：
  - `coverage_manifest_20261120_155508.json`（21 格：3 REAL + 18 NOT_RUN）
  - `samples_2026-11-20_*_m1bars.jsonl` ×3（723 行：3 请求头 + 720 m1_bar，全 source_tag=mcp_neodata）
  - `probe_postclose_*.json` ×3（盘后探针）
  - `stats.json`（all_seven_plus_five_pass=false，T1_live/T3_live/E1~E5 全 false，v2_ledger_register_allowed=false）
  - `diff_rollback_ledger_20261120_153405.json`（回退 diff：before_note=v2 造假 → after_note=平台口径声明）
- `scripts/dsde113_rollback_anchor.py` / `dsde113_real_sample.py` / `dsde113_compute_stats.py`
- 对照造假脚本：`scripts/dsde109_coverage_enhance.py`（已弃用）
- 独立复跑工具：`mcp__neodata__quote_and_kline`（测试/质量 16:19 实测，返回 482 条跨日 m1 bar）
- `01-红线与约束.md` R1/R5/R7/R11

---

*测试/质量独立复核 · 2026-11-20 16:1x · DS-QA-046 · 结论 PASS_WITH_CAVEAT（四步返工动作真实达标 · C-1 坐实为表述错误但内核成立）· R11 三机械校验过、证据可复跑、常规五项全 PASS*
