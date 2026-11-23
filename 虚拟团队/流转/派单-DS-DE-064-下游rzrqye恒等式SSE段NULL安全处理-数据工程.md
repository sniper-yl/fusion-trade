# 派单：DS-DE-064 · 下游 rzrqye = rzye + rqye 恒等式在 SSE 段的 NULL 安全处理——数据工程

> **单号**：DS-DE-064（系统线数据工程段，前最大 DS-DE-063，落盘前 `grep -c "DS-DE-064"`=0 未占用）
> **承接角色**：数据工程
> **派发方**：PM（系统线）
> **派发时间**：2026-11-15 18:1x
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **状态**：🆕 **已派发生效·在途**（待数据工程执行交付）

---

## 一、触发与背景

DS-DE-062（SSE 补数段 rqye 填 0 更正）复核报告 §七 已登记移交项：

> 下游对 `rzrqye = rzye + rqye` 恒等式的 SSE 段 NULL 安全处理 —— 数据工程（后续单）

DS-DE-062 将 `sys_margin_stock_daily_hist` 中 `source_tag='exchange_sse'` 的 7,865 行 `rqye` 由 0 改为 NULL。原恒等式 `rzrqye = rzye + rqye` 仅对东财段成立；SSE 段 `rqye` 恒 NULL 后，下游若直接按恒等式计算，会出现 `NULL + rzye` 导致结果 NULL 或计算异常。

本单独立于 DS-DE-062，不改生产库数据，仅做下游代码层面的 NULL 安全处理。

## 二、任务内容（一组）

### 任务 1 · 下游 `rzrqye = rzye + rqye` SSE 段 NULL 安全处理

- **范围**：全项目代码中所有引用 `rzrqye = rzye + rqye` 恒等式的位置（优先排查 `src/`、`scripts/` 及下游计算/展示代码）；
- **处理**：对 `source_tag='exchange_sse'`（SSE 段）的行，`rqye` 为 NULL 时，`rzrqye` 取 `rzye`（即仅计算融资余额，融券余额不可得不参与加总）；东财段（`margin_rzrq_detail_em`）保持原恒等式不变；
- **不改生产库数据**：本单只改代码，不写 `store_sys_margin.db`、不改 `data_source_registry`；
- **留痕**：代码更改记录（diff）、测试用例/验证脚本、运行日志，落 `data/de064/` 或 `scripts/`，可复跑。

## 三、验收标准（5 项）

1. SSE 段 `rqye IS NULL` 时，下游 `rzrqye` 计算不报错、结果等于 `rzye`；
2. 东财段 `rzrqye = rzye + rqye` 恒等式保持不变（真实零语义正确）；
3. 代码更改有 diff 记录，可复跑；
4. 未引入新依赖、未改既有接口签名、未改生产库数据；
5. 全程零越界：不判准入/gate、不触样本外、不构造因子、不跑评估。

## 四、边界与红线

- 不改 `sys_margin_stock_daily_hist` 数据（已由 DS-DE-062 更正完毕）；
- 不改 `data_source_registry`；
- 不判准入终判、不判 gate、不触样本外、不构造因子、不跑 IC/评估；
- 写库唯一通道＝DS-DE-008 六步，本单不写库（仅改代码），如需写库测试数据须走 DS-DE-008。

## 五、闭环路径

交付 → PM 独立只读核验 → 附随独立复核单（测试/质量）→ 复核报告放行 → PM 登记结案（报告未到账前不结案）。
