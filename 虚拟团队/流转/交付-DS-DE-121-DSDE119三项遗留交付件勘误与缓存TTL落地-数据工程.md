# 交付 · DS-DE-121 · DS-DE-119 三项遗留（交付件两处勘误 + sina 缓存 TTL 落地）（数据工程）

- **单号**：DS-DE-121（系统线，PM 派发，编号 PM 统一分配）· **台账**：DE-144
- **承接**：数据工程（真独立会话）· **日期**：2026-11-21
- **性质**：交付件勘误（2 项，纯文档）+ 脚本健壮性改进（1 项，sina 缓存 TTL）
- **归属**：三项全归数据工程（PM 依 SL-214 §五独立裁定，不转守门人，§〇）
- **验证证据**：`data/dsde121/`

---

## 一、结论速览

| 任务块 | 内容 | 状态 | 落点 |
|---|---|---|---|
| A | 交付件 §四 V8 段差异字段描述勘误 | ✅ | `交付-DS-DE-119` §四 V8 段后【勘误 A】 |
| B | 交付件补"执行过程记录" + R3 留痕说明更正 | ✅ | `交付-DS-DE-119` §三 R3 后【勘误 B-1】+ §四 后【勘误 B-2】 |
| C | `dsde119_monthly_spotcheck.py` sina 缓存 TTL 落地 | ✅ | 脚本 `sina_factors()` + TTL 验证 `data/dsde121/ttl_verify.json` |

---

## 二、任务块 A · V8 差异字段描述勘误（措辞更正）

**原表述（保留、标注被更正）**：交付件 §四 V8 段原文写"**唯一差异 `ext_query_time`**"，PM 粗评写"两处"——均不完整。

**【勘误 A · DS-DE-121】**（已追加于原 V8 段之后，原文不删改，R7）：
> V8 递归全字段比对共 **15 处差异，全部为运行时刻（`ts`×1、`as_of`×1）、NeoData 查询时刻（`ext_query_time`×12）、触发模式（`trigger_mode`×1）三类元数据；业务数据值（股本、市值、复权因子、rel_diff、AUDIT 判定）零差异**。手动基线 / 独立进程 / 真计划任务三组两两比对，非元数据差异均为 0。

**结论不变**：V8 一致性（自动跑=手动跑）在数据值层面仍成立，本次仅更正措辞完整性，未改任何数据/脚本。

**实测依据**：复核报告 DS-QA-049 §项3 递归 diff 实测 15 处 = `ext_query_time`×12 + `as_of`×1 + `ts`×1 + `trigger_mode`×1；业务数据值 0 差异、三组交叉验证一致。

---

## 三、任务块 B · 补"执行过程记录" + R3 留痕更正

**【勘误 B-1】**（追加于 §三 R3 行后，原文保留，R7）：
> `error_*.json`（含 stack_trace，不写库）**仅在全局异常时生成**（脚本顶层 try/except 兜底 L357~362）；**per_code 级 ERROR 不单独生成 `error_*.json`，只记在 `run_*.json` 的 `per_code` 字段**。原 R3 表述易让人以为任何 ERROR 都有独立留痕，特此更正。

**【勘误 B-2 · 执行过程记录】**（追加于 §四 V8 矩阵后，R7 只增不改）：
- **首跑 `run_20261121_193614`**：`errors=12`，12/12 标的 `adjust.status=ERROR`，原因仅一条 `No module named 'akshare'`（PATH 裸 python 3.13 缺件）。
- **改用项目解释器 `pythoncore-3.14-64`** 重跑 → `run_193726` 起 `errors=0`、12/12 COMPARED；后续 `194033`/`194206`/`194333`（含 scheduled）**全部 errors=0**；sina 缓存 mtime 19:37:47~19:38:08 佐证该轮真实调用。
- **结论**：最终基线干净、V1~V8 结论不变，本段补过程可追溯性（此前交付件未披露首跑失败，属披露不足、非造假）。

**实测依据**：复核报告 DS-QA-049 §项4 + §四 CAVEAT-2；`run_193614` errors=12 / `run_193726` 起 errors=0 实测。

---

## 四、任务块 C · sina 因子缓存 TTL 落地（脚本健壮性）

### 改法
`scripts/dsde119_monthly_spotcheck.py` 的 `sina_factors()` 缓存读取加 **mtime/TTL 新鲜度判定**：
- 新增常量 `SINA_CACHE_TTL_SEC = 7 * 86400`（**TTL=7 天**）。
- 缓存文件 mtime 距当前 **> TTL → 视为陈旧，重新拉取并覆盖**（`hit=False, refreshed=True, was_stale=True`）；**≤ TTL → 新鲜命中不重复拉取**（`hit=True, refreshed=False`）。判定基于文件 mtime，不依赖会话环境变量。
- 模块级 `_LAST_SINA_CACHE_INFO` 记录最近一次缓存元信息；`spotcheck_adjust()` 返回值新增 `sina_cache` 字段，随 `run_*.json.per_code[].adjust.sina_cache` 落盘，字段含 `cache_mtime / age_sec / hit / refreshed / ttl_sec (/was_stale)`，便于事后判断抽查是否基于陈旧缓存。

