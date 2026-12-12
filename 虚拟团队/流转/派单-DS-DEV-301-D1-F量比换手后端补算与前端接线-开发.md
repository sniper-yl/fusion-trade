# 派单：DS-DEV-301 · D1-F 自选盯盘/模型批次 量比+换手率 后端补算与前端接线

> **单号**：DS-DEV-301｜**索引**：#625｜**立单回合**：PM-1327｜**结案预取**：PM-1328
> **派发角色**：PM｜**承接角色**：开发
> **任务性质**：前端+后端只读接线（代码改动，A类数据已在库）｜**优先级**：P1｜**立单时间**：2026-12-12
> **上游来源**：方案 `方案-UI数据完备与同花顺交互对标-重做-2026-12-10.md` §8.4「WatchView 选股模块」D1-F（量比/换手空列）+ §8.9 D1-F；用户 2026-12-12 指令「Path C 下一批试点派单 · D1-F」。

## §零 前置状态核实（PM 实查）
- 主仓 HEAD：`b890a0f`（gitea master 已同步，DS-DEV-300 结案批已提交）。
- 索引末行：#624 DS-DEV-300=结案；其余 #620/#621/#622=结案；#409=暂缓（唯一未结案）；无已派发/执行中开发单。
- DS-DEV 最大=300 → 本单取 DS-DEV-301；系统线索引最大行=#624 → 本单取 #625；R11 预取 DS-QA-275；结案预取 PM-1328。
- 现状实查（代码/库，非口述）：
  - `web/src/components/WatchView.tsx` top 区（L166-213）：模型批次 15 列，`量比`(L212)、`换手`(L213) 均 `render: () => DSH` 硬编码空。
  - 数据源已在库：`data/fusiontrader.db` 表 `stock_daily`（code,trade_date,open,high,low,close,volume,amount,... 14,321,856 行）与 `daily_market_cap`（code,trade_date,circulating_mv,source_tag 14,280,227 行）；`selection_results` 467 行（2026-11-02~2026-12-11，近 6 日各 30 条）。
  - 后端已有 `/api/selection/results`（单日选股结果，只读）与 `/api/signals`；**无量比/换手计算接口**。
  - `web/src/api.ts` 有 `selectionResults(date)`，无 metrics 方法。
  - 现有先例：`web/server.py` L1378 `vol_ratio = volumes[-1] / volumes[-6:-1].mean()`（5日均量口径）可复用思路；`prod_ro()` + `query_only` 只读 established。
- 冲突判定：#620/#621/#622/#624 均已结案入库，无并行在途；本单仅触达 WatchView top 区 量比/换手两列 + server 只读新端点 + api.ts，不改 D1-A/B/C/D 已接线区块、不改 selection_results 契约。

## §一 目标（用户可见）
- WatchView 模型批次表 `量比`、`换手` 两列由 DSH 变为真实值：量比 = 当日成交量 / 前 5 个交易日均量；换手率 = 当日成交量 / 流通股本（%）。
- 数据缺失时诚实空态（—），不补造、不报错；无流通股本/无行情场景不得抛错。
- 后端新增只读接口，严格 `mode=ro` + `query_only`；不写库、不改选股/因子/信号逻辑。

## §二 范围（白名单 / 禁止项）
**允许改动（仅此 3 个文件 + 交付/流转证据）：**
1. `web/server.py` — 新增只读 `GET /api/selection/metrics`（或等价只读端点），计算量比/换手；只读 `prod_ro()`。
2. `web/src/api.ts` — 新增 `selectionMetrics(date?)` 方法与类型。
3. `web/src/components/WatchView.tsx` — top 区量比/换手两列接真实值（其余 13 列不动）。

