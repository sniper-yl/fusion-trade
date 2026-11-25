# 派单：DS-QA-115 · 独立复核 DS-DE-202 复权回补收尾（科创50 留 NULL）

> **单号**：DS-QA-115　**索引**：#428　**台账回合**：QA-115（测试/质量真独立会话自取）
> **派发角色**：PM　**承接角色**：**测试/质量（真独立会话，非 PM/架构/数据工程/开发代跑、非子代理）**
> **任务性质**：R11 独立复核（协调线，测试/质量产出复核报告，PM 采信结案）
> **立单时间**：2026-11-26　**优先级**：P0 · 选股管道 R1 阻塞解除前置

---

## 📋 派单前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|--------|----------|----------|-------------|
| **白名单检查** | `grep DS-QA-115 白名单.md` | 否 | PM / 2026-11-26 |
| **读索引实行** | `grep -n "DS-QA-115" 虚拟团队/流转/00-任务闭环索引.md` | 无同编号 | PM / 2026-11-26 |
| **读被复核交付件** | `stat 虚拟团队/流转/交付-DS-DE-202-复权回补收尾科创50-数据工程.md` | mtime 02:42 | PM / 2026-11-26 |
| **三源一致性** | 索引=台账=交付件 | 一致 | PM / 2026-11-26 |

> **派单人确认**：DS-DE-202 收尾已交付（`交付-DS-DE-202-复权回补收尾科创50-数据工程.md`），PM 粗评 PASS（三件事全落地、4 只合规留 NULL），现派测试/质量独立复核。
> **派单人/时间**：PM / 2026-11-26

---

## §一 复核对象

**被复核任务**：DS-DE-202 复权回补收尾（4 只科创50 边界异常按 AR-062 选项③ 落地）
**交付件**：`虚拟团队/流转/交付-DS-DE-202-复权回补收尾科创50-数据工程.md`
**取证目录**：`data/dsde200/`（finalize 阶段：fp_diff_finalize_*.json、fusiontrader_backup_finalize_*.db、anchors.jsonl、finalize_report.md、finalize_result.json）
**改动脚本**：`scripts/dsde202_finalize_star50_null.py`

---

## §二 复核范围（七项硬条件逐项独立复算）

| # | 复核点 | 独立复算方法 | 通过标准 |
|---|--------|--------------|----------|
| **C-1** | 4 只科创50 回补区间全 NULL | 直查生产库 `mode=ro`：4 只 × 11-23/24/25 `adj_factor` 应全 NULL | 12 cell 全 NULL、非空=0 |
| **C-2** | 边界日 11-20 TDX 锚点完好保留（AR-062 硬约束） | 直查 4 只 `2026-11-20` adj_factor vs 期望值（688150=1.041628/688179=3.504376/688188=4.113029/688548=1.024890）| 4/4 保留、未被路线A 回溯值覆盖 |
| **C-3** | quality_ledger 4 条挂账 | 直查 `quality_ledger`：`issue_type='adj_factor_boundary_mismatch'`、resolved=0、detail 含 boundary/tdx_anchor/routeA_backcalc/rel_diff/market=STAR50 | 4 条（id 639-642）|
| **C-4** | 主市场非空率未受影响 | 直查 11-23/24/25 主市场非空率 | 99.92%（5209/5213 等），缺口仅 4 只科创50 |
| **C-5** | fp_diff sha 写前=写后 解释成立 | 1) 验备份（写前）vs 主库（写后）文件级 sha 是否一致 2) 复算行级逻辑指纹 `{null_cells:12, anchor11_20_preserved:4, ledger_rows:4}` | 文件级一致 + 行级指纹正确（in-place 置 NULL 解释成立）|
| **C-6** | 零越权边界 | 1) 不改路线A 公式（`scripts/dsde202_finalize_star50_null.py` 无公式改动）2) 不补科创50 特殊规则 3) 不碰 TDX 锚点行 4) 仅写 stock_daily.adj_factor + quality_ledger | 零越权 |
| **C-7** | 六步写库留痕完整 | 验 `data/dsde200/`：finalize 备份 db、fp_diff_finalize、anchors.jsonl finalize 行、finalize_report.md、finalize_result.json | 六步齐全 |

