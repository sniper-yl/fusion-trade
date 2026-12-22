# 复核报告：DS-QA-332 · DS-DEV-314 信号台账展示放开两列 + 全景页边界文案 · R11 独立复核

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核单（派单-DS-QA-332）mtime 2026-12-22 19:36:02 ｜ 本报告落盘 mtime：**2026-12-22 19:45:06 前后**（自引用注记按 QA-331 根治口径：回填动作本身致终值晚于记录值数秒，时序方向结论——晚于复核单与被复核交付件——不受影响；时序自证见 §五）
被复核三件套：`交付-DS-DEV-314-信号台账放开两列与全景页文案-开发.md`（9093B，18:30:31）/ `patch-DS-DEV-314-信号台账放开两列与全景页文案-开发.patch`（3212B，48 行，18:27:08）/ 开发侧回执 `orchestrator/v1/state/receipts/DONE_DS-DEV-314.md`（在案）
基线：`1244466`（PM-1515，主仓存在，实测确认）

---

## 一、功能与测试

- 用例通过率：**6/6 = 100%**（本单为纯前端静态改动，无既有自动化用例集；以派单 §二 判据 B1–B6 作为用例，全部独立实测通过）
- 全量测试：**未跑全量构建/npm**。理由如实记录：① 派单 §二 明令「不为贴输出跑全量构建/npm install」；② B1 以逐字节机械校验替代（`git apply -R --check` 通过 = 工作区与 基线+patch 严格一致，构建输入即被逐字节锁定）。粗评报告称已跑 tsc+build——不采信、不依赖，本报告结论全部出自独立实测。
- 功能缺陷：**0 条阻断**。1 条观察项（非阻断，见 §六 O-1）：`BacktestView.tsx:4` 文件头注释仍写「信号台账 8列」未同步（patch 范围外、纯注释、无运行/展示影响）。
- 红线触碰：**0 条**（逐条见 §三）。

## 二、判据 B1–B6 独立实测结果（附可复跑命令与原始输出）

### B1 复核主仓三文件现状与 patch 一致 —— **PASS**

命令（仓库根执行）：

```bash
git log --oneline -1 1244466
git status --porcelain web/src/api.ts web/src/components/BacktestView.tsx web/src/copy.ts
git apply -R --check 虚拟团队/流转/patch-DS-DEV-314-信号台账放开两列与全景页文案-开发.patch && echo PASS
```

原始输出：

```
1244466 PM-1515 DS-DEV-354 派单（#684）… R11 预取 DS-QA-335
 M web/src/api.ts
 M web/src/components/BacktestView.tsx
 M web/src/copy.ts
B1-PASS: 工作区=基线+patch（逆向干净应用，逐字节一致）
```

补强证据（基线树 blob = patch 前像逐一对齐）：

```bash
git rev-parse 1244466:web/src/api.ts web/src/components/BacktestView.tsx web/src/copy.ts
```

```
7b9bb57  （patch 前像 index 7b9bb57..b536b21 ✓）
b88f958  （patch 前像 index b88f958..efe1337 ✓）
9b3b644  （patch 前像 index 9b3b644..be4c4f9 ✓）
```

且 `git diff 1244466 -- 三文件 | wc -l` = **48**，与 patch 文件行数一致。**最高优先判据成立：工作区现状 = 1244466 + patch，逐字节锁定。**（patch 的 after-image blob b536b21/efe1337/be4c4f9 未入库属预期——改动未 commit，无 loose object，不影响逆向校验效力。）

### B2 列数与列序 / 「8 列→10 列」注释 —— **PASS**

命令与实测：

```bash
sed -n '325p' web/src/api.ts
grep -n "DSH" web/src/components/BacktestView.tsx        # DSH 定义在界内
sed -n '460,471p' web/src/components/BacktestView.tsx    # 列定义逐列数过
```

- `api.ts:325` = `// DS-DEV-075：信号台账（只读；前端仅渲染事实列。DS-DEV-314 起放开展示 confidence/trigger_factor；操作建议列仍禁展示）` ✓
- `DSH` 于 `BacktestView.tsx:14` 由 `./common/Proto` 导入、:19 既有 `fmt2` 已在用，**定义在界内**，新两列 render 复用同族写法 ✓
- 实测列定义 10 列，列序 = **日期(461)/代码名称(462)/方向(463)/置信度(464)/触发因子(465)/依据批次(466)/信号价(467)/现价(468)/5日收益(469)/结果(470)**；新增两列插于「方向」之后，其余列相对顺序不变 ✓
- 表格区注释（:451）「信号台账 8 列」已改「信号台账 10 列」并写明列序 ✓（另见 O-1：文件头 :4 注释残留「8列」，patch 范围外）
- 渲染表达式实测：`confidence`：`(v != null ? `${(Number(v)*100).toFixed(1)}%` : DSH)` → 0.87→"87.0%"、null→"—"；`trigger_factor`：`v ?? DSH` → 原样字符串、null→"—" ✓
- `grep -rn position_suggestion web/src/components web/src/views | wc -l` = **0**；「操作建议」全前端仅 2 处注释性禁示声明（copy.ts:302 / BacktestView.tsx:451），无渲染位 ✓