**禁止：**
- 修改 `src/` 因子/选股/信号/交易逻辑；修改 `data/` 任何库文件；修改 `orchestrator/`、`scripts/`。
- 修改 `DashboardView.tsx`、`DataView.tsx`、`BacktestView.tsx`、`SettingsView.tsx`、`common/*`、`layout/*`、`views/sec-three`、`styles.css`。
- 修改 `selection_results` 表契约/其他已结 D1 区域（D1-A/B/C/D）。
- 新增依赖、采集脚本、schema 变更、写库语句。
- `git add .` / `git add -A` / commit / push（仅 PM 逐文件提交）。

## §三 交付要求（含交付面硬要求）
1. 交付件：`虚拟团队/流转/交付-DS-DEV-301-D1-F量比换手后端补算与前端接线-开发.md`（**必须落 PM 主仓 `虚拟团队/流转/`**）。首行必须 `# 交付：DS-DEV-301`。
2. 三必答齐全：数据口径声明 / 指标来源声明 / 未成交未执行记录（含「本单仅读 stock_daily+daily_market_cap 既有数据，不新增采集/不写库/空态诚实」）。
3. 取证（原始证据）：接口三场景实测（有数据/无流通股/无行情）原始命令输出；前端构建/类型检查原始输出；改动文件 `git diff --stat` 与关键 hunk；evidence 文件路径 + mtime + size + MD5。
4. 回归底线：不破坏 WatchView 其他区块（top 其余 13 列、cmp、factor、pos、attr、trade）渲染；`npm run build`（或项目实际构建命令）通过。
5. 自检：确认未触达禁止目录/文件；确认无写库语句；确认空态诚实；确认 `mode=ro`+`query_only`。
6. **硬要求（2026-12-12 业主裁定）**：开发/QA 产出（代码 patch/交付件/复核报告/取证）须同批导出到 PM 可读落点（PM 主仓 `虚拟团队/流转/`）；未导出=未交付，PM 未读到原件不得粗评/签字/close/入库。QA PASS ≠ PM 粗评 ≠ 入库。开发/QA 不 commit/push，不 `git add .`/`-A`；仅 PM 逐文件 `git add` 并提交。

## §四 验收口径（E1-E5，开发自检+QA复核均须对照）
- **E1**：后端只读接口返回真实量比/换手；`mode=ro`+`query_only` 未被破坏；无写库语句。
- **E2**：量比 = 当日成交量 / 前 5 个交易日均量，与库内 `stock_daily.volume` 复算一致。
- **E3**：换手 = 成交量 / 流通股本（circulating_mv/close），与库内 `daily_market_cap` 复算一致；无流通股本场景两列显示空态，不补造、不报错。
- **E4**：空态：无当日行情 / 无流通股本场景，两列显示空态，不补造、不报错；`mode=ro` 未被破坏；diff 仅命中声明文件；R-C1 未破；其他已结 D1 区域未被改动。
- **E5**：构建：前端 `tsc`/`build` 通过；后端接口三场景（有数据/无流通股/无行情）可复现。

## §五 影响面与冲突核对
- #620 DS-DEV-296（结案）：DashboardView sectorQuad；与本单无文件交集（本单仅 WatchView top 两列 + server 只读端点 + api.ts）。
- #621 DS-DEV-297（结案）：DashboardView 动量表；无交集。
- #622 DS-DEV-298（结案）：WatchView 因子表现表（cmp）；本单仅 top 区两列，不触达 cmp 因子表。
- #624 DS-DEV-300（结案）：WatchView cmp 区批次对比；本单不触达 cmp 区。
- #409 SL-AR-006-OOS-FULL-R（暂缓）：策略线/架构判定，无代码文件交集。
- 其他：索引无已派发/执行中开发单。本单与 D1-E（5日真实收益）/D1-G（费后占比）/D1-H（数据页覆盖列）无文件交集可后续并行，但本单先单派。

## §六 PM 交付（回执）
- 新单号 + 派单文件路径
- 影响面清单与冲突核对结论
- 试点约束、验收口径已写入任务单（逐条对勾）
- R11 适用（代码改动）预取 DS-QA-275；结案预取 PM-1328
