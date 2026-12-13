# 派单：DS-DEV-308 · 因子表现表返工（数据源改为按因子聚合 + 研究结论列放开显示）

> **单号**：DS-DEV-308　**索引**：#632　**立单回合**：PM-1339
> **派发角色**：PM　**承接角色**：测试质量　**优先级**：P1　**立单时间**：2026-12-13
> **任务性质**：返工（后端新增 1 个只读端点 + 前端接线）｜**R11 适用**，预取 **DS-QA-283**｜**结案预取**：PM-1344
> **上游来源**：用户 2026-12-13 指令「1-4 立返工单」之第 2 项 + 同日裁决「UI 上的展示不影响策略线 gate 判定，可以放开」；台账 PM-1338 现网实查；证据 `流转/取证-PM-1338-现网留白实查-PM.md` ②

---

## §零 前置状态核实确认（PM 实查，非口述）

- [x] 白名单检查：DS-DEV-308 非白名单；`pre_dispatch_check.sh` EXIT 0（新单立单）
- [x] 主仓 HEAD：`fc53315`；`web/src` 工作区干净
- [x] **返工缘由**：索引 #622 DS-DEV-298「因子表现表接真数据」登记结案，但现网整表空态：
  - `WatchView.tsx` L90 取数条件 `factorCode = selectedCode ?? watchlist[0]`；页面全新加载时两者皆空 → **不发 `/api/panorama` 请求** → 空态（现网实测：全新加载后请求数 0、数据行 0，取证「现网探针」P2）
  - `/api/panorama` 是**按单只标的**取数（`def panorama(code: str)`，返回该股的 `factors` 列表），本就不适配一张按因子排列的榜单
- [x] **库内数据实查**（只读）：`factor_validation_results` 1,941 行 / 27 个因子，口径混杂——
  - 1,104 行是**单标的时间序列相关**（其 `evaluation_method` 自述「NOT cross-sectional IC…」），650 行是 `CALIBRATED_CROSS_SECTIONAL`（截面 IC）
  - **带窗口日期的记录只有极少数因子有**（26 个因子的截面记录里仅 3 行有 `window_end`）；其余是一整条不带窗口日期的合并统计（样本数约 31 万），只有记录写入时间 `ts`
  - 因此卡片现写的「滚动 60 日」**库里没有数据支撑**，返工时口径须照实改
  - 库内**没有**因子相关性矩阵表
- [x] **参考 SQL 已由 PM 试跑**：返回 26 行（26 个因子各 1 行）；其中 23 行 `source=post_close / level_tag=advice / holding_period=h5`、`ts=2026-11-12`、`window_end` 为空
- [x] **放开裁决**：用户 2026-12-13 裁决「UI 上的展示不影响策略线 gate 判定，可以放开」（台账 PM-1339）。此前 #622 把 IC均值 / ICIR / IC>0 占比 三列按「设计基线 §3.2 禁输出」显「—」，本单改为显示真值
- [x] 冲突判定：`WatchView.tsx` 另有在途单 DS-DEV-304（因子相关性卡等）与 DS-DEV-305（top 区模型批次表）→ 见 §八

> **派单人确认**：缺口与口径事实实查确凿，同意派单。**PM · 2026-12-13 · PM-1339**

---

## §一 任务目标

让「因子表现」表在页面全新加载时就有一份**按因子排列、口径如实**的数据，并按裁决显示研究结论列。

### 1. 后端：新增一个只读聚合端点

`GET /api/factors/performance`（名称可由开发定，交付件须写明）。**展示口径（PM 定；仅用于 UI 展示，不构成任何 gate / 准入判据）**：

| 项 | 口径 |
|---|---|
| 数据源 | `factor_validation_results`（只读，`prod_ro()` + `query_only`） |
| 行筛选 | `evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'`——**排除**单标的时间序列口径行 |
| 每因子取哪条 | 该口径下**最新写入**的一条：`is_latest = 1` 优先，再取 `id` 最大。（**不按 `window_end` 取**——多数记录该字段为空） |
| 每行返回 | `factor`、`ts`（记录写入时间）、`ic`、`rankic`、`icir`、`t_value`、`ic_win_rate`、`monotonicity`、`n_samples`、`window_end`（可为空）、`decision_date`（可为空）、`source`、`evaluation_method`、`level_tag`、`holding_period`、`passed` |
| 汇总字段 | `count`、`as_of`（= 返回行里最大的 `ts`，含义是**记录时间**，不是统计窗口截止日）、`caliber_note`（上表口径的文字）、`verification_status`（沿用既有「未验证」常量） |

参考 SQL（PM 已试跑，返回 26 行）：