---

## §三 ⚠️ 特别关注点（PM 亲验发现的 sha 漂移，须测试独立裁定）

**现象**：`anchors.jsonl` finalize 行的 `sha_after=adfb4ec4…` 与主库当前物理 sha `6a8bf973…` **不一致**；但 fp_diff 的 before=after=`6a8bf973…`（文件级一致）。

**PM 初步判定**：finalize 脚本 `sha_after` 在**写入后、checkpoint 前**计算（当时 WAL 未合并、文件字节不同）→ `adfb4ec4`；fp_diff 的 sha 在**读取时 WAL 已 checkpoint** → `6a8bf973`（权威写后真值）。两者对应不同物理时刻，**逻辑指纹（12NULL/4锚点/4台账）完全正确、数据实质无误**。

**测试须独立裁定**：① 确认 `adfb4ec4` vs `6a8bf973` 漂移确系 checkpoint 时机所致、非数据写错；② 确认行级逻辑指纹（12NULL/4锚点/4台账）是权威证据、anchors 的 sha_after 时机缺陷为非阻断留痕问题；③ 若认定 sha_after 时机缺陷需修，标 CAVEAT 转数据工程后续改脚本（**不阻断本单放行**，因逻辑指纹已坐实数据正确）。

---

## §四 R11 三机械校验（硬性前置，缺一不可）

1. **报告 mtime > 复核单 mtime > 交付件 mtime**（时间序正序）
2. **首屏真独立署名**：报告首行必须含 `测试/质量真独立会话`、`非 PM/架构/数据工程/开发代跑`、`非子代理`
3. **取证可复跑**：`data/dsqa115/independent_verification_summary.md` 含全部复核命令、输出、结论，PM 可独立 `bash` 复跑

---

## §五 结论分档

| 档 | 条件 | 处置 |
|---|------|------|
| **PASS** | C-1~C-7 全绿、R11 三机械全过 | PM 采信，DS-DE-200 + DS-DE-202 一并结案，索引 #423/#425/#428 同步转终态 |
| **PASS_WITH_CAVEAT** | 主指标达标但 sha_after 时机缺陷需后续改脚本 | PM 采信挂账，结案 |
| **FAIL** | 任一硬条件不达标（如 TDX 锚点被覆盖、quality_ledger 缺失）| 退回 DS-DE-202 返工，不结案 |

---

## §六 执行约束（红线，违反即无效）

- ✅ **全程只读**：生产库 `mode=ro`、不写任何库
- ✅ **真独立会话**：产出会话＝测试/质量角色会话，**非** PM/架构/数据工程/开发代跑，**非**子代理
- ✅ **取证落盘**：`data/dsqa115/independent_verification_summary.md` 逐项可复跑
- ❌ 禁起子代理、禁装包、禁常驻、禁跑 OOS、禁判 gate/admission、禁代改代码/文档
- ❌ **禁重跑 finalize 脚本**（会再次写库）、禁改交付件原文、禁改索引主表

---

## §七 交付物

| # | 文件/路径 | 性质 |
|---|-----------|------|
| 1 | `虚拟团队/流转/复核报告-DS-QA-115-独立复核-DS-DE-202复权回补收尾-测试质量.md` | 新增 |
| 2 | `data/dsqa115/independent_verification_summary.md` | 新增 |

---

## §八 后续流程

1. **测试/质量真独立会话执行** → 产出复核报告 + 取证
2. **PM 采信**（读报告 + 独立抽查 1-2 项复核命令）
3. **PM 更新索引**：#423/#425 DS-DE-200/202 → 终态、#428 DS-QA-115 → 终态
4. **PM 结案提交**（协调线，PM-582）

---

*PM 派单 · 2026-11-26 · DS-QA-115*