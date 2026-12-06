# 粗评 DS-DEV-071 · 个股抽屉「财务」tab 实现（PM 自查，非独立复核）

> 受理检查 + 粗评：PM-1087 · 2026-12-06 · 索引 #582 · 交付件 12-06（台账回合 DEV-067）
> R11 另派：DS-QA-229，委托 `orchestrator/v1/state/todo/R11_DS-DEV-071.md`

## 一、受理检查

| 项 | 结果 |
|---|---|
| 流程合规 | ✅ 派单 PM-1082（#582，P1 原型未落地项兑现）；台账回合 DEV-067；真独立开发会话（交付首屏自证） |
| 交付件齐全 | ✅ 首行「# 交付：DS-DEV-071」；自报待 PM 受理（R11 预取 DS-QA-229）；三必答齐 |
| 取证落盘非零 | ✅ `data/dsdev071/`（finance_evidence.txt + finance_tab.png + finance_empty.png）3 件全非零 |

## 二、粗评（PM 独立复验）

| 交付声明 | PM 实测 | 结论 |
|---|---|---|
| ① 端点 `/api/finance` 有数据股逐项一致 | 实测 `http://127.0.0.1:8000/api/finance?code=sh.600519` HTTP 200：3 条（2028/2027/2026 最新在前，均值 74.80/70.78/66.84，区间/机构数/行业均值）——与库内 `stock_consensus_eps` 只读查询**逐项一致** | ✅ |
| ② 无数据股空态如实（禁 mock 禁 0 冒充） | 实测 sh.600000（库内 0 行）→ `consensus:[]` HTTP 200 空态（非 500、非 0 冒充）；EPS null 显「—」口径在 tab 实现 | ✅ |
| ③ 端点只读（禁写库/改口径） | 端点函数体 INSERT/UPDATE/DELETE **0 处**，仅 prod_ro + mode=ro 只读查询；库内 40 只股 120 行原样返回 | ✅ |
| ④ tab 占位→EPS 摘要表 | `StockDetailDrawer.tsx` 财务 tab 由 `<Empty description="财务摘要待接入" />` 占位 → EPS 摘要表（六列 Table + source/as_of/fetch_date 标注 + 事实脚注）+ 两级空态——**占位已落地**（PM 核对源码在位） | ✅ |
| ⑤ build EXIT=0 | PM 实跑 `npm run build` **EXIT=0**（✓ built in 22.37s；仅 chunk size 提示性警告） | ✅ |
| ⑥ 白名单 3 文件零越权 | git diff 仅 server.py/api.ts/StockDetailDrawer.tsx 财务 tab 区；styles.css 零改；066/068/069/070 tab 区零触碰（交付声明+源码核对） | ✅（QA-229 复核） |
| **服务端口说明** | 交付实测经 8000 端口（20:08 新实例，已加载新代码）；PM 核验亦用 8000——与 281 登记的 8788 部署惯例并存（8788 为旧实例，端点需重启才可用；**端口不一致属预存在部署事项，非 071 缺陷**，PM 登记知悉） | ✅（如实登记） |

## 三、粗评结论

**PASS（无 CAVEAT）**：端点与库内逐项一致、空态如实、只读确认、占位落地为 EPS 摘要表、build EXIT=0、白名单零越权。按派单 §八 派 R11（DS-QA-229），范围=端点逐项对照 + 空态反例 + 只读性 + tab 渲染（截图复验）+ build 复跑 + 白名单边界。

*PM 自查 · 非独立复核 · 2026-12-06 · PM-1087*
