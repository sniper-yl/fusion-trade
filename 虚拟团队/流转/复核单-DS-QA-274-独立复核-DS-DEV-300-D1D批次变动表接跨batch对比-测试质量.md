# 复核单：DS-QA-274 · DS-DEV-300 D1-D 批次变动表接跨batch对比

> **复核单号**：DS-QA-274｜**对应任务**：DS-DEV-300 / #624（Path C 试点，D1-D）
> **派发角色**：PM｜**承接角色**：测试质量
> **派发时间**：2026-12-12｜**R11**：适用（代码改动）
> **派单**：`虚拟团队/流转/派单-DS-DEV-300-D1-D批次变动表接跨batch对比-开发.md`
> **交付件**：`虚拟团队/流转/交付-DS-DEV-300-D1-D批次变动表接跨batch对比-开发.md`（首行 `# 交付：DS-DEV-300`，已落 PM 主仓）
> **PM 粗评**：`虚拟团队/流转/粗评-DS-DEV-300-D1-D批次变动表接跨batch对比-PM.md`（PM 自查，非独立复核）

## 复核范围（按派单 §四 E1-E5/R1-R3）
- E1：`GET /api/selection/compare`（或等价）只读返回真实对比；默认 latest/prev；`has_prev=false` 时 prev_* null、entered/dropped 空、prev_count null。
- E2：WatchView 新进/跌出 Top 榜展示真实跨批次差异（非空库）；`催化/主因` 仍为 `—` 且有无源说明（不伪造）。
- E3：批次对比卡显示真实当前/对照批次日期/batch 与计数；无“对照批次未运行”硬编码误导（除非真实无对照）。
- E4：`npm run build`/`tsc` 通过（原样输出摘要）；无新增依赖；改动仅白名单文件（web/server.py, web/src/api.ts, web/src/components/WatchView.tsx）。
- E5：交付件落 PM 主仓 `虚拟团队/流转/`，首行合规，三必答齐全，含实测证据。
- R1：不写库、不改 `data/`、不改因子/选股/信号逻辑。
- R2：不得声称催化/主因有数据来源（无则 `—`）。
- R3：不得扩大到 D1-E/F/G/H 或排名迁移 slope 图表重做。

## PM 已做的最小自查（供 QA 参考，不替代独立复核）
- 交付件在 PM 主仓存在，首行合规；三必答章节在位（§3/§4/§5）。
- `python3 -m py_compile web/server.py` 通过（PM 实跑）。
- FastAPI TestClient 实测：`/api/selection/compare` 默认返回 200、current=2026-12-11 prev=2026-12-10 has_prev=True entered/dropped=0；`date=2026-11-02` 返回 has_prev=False prev_* null prev_count null entered/dropped 空（PM 实跑，证实 E1 降级路径）。
- DB 实况（只读核对）：selection_results 467 行，2026-11-02~2026-12-11，2026-12-10 vs 2026-12-09 entered=8 dropped=8（与交付件陈述一致）。
- `npm run build`（tsc --noEmit && vite build）通过（PM 实跑）。
- `git diff --stat` 仅 3 文件 +184/-24，白名单内；`git diff` 显示只读 compare 端点与 cmp 区接线，无写库语句。
- 未验：8788 实际运行进程渲染（开发声明未重启8788，渲染为临时 smoke，UNVERIFIED）；原型同视口逐页对照未做。

## QA 要求
1. 独立重跑/复核 E1-E5/R1-R3，不采信开发/PM 自述；给出原始命令输出。
2. 至少核实：只读（无写库）、has_prev=false 降级、entered/dropped 计算与 DB 一致、前端催化/主因仍 `—` 且无源说明存在、build 通过、范围无越界。
3. 若验证 8788 实际渲染，注明端口/进程/是否重启；若未验标 UNVERIFIED，不得写 PASS 代替。
4. 复核报告落盘：`虚拟团队/流转/复核报告-DS-QA-274-独立复核-DS-DEV-300-D1D批次变动表接跨batch对比-测试质量.md`；结论必须明确 PASS / FAIL / PASS_WITH_CAVEAT。
5. 不 commit/push，不 `git add .`/`-A`；完成后 handoff 回 PM。