```sql
SELECT * FROM factor_validation_results f
WHERE f.evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
  AND f.id = (SELECT g.id FROM factor_validation_results g
              WHERE g.factor = f.factor AND g.evaluation_method = 'CALIBRATED_CROSS_SECTIONAL'
              ORDER BY g.is_latest DESC, g.id DESC LIMIT 1);
```

### 2. 前端：该表改接新端点，研究结论列显示真值

| 列（列名列序不变） | 取值 |
|---|---|
| 因子 | `factor` |
| 类别 | 端点若给出 `category` 则显示；给不出则「—」并在交付件说明 |
| **IC均值** | `ic`（库内最新一条截面记录的原值，见下方「口径说明」） |
| **ICIR** | `icir` |
| **IC>0 占比** | `ic_win_rate`（百分数） |
| 覆盖率 / 延迟 | 库内无对应字段 → 显「—」，**不得用无关字段顶替**；交付件登记 CAVEAT |
| 数据源 | `source` |

- 表的数据源不再依赖 `selectedCode` / `watchlist`；为该表服务的 `panorama` 取数路径，若文件内已无其它使用方，移除
- 因子明细抽屉（点击行）：显示该条的 `ts / ic / rankic / icir / t_value / ic_win_rate / monotonicity / n_samples / window_end / decision_date / source / evaluation_method / level_tag / holding_period / passed` 真值；`window_end` / `decision_date` 为空时显「—」
- **口径说明（必须做到）**：
  - 卡 extra 现为「滚动 60 日 · 候选池口径」，库里没有按日序列支撑，**改为如实文案**，含接口 `as_of`（如「最新记录 · 记录于 {as_of} · 未验证 · 仅供研究参考」，日期取接口值不写死）
  - 卡内保留一行 Note：「研究视图，仅供研究参考，不构成交易建议」
  - 因库内无按日序列，「IC均值」列显示的不是滚动均值，Note 须写明：该列为库内最新一条截面 IC 记录的原值，样本数见明细

---

## §二 影响面声明（05 §十.1）

**目标文件（仅 3 个，另加交付件/取证）：**

| # | 文件 | 性质 | 允许改动 |
|---|---|---|---|
| 1 | `web/server.py` | 修改 | 新增 1 个只读端点；其余零改动 |
| 2 | `web/src/api.ts` | 修改 | 新增该端点的方法与类型 |
| 3 | `web/src/components/WatchView.tsx` | 修改 | 仅「因子表现」卡（L298-315）、因子明细抽屉的 factor 分支（L611-621）及仅为该表服务的取数路径与注释 |

**禁止触碰清单：**
- `data/`、`src/`、`scripts/`、`orchestrator/`；`factor_validation_results` 表结构与数据零改动
- `web/server.py` 既有端点（含 `/api/panorama`）零改动
- `WatchView.tsx` 的「因子相关性 / 冗余」卡（归 DS-DEV-304）及其余全部区块
- 其它页面里因「R-C1」隐藏的字段（如信号台账）——**不在本单**，不得顺手放开
- 其余视图、`common/*`、`layout/*`、`styles.css`、`package.json` / lock

**与 E 项对应**：E1→三文件边界；E2 / E5→文件 3；E3 / E6→文件 1；E4→文件 1 与 3；E7→全站。

---

## §三 验收门槛

### §三-A 正向门槛（开发自检 + QA 复核 + PM 亲跑均须对照）

- [ ] **E1 影响面**：`git diff --stat` 仅命中 §二 3 个文件；`server.py` 的 diff 只有新增端点
- [ ] **E2 全新加载非空**：新开浏览器上下文（无选中标的、自选为空）进入「批次对比与因子」，因子表现数据行数 = 端点 `count`（> 0）；请求日志含新端点
- [ ] **E3 数值一致**：页面每行 IC / ICIR / IC>0 占比 与端点返回一致；端点结果与**独立 SQL**（按 §一 口径另写）复算一致——行数与逐因子数值都要比，脚本断言
- [ ] **E4 口径如实**：卡说明取接口 `as_of`；「滚动 60 日」「R-C1」「不上前台」在本页 grep = 0；8 列列名列序不变；端点响应含 `caliber_note` 与 `verification_status`
- [ ] **E5 明细抽屉**：点击行显示真值，与端点该条一致
- [ ] **E6 只读**：端点走 `prod_ro()` 且 `query_only`；`data/fusiontrader.db` 的 MD5 前后一致
- [ ] **E7 不回归**：批次变动、因子相关性卡、收益归因、告警规则、模型批次不受影响；`/api/panorama` 的其它调用方不受影响；console errors=0；`npm run build` EXIT=0

