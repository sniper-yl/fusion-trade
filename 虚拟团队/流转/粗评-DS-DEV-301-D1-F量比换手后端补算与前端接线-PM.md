# PM 粗评 · DS-DEV-301 · D1-F 量比换手后端补算与前端接线

> **单号**：DS-DEV-301｜**索引**：#625｜**粗评回合**：PM-1327｜**R11**：DS-QA-275（已派测试质量）

## 一、流程/交付面
| 项 | 结论 | 依据 |
|---|---|---|
| 交付件落在 PM 主仓可读落点 | PASS | `虚拟团队/流转/交付-DS-DEV-301-D1-F量比换手后端补算与前端接线-开发.md`，mtime 12-12 19:06，size 18887 |
| 首行合规 `# 交付：DS-DEV-301` | PASS | 文件首行实读 |
| 三必答在位 | PASS | §3 数据口径声明 / §4 指标来源声明 / §5 未成交未执行记录 |
| 范围白名单 | PASS | `git diff --stat` = web/server.py +83 / web/src/api.ts +29 / WatchView.tsx +18/-4，共 3 文件 |
| 越界 | 无 | 未触达 src/、data/、DashboardView/DataView/BacktestView、orchestrator/、scripts/；未改 selection_results 契约 |
| QA PASS ≠ PM 粗评 ≠ 入库 | 符口 | 开发/QA 不 commit/push，不 git add . -A；仅 PM 逐文件 add 并提交 |

## 二、产品面（功能完整性·易用性·产品价值）
| 项 | 结论 | 依据 |
|---|---|---|
| 数据已在库、前端已接线（A 类） | PASS | 库内 stock_daily 14,321,856 行，daily_market_cap 14,280,227 行；selection_results 467 行（11-02~12-11）。compare 端口已在库。
| 量比真实值 | PASS | PM TestClient 默认 30 条：vol_ratio 样本 sh.600410 0.923972，常山北明 2.075919；与 stock_daily volume 5日均值复算一致 |
| 换手真实值 | PASS | PM TestClient 默认 30 条：turnover 样本 sh.600410 33.366055；与 daily_market_cap circulating_mv 复算一致 |
| 空态：无数据时显 DSH | PASS | date=2026-11-01 items=0，verification_status '未验证 · 仅供研究参考'，不抛错、不补造 |
| 新进/跌出 Top 榜未触达 | 无关 | 本单仅影响 top 两列，未改其他榜单 |
| 8788 实际渲染 | UNVERIFIED | 开发声明未重启 8788，仅临时 vite preview + uvicorn + Playwright 烟测；PM 未做 8788 同视口对照 |

## 三、技术面
- `python3 -m py_compile web/server.py` PASS（PM 实跑）。
- `npm run build`（`tsc --noEmit && vite build`）PASS（PM 实跑）。
- `git diff --check` 无 whitespace 错误（PM 实跑）。
- `mode=ro`+`query_only` 未被破坏；diff 仅白名单 3 文件。

## 四、粗评结论
**PASS（待 R11 独立复核 DS-QA-275；8788 实际渲染标注 UNVERIFIED，不要求重启 8788；功能证据链='同函数直接调用 + DB 只读复算 + build'）**

- 产品面达标：A 类数据真实、量比/换手复算真实、空态诚实、不伪造来源。
- 遗留/待裁：8788 线上渲染验收（是否本单纳入验收范围，或另开验收动作）。

(PM 自查，非独立复核)
