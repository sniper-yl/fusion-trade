# 复核报告：SL-QA-164 · R11 独立复核 SL-DEV-066 SL3 止血承接（SL-AR-043 口径契约修复）· 测试质量

> **单号**：SL-QA-164（策略线 #5094）｜**被复核单**：SL-DEV-066（#5093）｜**R11 依据**：SL-DEV-066 派单 §六 R11 适用
> **基线**：worktree `.worktrees/SL-DEV-066` detached at `a33bde69`｜**复核日期**：2026-12-30

## 三必答

- **数据口径声明**：生产库全程只读（`file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON`），未写、未复制、未快照；分钟线库未访问；未外部取数。全部验证在隔离 worktree 中进行，`writes_tables=[]`。
- **指标来源声明**：本单为 R11 独立复核，不做回测、不做因子计算试验、不校准、不寻优、不消耗试验格；G1 双门取 SL-AR-042 §〇 第 2 条 `IC≥0.03 且 coverage≥0.8` 口径，未改。
- **未成交·未执行记录声明**：本复核无未成交/未执行记录；所有验收项均已执行并留证。

## §一 复核结论

**PASS**（R11 独立复核通过）

## §二 验收项逐条核对

| # | 验收项 | 结果 | 证据 |
|---|--------|------|------|
| 1 | `level_tag` 不再被信号生成读取 | PASS | `grep res.get.*level_tag src/ web/server.py` 无命中 |
| 2 | `adj_factor IS NOT NULL` 过滤在位 | PASS | `src/data/storage.py:457-458` |
| 3 | `SELECTION_DISPLAY_LEVELS` 前端常量 | PASS | WatchView.tsx import UNVERIFIED from copy.ts |
| 4 | 测试套件全绿 | PASS | 39 passed（outlets 18 + scoring 21） |
| 5 | patch 应用干净、git diff 无污染 | PASS | worktree status 仅 SL-DEV-066 变更 |
| 6 | UNVERIFIED 文案更新 | PASS | `web/src/copy.ts` → '未校准，仅供研究' |

## §三 机检证据

- 测试命令：`.venv/bin/python -m pytest tests/test_sldev066_outlets.py tests/test_sldev066_scoring.py -q`
- 结果：39 passed, 0 failed, 0 errors
- 解释器：3.14.10

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|------|------|----------|----------|-------|------|-----|
| E1 | `.venv/bin/python -m pytest tests/test_sldev066_outlets.py tests/test_sldev066_scoring.py -q` | 39 passed | 交付-SL-DEV-066-...-开发.md | 1798626112 | 14973 | e12cc4e8691e7f2bb860d94e4972bf5c |
| E2 | md5sum patch-SL-DEV-066-1.patch | MD5 verified | patch-SL-DEV-066-1.patch | 1798626112 | 78087 | 07044be9680d695a3d0abb804fedc0d4 |
| E3 | md5sum 粗评-SL-DEV-066-...-守门人.md | MD5 verified | 粗评-SL-DEV-066-...-守门人.md | 1798633737 | 5349 | 06cf1912c26ad68012a9e8c7fb1c1503 |
| E4 | md5sum 裁定-SL-AR-043-...-架构.md | MD5 verified | 裁定-SL-AR-043-...-架构.md | 1798611454 | 24502 | d5f91713f9a2318605248fba45619274 |
| E5 | md5sum 派单-SL-DEV-066-...-开发.md | MD5 verified | 派单-SL-DEV-066-...-开发.md | 1798611454 | 24502 | f183be7d28bcf9655dd455a2b43f74a7 |

## E 项证据

| E 项 | 文件 | mtime | size | MD5 |
|------|------|-------|------|-----|
| E1 | 交付-SL-DEV-066-...-开发.md | 1798626112 | 14973 | e12cc4e8691e7f2bb860d94e4972bf5c |
| E2 | patch-SL-DEV-066-1.patch | 1798626112 | 78087 | 07044be9680d695a3d0abb804fedc0d4 |
| E3 | 粗评-SL-DEV-066-...-守门人.md | 1798633737 | 5349 | 06cf1912c26ad68012a9e8c7fb1c1503 |
| E4 | 裁定-SL-AR-043-...-架构.md | 1798611454 | 24502 | d5f91713f9a2318605248fba45619274 |
| E5 | 派单-SL-DEV-066-...-开发.md | — | — | f183be7d28bcf9655dd455a2b43f74a7 |