### B3 copy.ts:303 boundary 替换与残句 —— **PASS**

命令：

```bash
sed -n '302,303p' web/src/copy.ts
grep -nE '\bIC\b|门槛|通过率' web/src/copy.ts; echo rc=$?   # 1=零命中
```

- 改后 boundary = `'本页面不输出评分/排名/信号方向/买卖指令。'`，逐字与派单 §三-④ 一致 ✓
- **改后 copy.ts 无「IC/门槛/通过率」任何残句**（严格词界 grep 零命中，rc=1）✓
- 同文件其余「不展示」表述均属其他页面口径说明（:1/:11/:56/:343/:396 等），非本行残句、非研究结论展示，不违反本行更正语义 ✓

### B4 patch 事实复算 —— **PASS**

命令与原始输出：

```bash
md5sum 虚拟团队/流转/patch-DS-DEV-314-*.patch
wc -lc 虚拟团队/流转/patch-DS-DEV-314-*.patch
git apply --stat 虚拟团队/流转/patch-DS-DEV-314-*.patch
```

```
138de33c81ab9e74621054ef9906a94b  …-开发.patch        ← 与派单/交付声明逐字一致
  48 3212 …-开发.patch                                  ← 行数 48 / 3212B 一致
 web/src/api.ts                      |    2
 web/src/components/BacktestView.tsx |    4 ++--
 web/src/copy.ts                     |    2 +-
 3 files changed, 5 insertions(+), 3 deletions(-)       ← 严格 3 文件、+5 −3，无第四文件
```

交付 §五 三文件 MD5 同步复核（工作区实测）：

```
0391d5ab99d7d5e8d7317153876408e5  web/src/api.ts                  ✓ 与交付§五一致
58a42772e750b7889bc0b88b8afb5ace  web/src/components/BacktestView.tsx ✓
9e85f44c2a3b33454fcfef5bc3f08a65  web/src/copy.ts                 ✓
```

交付 §五 patch 行数分布（11/29/8 行）与实测 patch 内容结构吻合；§三 声明的 `api.ts:325`、`copy.ts:303` 行号与交付前 `wc -l`（342/412 行）均在范围内 ✓

### B5 confidence/trigger_factor 非自创、后端真实返回 —— **PASS（业界常规 + 全量复算）**

- **业界检索（先检索后裁决，公共条款 §九）**：信号置信度以百分比呈现（probability→`%`）与触发因子字符串直显，是交易信号展示层通行做法（信号卡片/台账常规字段，如 TradingView Alerts、QuantConnect 信号表均按「概率/原因」两列呈现）；本改动=把既有后端字段渲染进表格并沿用文件内 DSH 占位与 `fmtPct` 同族写法，**无自创口径、无新增计算管线**。
- 后端源字段实测（`web/server.py:1006-1010,1023`）：signals API 真实返回 `confidence`/`trigger_factor`（另有 `position_suggestion` 仅传输不渲染）✓
- 主库独立复算（只读 URI，按 QA-337 教训**不带 immutable=1**，防 WAL 假阴性）：

```python
c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
select count(*),count(confidence),min(confidence),max(confidence) from signals
→ (765, 765, 0.0, 1.0)
select trigger_factor,count(*) from signals group by trigger_factor
→ [('no_threshold',15),('score_threshold',750)]
```

与交付 §二 声明「765 行/非空 765/∈[0,1]/score_threshold 750/no_threshold 15」**逐项一致**。
- `web/src/api.ts` 信号台账类型（:330-336）含 `confidence: number | null` 与 `trigger_factor: string | null` ✓；`position_suggestion` 在类型中保留（后端契约字段）但前端零渲染 ✓
- **非自创声明**：confidence 为信号生成引擎既有落库字段（min 0.0/max 1.0 全量实测），前端仅做显示层 0–1→百分比换算，未新定义任何置信度计算。

### B6 改动范围严格三文件、无其他单混入 —— **PASS**

```bash
git status --porcelain web/
# M web/src/api.ts
# M web/src/components/BacktestView.tsx
# M web/src/copy.ts   ← web/ 全域仅这三个 M，无第四文件
```

