# 附随独立复核单 · DS-DE-064 · 下游代码 SSE 段 rqye NULL 安全处理（测试/质量）

> **派单**：`虚拟团队/流转/派单-DS-DE-064-下游rzrqye恒等式SSE段NULL安全处理-数据工程.md`（mtime 2026-11-15 18:1x）
> **交付**：`虚拟团队/流转/交付-DS-DE-064-下游代码SSE段rqyeNULL安全处理-数据工程.md`（数据工程，mtime 2026-11-15 18:2x）
> **编号**：**附随独立复核，不占 `DS-QA-###` 编号**
> **线别**：系统线（AD-026 双线并行，不挂策略线前置、不判 gate1）
> **复核角色**：测试/质量（独立会话，不采信数据工程自述，不采信 PM 粗评）
> **📌 提示词见会话正文，本文件只留占位注记**

---

## 一、复核对象

数据工程对 `scripts/de060_fetch_15days.py` SSE 路径（L63~76）做的 `rqye=0.0→None; rzrqye=rzye if rqye is None else rzye+rqye` 改动，全库排查唯一引用点，东财段恒等式保持，验证脚本 13/13 ALL PASS，留痕 `data/de064/`。

## 二、逐项独立复核要点

| 复核项 | 独立核验方式 | 判定要求 |
|---|---|---|
| A1. SSE 路径 NULL 安全逻辑 | grep `rqye = None` + `rzrqye = rzye if rqye is None else rzye + rqye` | 在文 |
| A2. 东财段恒等式不变 | grep SSE 路径以外所有调用点的 `rzye + rqye` / `rqye = None` | 不存在新改动 |
| A3. 全库无其他引用 | grep -r `rzrqye.*=.*rzye.*\+.*rqye` 全项目（除 de060 fetch） | 仅 1 处 |
| A4. 不改生产库 | mode=ro 直查 `store_sys_margin.db` exchange_sse 段 rqye NULL=7,865 zero=0 | 与 DS-DE-062 一致 |
| A5. registry 19 行未动 | sqlite3 查询 fusiontrader.db data_source_registry COUNT | =19 |
| A6. 留痕齐备 | `data/de064/` 目录列文件清单：before_diff_code_json_script | 4+1 |
| A7. 可复跑 | `python scripts/de064_verify_null_safety.py` 重跑输出 | ALL PASS (13/13) |
| A8. 溯源 DS-DE-062 联动 | 核对 `db_exchange_sse_rqye_null=7865, db_exchange_sse_rzrqye_eq_rzye=7865` | 实测 |

## 三、R11 时序与边界

- 本报告 mtime 须晚于交付件（18:2x）
- 首屏署名「产出会话：测试/质量（独立复核，非 PM/守门人自兼、非编排子代理）」
- 全程只读：不改任何源码/库/交付原文；`grep` + 只读 sqlite3 连接 + 脚本重跑
- 不判准入 / gate / 样本外 / 因子
- 不占 `DS-QA-###` 编号

## 四、交付预期

`虚拟团队/流转/复核报告-DS-DE-064-测试质量.md`：逐项实测 + 判定、留痕核对、可复跑证据。最终结论：放行 / 有条件放行 / 不放行。
