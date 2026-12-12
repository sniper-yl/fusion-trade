# 派单：DS-DEV-300 · D1-D WatchView 批次变动表接跨 batch 排名/分数对比

> **单号**：DS-DEV-300｜**索引**：#624｜**立单回合**：PM-1323｜**结案预取**：PM-1324
> **派发角色**：PM｜**承接角色**：开发
> **任务性质**：前端+后端只读接线（代码改动，A类数据已在库）｜**优先级**：P1｜**立单时间**：2026-12-12
> **上游来源**：Path C 方案 `方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md`（权威副本：`/home/super/.orca/agent-session-attachments/063c126a-4bfc-48f0-b07e-16a760e9ab8f/方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md`）§8.4/§8.9 D1-D；用户 2026-12-12 指令“Path C 下一批分解+试点派单（先只派1个）”。

## §零 前置状态核实（PM 实查）
- 主仓 HEAD：`0129e46`（gitea master 已同步）。索引末行 #623 DS-DEV-299=结案；#620/#621/#622=结案；#409=暂缓（唯一未结案）。
- 现状实查（代码/库，非口述）：
  - `web/src/components/WatchView.tsx` cmp 区（L239-L284）：`批次对比` 卡“对照批次”=DSH；`新进 Top 榜`/`跌出 Top 榜` 空表（`dataSource={[]}`），列“本期分/上期排名/上期分/本期排名/催化/主因”均 DSH/空；`排名迁移` slope 两图为 LazyChart null 占位。注释已写“对照批次无第二个 run → 其余如实 — / 双批次对照无源如实空表”。
  - 数据源已在库：`data/fusiontrader.db` 表 `selection_results`（467 行；2026-11-02~2026-12-11，近 6 日各 30 条；字段 `ts,batch,code,rank,score,source`）。无 `selection_runs` 表。
  - 后端已有只读接口 `GET /api/selection/results?date=`（`web/server.py` L717 起）返回单日 items（含 rank/score/code/batch/data_date），**无跨批次对比接口、无批次列表接口**。
  - 前端 `web/src/api.ts` 有 `selectionResults(date)`，无 compare/batches 方法。
- 冲突判定：#620/#621 仅改 `DashboardView.tsx`；#622 改过 `WatchView.tsx` 但已结案入库（9cdc661/7b3fce1 链）；当前索引无在途开发单触达 `WatchView.tsx`/`server.py` selection 段/`api.ts`。**无影响面冲突**。

## §一 目标（可独立验收）
在不新增采集/不写库/不改因子与选股逻辑的前提下，把 WatchView `cmp` 区“批次变动”两张表从空壳接到**真实跨 batch 对比**（数据源=`selection_results` 已有）：
1. 自动取“当前批次”（默认=库内最新 `date(ts)`）与“对照批次”（默认=库内次新 `date(ts)`；若仅 1 个批次则对照批次诚实显示 `—/无对照批次`，不伪造）。
2. `新进 Top 榜`：本期有、上期无的 code（按本期 rank 升序取前 N，N=20）显示：代码/名称(可空则显示 code)/本期分/上期排名(—)/催化(—)/主因(—)。 
3. `跌出 Top 榜`：上期有、本期无的 code（按上期 rank 升序取前 N）显示：代码/名称/上期分/本期排名/催化(—)/主因(—)。
4. `批次对比` 卡展示真实当前批次日期/batch 与对照批次日期/batch（不再写死“对照批次未运行”）；对照缺失时诚实降级。
5. “催化/主因”库内无来源字段，本单**必须保留 `—` 占位并注明无源**，不得编造。

## §二 范围（白名单，超出即越权）
允许改动（仅）：
1. `web/server.py`：新增 1 个只读 GET 接口（建议 `/api/selection/compare`，参数 `date` 可选，默认最新；内部取目标日与前一有数据日的 selection_results 做集合对比；只读 `prod_ro()`；禁止写库/禁止改选股逻辑）。返回字段至少：`current_date,current_batch,prev_date,prev_batch,entered[],dropped[],has_prev`；每项含 `code,name,rank,score`（name 可从同库可得字段取，无则 null，不阻塞）。允许复用现有 `selection_results` 读取模式。
2. `web/src/api.ts`：新增 `selectionCompare(date?)` 类型与请求（只读 GET）。
3. `web/src/components/WatchView.tsx`：cmp 区接入 compare 数据，渲染新进/跌出两表与批次对比卡真实值；空态诚实（无对照批次/无变动时显示空表+说明，不显示假数据）。