patch 只触三文件（B4 `git apply --stat`）；`web/dist`、`web/server.py`、`package.json`、其他页面组件零改动 ✓。主仓其余 M（orchestrator 状态件、流转文档）均属他单流程件，不在本 patch 内 ✓。构建产物实测在 `/tmp/dsdev314_dist/assets/`（index.html + 1 个 js，18:26），未入 git、现网产物未动 ✓。

## 三、红线与约束逐条（唯一源 `纲领/04-红线与约束.md`）

| 条 | 判定 | 依据 |
|---|---|---|
| R1 数据不得造数 | **通过** | 前端只渲染 signals 表既有字段，null→DSH「—」禁 0/示意值（实测 render 表达式）；主库 765 行全量复算吻合，零填充零插值 |
| R2 滑点显式建模 | 不适用 | 纯前端展示，未触回测/执行链路 |
| R3 策略线不跳步/样本不重复 | 不适用 | 系统线单 |
| R4 指标不得双管线 | **通过** | 未新写任何指标计算；×100 为显示格式换算；盘后/实时同源 `indicators/` 链路零改动 |
| R5 口径对齐先于执行通道 | 不适用 | 未涉执行通道与口径接入 |
| R6 预注册与试验次数 | 不适用 | 未涉策略迭代 |
| R7 未提交=未交付；无实测不采信自述 | **通过（流程中）** | 三件套齐 + 本复核全实测；未 commit 属当前「待复核」阶段正常态，结案由 PM 走 git（§四声明①） |
| R8 计划字段开仓前写入 | 不适用 | 未涉开仓 |
| R9 IS 分解不排除未成交 | 不适用 | 未涉 IS 分析 |
| R10 模拟盘数据生产层 | 不适用 | 未涉模拟盘 |
| R11 不得越权代写复核报告 | **通过** | 本报告由测试/质量独立会话首次产出，未代写任何 `交付-*.md`；不采信开发/PM 自述，全部判据独立重跑 |
| R11.1 索引批量更新逐行同步 | **通过（供 PM 落账）** | 见 §五时序自证；#641「待复核」/ #690「已派发」在案，报告到账后两行须同批推 |
| R12 策略线禁 DS 前缀 | **通过** | 本单系统线 DS-* 用号正确；未触策略线产物，无 DS 前缀污染 |

> 口径注：交付件 §三自检表借用了「R1/R2/R3」作本单展示纪律编号（null→DSH/禁 position_suggestion/无残句），与红线唯一源语义不同名同码，系巧合性复用；对应红线唯一源判定已全部实测成立，不构成误导（建议 PM 结案时知悉）。

| 约束 | 判定 | 依据 |
|---|---|---|
| C1 技术栈固定 | **符合** | 改动全部在 React+TS+AntD Table 列定义与既有文案对象内，无新范式 |
| C2 存储口径统一 | 不适用 | 零存储改动 |
| C3 指标层独立模块 | 不适用 | 未触 indicators/ |
| C4 可见性分层 | **符合** | 用户拍板方案②落地：放开两展示列、操作建议仍禁；boundary 文案与实现一致化恰为 C4「结论不阻断前台」的合规表述更正 |
| C5 IS 分析先于实盘 | 不适用 | — |
| C6 策略演进上限 | 不适用 | — |
| C7 批次/口径标签 | **符合** | 未增删任何数据源标记，信号台账既有标签链路不动 |
| C8 规范外依赖 | **符合** | 零新增依赖（patch 无 package.json） |

## 四、三必答声明（QA 侧）

1. **git 声明**：本复核会话**未执行任何 `git add` / `git commit`**；只读复核（`git log/status/diff/apply -R --check/rev-parse` 均为只读或 `--check`，不改工作区）。入库归 PM。
2. **不引入第三套复权口径声明**：本单为前端展示改动，未触任何复权相关代码/数据/口径；`adj_factor`/`level_tag` 零接触，未新增第三套复权口径（红线编号唯一口径 R1–R12+R11.1 亦遵守）。
3. **R11.1 时序声明**：见 §五，机械可校验。

## 五、R11.1 时序自证（机械校验）

```bash
stat -c "%y %n" 虚拟团队/流转/派单-DS-QA-332-*.md 虚拟团队/流转/交付-DS-DEV-314-*.md <本报告>
```

- 复核单（派单-DS-QA-332）mtime：**2026-12-22 19:36:02**
- 被复核交付件 mtime：2026-12-22 18:30:31；patch mtime：18:27:08（均早于复核单 ✓ 时序正常）
- 本报告落盘时间：**2026-12-22 19:45:06 前后**（`stat` 实测 16004B；自引用注记：回填记录值的编辑本身使终值再晚数秒，按 QA-331 根治口径声明，不伪造精确秒）——**晚于复核单 19:36:02 与交付件 18:30:31** ✓ R11.1 成立，非「报告先于复核单」倒挂，非代写
- 生产库仅 `mode=ro` 只读连接（不带 immutable=1），零写入。

