# 派单：DS-DE-063 · de060 原始产物 rqye 更正（0 → NULL）—— 数据工程

> **单号**：DS-DE-063（系统线数据工程段，前最大 DS-DE-062，落盘前 `grep -c "DS-DE-063"`=0 未占用）
> **承接角色**：数据工程
> **派发方**：PM（系统线）
> **派发时间**：2026-11-15 18:0x
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**（待数据工程执行交付）

---

## 一、触发与背景

DS-DE-062（SSE 补数段 rqye 填 0 更正）交付件 §8 已登记遗留风险：

> `data/de060/margin_15days_exchange.parquet` 中 SSE 段 rqye 仍为 0.0——该 parquet 是 de060 原始抓取产物，未随 DS-DE-062 更正。

DS-DE-062 更正的是生产库 `store_sys_margin.db` 里的 `sys_margin_stock_daily_hist`，与 de060 产物是不同产物，格式和用途不同。**本单独立执行，不影响 DS-DE-062 闭环**。

## 二、任务内容（一组）

### 任务 1 · de060 parquet SSE 段 rqye 0 → NULL

- **范围**：`data/de060/margin_15days_exchange.parquet`，对 `source_tag='exchange_sse'` 的行，`rqye` 列由 0 改为 NULL；
- **不动**：东财主源段（`margin_rzrq_detail_em`）真实零不动，SZSE 段不动，其他字段不动；
- **执行通道**：**DS-DE-008 六步安全协议**（备份 → 副本验证 → 主库写入 → 前后逐表指纹 → 差异核对 → 新锚点）；
- **留痕**：`data/de063/` 目录——备份文件、前后指纹（`fingerprint_de063_before/after.json`）、差异核对报告（`diff_rqye_null_de063.json`）、运行日志、新锚点。

## 三、验收标准（5 项）

1. de060 parquet 中 `exchange_sse` 段 rqye 全为 NULL（直查 `rqye IS NULL` 计数 = 该段总行数）；
2. 原 `rqye=0` 行内矛盾（rqyl>0 ∧ rqye=0）在 SSE 段消除；
3. 行数不变：parquet 总行数与更正前一致；
4. DS-DE-008 六步留痕齐全（备份/前后指纹/差异核对/日志/新锚点在 `data/de063/`）；
5. 全程零越界：不改其他 parquet/库/表、不构造因子、不跑评估、不判准入。

## 四、边界与红线

- 不改 DS-DE-062 已更正的生产库表；
- 不判准入终判、不判 gate、不触样本外、不构造因子、不跑 IC/评估；
- 写库唯一通道＝DS-DE-008 六步，禁直接改库绕过；
- 本单独立于 DS-DE-062，交付后走 PM 核验 + 附随独立复核（按 R11，独立复核归测试/质量，不占 `DS-QA-###` 编号）。

## 五、闭环路径

交付 → PM 独立只读核验 → 附随独立复核单（测试/质量）→ 复核报告放行 → PM 登记结案（报告未到账前不结案）。