禁止改动：`src/` 因子/选股/信号/交易逻辑、`data/` 任何库文件、`orchestrator/`、`scripts/` 业务脚本、`DashboardView.tsx`/`DataView.tsx`/`BacktestView.tsx`/`SettingsView.tsx`/`common/*`/`layout/*`（除非为通过类型检查必须的最小联动，并在交付件列明）；禁止新增 Python 依赖；禁止新增采集任务。

## §三 交付要求（含交付面硬要求）
1. 交付件：`虚拟团队/流转/交付-DS-DEV-300-D1-D批次变动表接跨batch对比-开发.md`（**必须落 PM 主仓 `虚拟团队/流转/`，不得只留 worktree**）。首行必须 `# 交付：DS-DEV-300`。
2. 三必答齐全：数据口径声明 / 指标来源声明 / 未成交未执行记录（含“本单仅读 selection_results 既有数据，不新增采集/不写库/催化主因无源保留—”）。
3. 取证（原始证据）：给出接口实测样本（curl 或等价）**原始命令输出**证明 `current/prev/entered/dropped` 来自库内真实批次；给出前端构建/类型检查**原始命令输出**；列出改动文件 `git diff --stat` 与关键 hunk；贴 evidence 文件路径 + mtime + size + MD5（工作区/导出落点）。
4. 回归底线：不破坏 WatchView 现有 top/cmp/factor/pos/attr/trade 其他区块渲染；`npm run build`（或项目实际构建命令）通过。
5. 自检：确认未触达禁止目录/文件；确认无写库语句；确认空态诚实。
6. **硬要求（2026-12-12 业主裁定）**：开发/QA 产出（代码 patch/交付件/复核报告/取证）须同批导出到 PM 可读落点（PM 主仓 `虚拟团队/流转/` 或明确共享附件目录）；**未导出=未交付，PM 未读到原件不得粗评/签字/close/入库**。QA PASS ≠ PM 粗评 ≠ 入库。开发/QA 不 commit/push，不 `git add .`/`-A`；仅 PM 逐文件 `git add` 并提交。

## §四 验收判据（逐条 PASS/FAIL）
- E1：`/api/selection/compare`（或等价）只读返回真实对比：`current_date`=库内最新 selection_results 日期，`prev_date`=次新日期；items 含 rank/score/code；仅 1 个批次时 `has_prev=false` 且 entered/dropped 空、prev 字段 null（诚实降级）。
- E2：WatchView `新进 Top 榜`/`跌出 Top 榜` 展示真实跨批次差异（非空库情况下）；`催化/主因` 仍为 `—` 且有无源说明（不伪造）。
- E3：`批次对比` 卡显示真实当前/对照批次日期（或 batch）与计数；无“对照批次未运行”硬编码误导（除非真实无对照）。
- E4：`npm run build`/`tsc` 通过（贴原样输出摘要）；无新增依赖；改动仅白名单文件。
- E5：交付件落 PM 主仓 `虚拟团队/流转/`，首行合规，三必答齐全，含实测证据。
- R1：不写库、不改 `data/`、不改因子/选股/信号逻辑。
- R2：不得声称催化/主因有数据来源（无则 `—`）。
- R3：不得扩大到 D1-E/F/G/H 或排名迁移 slope 图表重做（本单只做两张批次变动表 + 批次对比卡真实值；slope 图可保持现状占位）。
- R11：适用（代码改动）。独立复核由 QA 出 `复核报告-DS-QA-274-*.md`（预取），PM 不写复核报告。
- 提交：开发/QA 不 commit/push，不 `git add .`/`-A`。PM 验收后逐文件提交。

## §五 影响面与冲突
- 触达：`web/server.py`（新增只读端点）、`web/src/api.ts`（新增方法）、`web/src/components/WatchView.tsx`（cmp 区）。与已结案 #622（同文件，已入库）无并行冲突；与在途 #409（暂缓、策略线）无关。
- 不触达：DashboardView/DataView/BacktestView/SettingsView/common/layout/src/data/scripts。

## §六 QA 预取
- R11 复核：`DS-QA-274`（测试质量独立复核，预取）
- 结案：`PM-1324`（PM 结案评审，预取）

（派单完）
