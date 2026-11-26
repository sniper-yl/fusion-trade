# 派单：DS-QA-117 · 独立复核 DS-DE-207 方案②重刷（含 AR-063 Q3 判读复核）

> **单号**：DS-QA-117　**索引**：#436　**台账回合**：QA-117（测试/质量真独立会话自取）
> **派发角色**：PM　**承接角色**：**测试/质量（真独立会话，非代跑、非子代理）**
> **任务性质**：R11 独立复核（批量写库级，必派）　**立单时间**：2026-11-26　**优先级**：P0

---

## §一 复核对象

**被复核**：DS-DE-207 方案②重刷（交付件 §10 执行记录，10:53；快照对照 PM-601）
**改动**：`scripts/dsde207_reflash_window.py` + `scripts/dsde207_boundary_selfcheck.py`；库面=stock_daily.adj_factor（11-21~11-25 有行票 15648）+ quality_ledger（21 no_anchor + 639-642 回销）
**取证**：`data/dsde207/`（reflash_result/boundary_selfcheck/fp_diff_reflash207/anchors/重刷前备份 db）、`data/dsar063_k_distribution.json`

## §二 复核点（全部独立复算，库一律 mode=ro，严禁重跑重刷脚本）

| # | 点 | 方法 | 标准 |
|---|---|---|---|
| C-1 | PM 五证快照翻转 | 4 只科创50 f(11-23/24/25)≈锚点（1.041628/3.504376/4.113029/1.02489）；639-642 resolved=1；no_anchor 台账存在；600062 等回锚点基线；主库 sha==anchors 记录 | 五项全中 |
| C-2 | **no_anchor=21 口径复核**（续令原文 270） | 独立 SQL：窗口有行且 11-20 无锚的票数 == 台账条数；并核"270 组多数在 11 月窗口无行"是否属实 | 偏差定性正确（21=真无锚敞口，非漏写 249）|
| C-3 | 锚点行零触碰 | 现库 vs `fusiontrader_backup_reflash207_20261126_104720.db`：≥3 个日期段（含 11-16~11-20 边界段）adj_factor 全行 hash | 全一致 |
| C-4 | 三表边界自证 | 复跑 `boundary_selfcheck.py`（只读）或独立 SQL 重算 T1(5194 锚连续)/T2(窗口事件票)/T3(非事件零扰动) | ALL PASS |
| C-5 | 637 跨基准修正 | 从 k_per_stock 抽 ≥30（含 k>1.3 段），核 f(11-23)==锚点×窗口乘数 | ≥30/≥30 |
| C-6 | **时间序疑点** | 639 detail 内嵌"2026-11-26T10:49:15"晚于 anchors 指纹 10:48:34，但主库现 sha==10:48 记录——独立核：detail 更新是否实际在指纹前提交/或其页字节未变，给出定性（正常 checkpoint 语义 or 留痕瑕疵） | 结论明确；留痕瑕疵→CAVEAT 不阻断 |
| C-7 | AR-063 Q3 判读复核 | 从 k_per_stock.json 复算分布（top 箱占比/1.36 簇占比），核 PM"散布→方案②"触发是否成立 | 一致 |
| C-8 | 零越权 | 未动 11-20 前锚点/禁 fore/无新依赖/不碰回滚基线库（`data/fusiontrader.db.污染版-20261126`、`data/dsde199/*.db` mtime 不变）/fp_diff scope 仅两表 | 全守 |

## §三 R11 三机械 + 分档 + 边界

三机械同前例（mtime 序/真独立署名/取证可复跑）。分档 PASS / PASS_WITH_CAVEAT / FAIL。**全程 mode=ro、禁重跑 reflash 脚本（会再写库）、禁改交付件/索引主表**；取证 `data/dsqa117/`；输出 `复核报告-DS-QA-117-独立复核-DS-DE-207方案二重刷-测试质量.md`。

## §四 到账后

PASS/PASS_WITH_CAVEAT → PM 采信 → **DS-DE-200/202/207 合并转终态、选股管道 R1 正式解除**（台账+索引记录，用户可用）；FAIL → 退回（附库面证据）。

---

*PM 派单 · 2026-11-26 · DS-QA-117*