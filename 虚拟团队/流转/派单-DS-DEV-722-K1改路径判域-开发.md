# 派单 · DS-DEV-722 · K-1 禁改路径：由「全文 grep」改为「patch 目标路径判域 + 本线豁免」· 开发

> **单号** DS-DEV-722｜**索引** #733｜**派单回合** PM-1679（2026-12-27 23:05）
> **角色**：开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **基线**：当前 HEAD（`087f138`）｜**施工对象**：`scripts/queue_ticket.py` + 新测 `orchestrator/v1/tests/test_dev722_k1_path_domain.py`
> **patch 白名单**：仅上述两文件；禁碰 `queue_monitor.py`、`data/`、台账本体、`虚拟团队/纲领/`
> **依据**：监督结论轮次14 G-4 相邻项 + 用户 2026-12-27 点名「seal 第 8 次失败是 K-1 假阳性」；同型先例 PM-1663 C-1；SL-362 台账留痕

---

## §一 问题（可复现）

`_forbidden_domain_refs()` 对**交付件 + patch 全文**做机械 grep，命中三类即判 K-1 失败：
`data/` 路径、`SL-*` 单号 token、`虚拟团队/纲领/*.md` 路径。

**后果**：
- `SL-*` 单的忠实交付件必然引用 `data/`（行情库）与本线 `SL-*` 单号 → **100% 失败**；
- `DS-*` 单在跨线移交时引用 `SL-*` 单号 → 误判；
- 交付件正文说明「禁改路径是 X」这类技术陈述也被判命中（K-1 无法用文字描述自己）。

实测先例：SL-DE-145 第 8 次 seal 失败（21:25）、SL-362、PM-1663 C-1。

## §二 目标（T22-1..T22-4）

- **T22-1**：K-1 判据改为**只判 patch 的目标路径**——解析每个 `diff --git`/`+++ b/<path>` 的 `b/` 目标，命中禁改域才失败：
  - 红线域：`data/**`、`config/*_connector.json`；
  - 跨线域：`SL-*` 单不得改 `scripts/`、`orchestrator/`（DS 代码域）；`DS-*` 单不得改 `src/factors/` 下策略线因子代码（按 `state_map`/线别常量判定，若现无该常量则先落地一个）。
  - **不设** `SL-*` 单号 token、`data/` 文本、纲领路径文本的正文判据。
- **T22-2**：正文中出现上述词只降为 **warning**（写入 seal 输出的 `warnings` 字段或 stderr 前缀 `[warn]`），**不计入 `failed`**，不阻断 seal。
- **T22-3**：无 patch 的纯文档单：K-1 直接 pass（无目标路径可判），不得因正文文字失败。
- **T22-4**：返回结构保持向后兼容——`check_delivery()` 既有调用方读 `(ok, failed_list)` 不变；新增 warning 走附加字段或新函数，不改主签名。

## §三 验收口径

| # | 判据 | 要求 |
|---|---|---|
| A | 回归 | 全仓 `pytest` 与「dev7xx + seam + status_board」相关套件**无新增 FAILED**（贴数字） |
| B | SL 场景 | 构造 SL-* 票 + 含 `data/` 路径与 `SL-*` 单号的交付件与 patch → seal **0 失败**，warning ≥1 |
| C | DS 越界 | DS 票 patch 触 `data/` 或 `config/*_connector.json` → K-1 **失败**（保留拦截力） |
| D | 纯文档 | 无 patch 的交付件含 `data/` 文字 → pass、warning ≥1 |
| E | 兼容性 | `check_delivery()` 签名与既有返回契约不变；`_check_patch`/既有单测全绿 |
| F | 证据 | Evidence Matrix 七列实值（E1–E5），三必答齐，`validate_evidence_matrix=(True, [])` |

## §四 禁止事项

- 禁 `git add .` / `-A`；禁改 `data/`、禁改台账本体、禁改 `虚拟团队/纲领/`（协议条文由 PM 另批）。
- 禁扩大patch 白名单；禁顺手重构 `_check_matrix` 等无关函数。
- 禁把 K-1 改成「永远 pass」——必须保留对 `data/` 与跨线代码域的拦截。

## §五 交付物

1. `交付-DS-DEV-722-K1改路径判域-开发.md`（三必答 + Evidence Matrix 七列）
2. `patch-DS-DEV-722-K1改路径判域-开发.patch`
3. `DONE_DS-DEV-722.md`（stage 写卡片当前阶段，禁写 done）
4. 证据 E1–E5
5. 之后 `seal --tid DS-DEV-722 --role dev --repo-root /home/super/workbuddy/fusion-trade`

*PM · 2026-12-27 · PM-1679 · 派单 DS-DEV-722*
