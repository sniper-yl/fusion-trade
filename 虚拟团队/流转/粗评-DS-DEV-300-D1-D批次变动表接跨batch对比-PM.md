# PM 粗评 · DS-DEV-300 · D1-D 批次变动表接跨 batch 排名/分数对比

> **单号**：DS-DEV-300｜**索引**：#624｜**粗评回合**：PM-1325｜**R11**：DS-QA-274（已派测试质量）
> **声明**：本件为「PM 自查，非独立复核」，不采信开发自述，结论均为 PM 亲自实跑。

## 一、流程/交付面
| 项 | 结论 | 依据 |
|---|---|---|
| 交付件落在 PM 主仓可读落点 | PASS | `虚拟团队/流转/交付-DS-DEV-300-D1-D批次变动表接跨batch对比-开发.md`，mtime 12-12 17:31，size 32457 |
| 首行合规 `# 交付：DS-DEV-300` | PASS | 文件首行实读 |
| 三必答在位 | PASS | §3 数据口径声明 / §4 指标来源声明 / §5 未成交未执行记录 |
| 范围白名单 | PASS | `git diff --stat` = web/server.py +123 / web/src/api.ts +29 / WatchView.tsx +56/-24，共 3 文件 |
| 越界 | 无 | 未触达 src/、data/、DashboardView/DataView/BacktestView、orchestrator/、scripts/ |

## 二、产品面（功能完整性·易用性·产品价值）
| 项 | 结论 | 依据 |
|---|---|---|
| 数据已在库、前端已接线（A 类） | PASS | 库内 selection_results 467 行（11-02~12-11，近6日各30条）；compare 端点真实取两期做集合差 |
| 新进/跌出 Top 榜真实差异 | PASS | PM 只读核对 12-10 vs 12-09：entered=8 / dropped=8，与交付件一致 |
| 批次对比卡真实批次 | PASS | TestClient 实测 default current=2026-12-11/S3-20261211204752 prev=2026-12-10/S3-20261210212117 |
| 诚实降级（仅1期） | PASS | `date=2026-11-02` → has_prev=False、prev_* null、prev_count null、entered/dropped 空 |
| 催化/主因无源不伪造 | PASS（交付面） | 前端保留 `—` 并有“无源”说明；R2 满足（QA 独立再核） |
| 8788 实际渲染 | UNVERIFIED | 开发声明未重启 8788，仅临时 vite preview + Playwright 烟测；PM 未做 8788 同视口对照 |

## 三、技术面
- `python3 -m py_compile web/server.py` PASS（PM 实跑）。
- `npm run build`（`tsc --noEmit && vite build`）PASS（PM 实跑，20.90s，dist 产出正常）。
- `git diff --check` 无 whitespace 错误（PM 实跑）。

## 四、粗评结论
**PASS（待 R11 独立复核 DS-QA-274；8788 实际渲染标 UNVERIFIED，是否要求重启 8788 验收由 PM 在复核后决定）**

- 产品面达标：A 类数据接线真实、降级诚实、无伪造来源字段；不构成“误报真值”。
- 遗留/待裁：8788 线上渲染验收（是否本单纳入验收范围，或另开验收动作）。

（PM 自查，非独立复核）