> **【勘误 C · DS-QA-053】§四「随 run_*.json 落盘」证据闭环注记**（原句一字不动保留于上，本注记补证据来源与边界，来源＝DS-QA-053 R11 复核 S-1/S-2 裁定，R7 只增不改）
> 1. **验证期实证落点**：`sina_cache` 字段落盘机制已由 DS-QA-053 真实主流程隔离跑验证，证据文件 `data/dsqa053/run_iso/run_20261121_214221.json`，12/12 标的 `per_code[].adjust.sina_cache` 含 7 字段（`cache_mtime`/`age_sec`/`hit`/`refreshed`/`ttl_sec`/`sym`/`was_stale`）。
> 2. **交付自带证据缺位的说明**：本交付 §四所述 `data/dsde119/run_*.json` 5 份生成于脚本 2026-11-21 20:59 改动之前、不含缓存字段，属实；正式生产 run 证据待 12 月首个交易日真实月度跑后回填（DS-DE-122 任务块 B，核对结果落 `data/dsde121/run_202612XX_sina_cache_check.json`）。
> 3. **NOT_RUN 无字段消歧（兼作 S-2 处置）**：`adjust` 不含 `sina_cache` 键的标的系 `len(tdx)<20` 早退（`spotcheck_adjust()` L202~203）、压根未调用 sina 缓存，属「未用缓存」而非「漏记」，下游不得据缺字段判数据缺失。

### TTL=7 天取值依据
除权除息事件为低频（个股一年数次），7 天窗口内漏检新事件概率极低；同时短于月度调度间隔最坏情况（缓存恰在上次跑后生成→下次跑前已近 1 个月），保证月度跑时缓存至多 7 天陈旧。

### 验证结果（`data/dsde121/ttl_verify.json`，隔离临时缓存目录，不污染真实 `data/dsde119/cache/`）
| 场景 | 判定 | 实测 |
|---|---|---|
| 陈旧缓存（回拨 mtime 至 TTL+1 天） | 触发刷新 | 回拨 mtime=2026-11-13 21:00:25 → 刷新后=2026-11-21 21:00:25；hit=False、refreshed=True、was_stale=True、mtime 由旧变新 ✅ |
| 新鲜缓存（刚生成） | 命中不重拉 | hit=True、refreshed=False、mtime 前后未变（2026-11-21 21:00:25 未变=未重写文件）、数据非空 ✅ |
| 只读边界 | 保持 | 零写 SQL（无 INSERT/UPDATE/DELETE/DROP/CREATE）、`mode=ro` 在位 ✅ |
| 抽查源/阈值未改 | 保持 | 复权主源 local_tdx / 抽查源 external_sina_hfq_factor；流通主源 local_daily_market_cap_em_component / 抽查源 neodata_mcp_market_cap；`REL_THRESHOLD=0.001` 未变 ✅ |

**overall：ALL PASS。**

### 边界遵守
- **不改抽查源**（复权仍 sina 精确除复权因子、流通仍 NeoData market_cap）、**不改阈值** `REL_THRESHOLD=0.001`、**不改 PM-088 声明**（未写"双源交叉验证通过"）。
- 抽查作业仍 `mode=ro` 读生产库、只写 `data/` 留痕与缓存，**不写生产库任何表**。

### 运维提示
**下一次真实月度跑（12 月首个交易日盘后）前，人工清一次 `data/dsde119/cache/`**（虽有 TTL=7 天兜底，清一次确保基于最新事件表；此后 TTL 自动接管）。

---

## 五、零越权边界

- A/B 为纯文档勘误，**R7 只增不改**（保留原文并标注被更正，不删历史）；未改任何 run 证据、未改数据。
- C 仅改 `sina_factors()` 缓存逻辑 + run json 缓存字段；**未改抽查源/阈值/验证手段/PM-088 声明**、未改 admission（DA-CMN-02/06 维持 admitted）、未写生产库（mode=ro）、未判 gate、未触 OOS、未起子代理、未写 `复核报告-*.md`（R11 归测试）。
- 不改 `00-任务闭环索引.md` 主表状态行（PM 更新）。
- **本单 ≠ 抽查达标 ≠ 改准入 ≠ R5 闭环**；2 项 AUDIT（sh.688237/sz.002881）人工复核不在本单。
- **C 涉脚本改动**，交付后由 PM 另立 R11 测试复核单，复核放行前不视为达标。

---

## 六、交付物清单

| 类别 | 路径 |
|---|---|
| 更新后原交付件（含 A/B 勘误） | `虚拟团队/流转/交付-DS-DE-119-...md`（§三 R3 后 B-1、§四 V8 后 A、§四 后 B-2） |
| 改后脚本 | `scripts/dsde119_monthly_spotcheck.py`（`sina_factors()` TTL + run json 缓存字段） |
| TTL 验证脚本 | `scripts/dsde121_ttl_verify.py` |
| TTL 验证证据 | `data/dsde121/ttl_verify.json` |
| 勘误追加脚本 | `scripts/dsde121_append_errata.py` |
| 本交付件 | `虚拟团队/流转/交付-DS-DE-121-...md` |
| 台账 | `05-台账.md` DE-144 |

**落点指明**：A/B 勘误追加在**原交付件 `交付-DS-DE-119-...md`**（非本文件）；C 改进说明在**本文件 §四** + 原交付件未涉（C 是脚本改动、非 119 交付件勘误）。本文件统合三块结论与实测依据。

---

*数据工程独立交付 · 2026-11-21 · DS-DE-121 · DE-144 · A/B 待 PM 审核，C 待 PM 另立 R11 测试复核*