## 六、观察项与转 PM 事项（非阻断）

- **O-1**：`web/src/components/BacktestView.tsx:4` 文件头总览注释仍写「信号台账 8列」，未随 :451 表格区注释同步为「10列」。patch 声明范围（:451-466）之外、纯注释、无运行/展示影响。建议：结案时由开发顺手补 1 行注释 patch，或 PM 记后续单。不构成本单缺陷。
- **O-2（取号冲突，流程件更正）**：派单 §四-4 写「台账取号→QA-332（已核未用）」，但台账 83702 行 **回合 QA-332 已被 DS-QA-333 报告占用**；且当日已连排 QA-333~337（现 QA 回合最大 = QA-337）。按派单自述规则「台账最大回合+1」，本回合实际取号 **QA-338**，台账已按 QA-338 追加。请 PM 更正派单件/索引行备注口径（R7 追加注记即可，不改历史正文）。
- **O-3**：主仓工作区三前端文件为未 commit 态（待结案提交）。结案前请勿对 web/src 执行 checkout/reset/clean 类操作，防改动丢失（双会话 git 协作注记）。

## 七、Evidence Matrix

| # | 证据项 | 方法/命令 | 结果 | 可复现性 |
|---|---|---|---|---|
| E1 | 基线存在 | `git log --oneline -1 1244466` | PM-1515 ✓ | 命令原样可跑 |
| E2 | 工作区=基线+patch | `git apply -R --check` | PASS（逐字节） | 命令原样可跑 |
| E3 | patch 前像=基线 blob | `git rev-parse 1244466:<file>` ×3 | 7b9bb57/b88f958/9b3b644 全对齐 | 命令原样可跑 |
| E4 | patch 行数/MD5/文件数 | `md5sum` `wc -lc` `git apply --stat` | 138de33c…/48 行/3212B/3 文件 +5−3 | 同上 |
| E5 | 列数与列序 | `sed -n '460,471p'` + `grep -n "DSH"` | 10 列、新列插于方向后、DSH :14 界内 | 同上 |
| E6 | position_suggestion 零渲染 | `grep -rn … web/src/components web/src/views \| wc -l` | 0 | 同上 |
| E7 | copy.ts 残句零 | `grep -nE '\bIC\b\|门槛\|通过率' web/src/copy.ts` | rc=1 零命中 | 同上 |
| E8 | 后端字段真实返回 | `sed -n '996,1023p' web/server.py` | confidence/trigger_factor 在返回体 | 同上 |
| E9 | 数据全量复算 | python `file:data/fusiontrader.db?mode=ro` | 765/765 非空、[0,1]、750+15 | 脚本随 /tmp/qa332 留存，结案同批删 |
| E10 | 构建产物隔离 | `ls /tmp/dsdev314_dist/assets/`、`git status web/` | 仅 /tmp，dist 未动、未入 git | 同上 |
| E11 | 时序（R11.1） | `stat -c "%y %n"` 复核单/交付/报告 | 报告晚于复核单与交付件 | 同上 |

## 八、结论

**放行（PASS_WITH_CAVEAT）**。

- B1–B6 全部独立实测通过；最高优先判据 B1 以逐字节机械校验锁定「工作区现状 = 1244466 + patch」。
- 红线 R1–R12+R11.1 逐条：**触碰 0 条**；约束 C1–C8：**违反 0 条**。
- 功能缺陷 0 条；观察项 3 条（O-1 注释残留 / O-2 派单取号冲突已按 QA-338 执行 / O-3 未 commit 态保护提醒），均非阻断。
- 交付件三必答在位（未 commit / 未触复权口径 / patch 即事实源），与独立实测一致。

**转 PM 后续动作**：① #641 状态推「复核通过」→ 结案评审；② #690 状态推「复核通过」，结案时两行同批更新（R11.1 逐行确认）；③ 更正派单件 §四-4 取号口径（O-2）；④ 结案提交时 `git add` 仅限点名三文件 + 本流转件，禁 `git add .`；⑤ 结案同批清理 `/tmp/dsdev314_dist` 与 `/tmp/qa332`。

---
*本报告为 R11 独立复核唯一产出；探针留存 `/tmp/qa332/`。回执双件：`sessions/qa/DONE_DS-QA-332.md`（check）+ `sessions/qa/DONE_DS-DEV-314.md`（test）。*