### §三-B 反例门槛

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 用单标的时间序列口径行冒充截面 IC | 拒：只取 `CALIBRATED_CROSS_SECTIONAL` |
| R2 | 为凑「均值」自行平均或补造按日序列；改列名列序 | 拒：显示最新一期值并在 Note 写明 |
| R3 | 写库、重算、改 `factor_validation_results` | 拒：只读 |
| R4 | 保留「滚动 60 日」等失实文案 | 拒：口径如实 |
| R5 | 越界放开其它页面被隐藏的研究字段 | 拒：不在本单 |
| R6 | 动「因子相关性 / 冗余」卡 | 拒：归 DS-DEV-304 |

---

## §四 结论分档

PASS / PASS_WITH_CAVEAT（如「类别」「覆盖率」「延迟」三列无源，须逐列登记）/ FAIL。任一反例被触发即 FAIL。

---

## §五 执行约束

1. 后端只读：不写库、不改表、不重算；不新增依赖
2. 缺失一律「—」不填 0；数值取自库内原值，不改、不四舍五入成另一口径
3. 涨红跌绿、等宽数字字体、密度变量等既有口径不破
4. 不 commit / push、不 `git add .` / `-A`（仅 PM 逐文件提交）
5. **交付硬交接（05 §一）**：若在非 PM 主仓工作区产出，patch + 交付件（+ QA 报告）须同批导出到 PM 主仓 `虚拟团队/流转/`；每文件附路径 / mtime / size / MD5；patch 附 `git diff --stat` 与基线 branch / commit。**未导出 = 未交付**

---

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DEV-308-因子表现表返工-开发.md`
  - 首行 `# 交付：DS-DEV-308`；开头附**影响面声明回执**；三必答齐全
  - **数据口径声明**须逐列写明取值来源与口径；无源列逐列说明
- 取证：`data/dsdev308/`，逐文件 `wc -c` 非零，须含：E2 的全新加载断言与请求日志；E3 的「页面 vs 接口 vs 独立 SQL」三方比对输出；E4 的 grep 结果；E6 的库 MD5 前后对照；`npm run build` 日志；`git diff --stat`
- 台账取号：DEV 段下一可用号（落盘前 grep 自证）

---

## §七 零越权边界

- 白名单：`web/server.py`（仅新增端点）、`web/src/api.ts`（仅新增方法与类型）、`web/src/components/WatchView.tsx`（仅因子表现卡与明细抽屉）、`data/dsdev308/`、本单交付件
- 禁碰：§二「禁止触碰清单」全部；不写复核报告（R11 归测试/质量）；不判 gate；不碰策略线

---

## §八 后续流程

交付 → PM 受理 + **亲跑**粗评（PM 自己跑三方比对）→ R11 独立复核 DS-QA-283 → 结案评审 → 结案 → PM 逐文件 add + commit + push gitea。

**并行说明**：`WatchView.tsx` 另有在途单 DS-DEV-304（留白原因说明，动因子相关性卡等）与 DS-DEV-305（top 区模型批次表）。**同一工作区须串行**；分工作区并行时，后交付方须在先交付方之上重跑 `npm run build` 并在交付件注明。

---

## §九 依据

- 用户 2026-12-13 两条指令：「1-4 立返工单」「UI 上的展示不影响策略线 gate 判定，可以放开」
- 台账 PM-1338（现网实查）、PM-1339（裁决记录与派单）；证据 `流转/取证-PM-1338-现网留白实查-PM.md` ②
- 原单：索引 #622；`流转/派单-DS-DEV-298-D1-C因子表现表接真数据-开发.md`；`流转/复核报告-DS-QA-271-…-测试质量.md`
- 方案 `流转/方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md` §8.4（因子表原归 A 类待接线）与 B2-④（研究视图须标注「不构成交易建议」）
- 库表实查：`factor_validation_results` 口径分布（PM-1339 回合附命令）

---

## §十 Git 结案提交锁定

**① 归属线**：☑ 协调线（结案人=PM）
**② 预取编号**：结案 PM-1344（号段漂移则按模板重算并说明）
**③ 结案判据**：
- [ ] §三-A E1~E7 全过
- [ ] §三-B R1~R6 全拒
- [ ] R11 DS-QA-283 PASS / 以上
- [ ] PM 亲跑证据在案（三方比对）；CAVEAT 逐列如实登记

**④ 交付物文件边界（结案时只 add 这些）**：

| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | web/server.py | 修改 |
| 2 | web/src/api.ts | 修改 |
| 3 | web/src/components/WatchView.tsx | 修改 |
| 4 | 虚拟团队/流转/交付-DS-DEV-308-*.md | 新增 |

---

*PM 派单 · 2026-12-13 · PM-1339 · DS-DEV-308 · #632（因子表现表返工）*
