# 粗评：DS-DEV-722 K-1 改路径判域 attempt 4（R11 FAIL C2 最小补正）· PM

> **单号** DS-DEV-722｜**索引** #733｜**粗评回合** PM-1694（2026-12-28 23:55）
> **结论**：**PASS（重派 R11 DS-QA-359 / #734，仅补核 C2/C3，首轮已过项不重跑）**

## 一、取件核对（attempt 4，queue accepted）

| 件 | size | MD5 |
|---|---:|---|
| `_queue/outbox/DS-DEV-722.4/交付-DS-DEV-722-K1改路径判域-开发.md` | 4371 | `caac5be884de029bc41c9c4d35d9c814` |
| `patch-DS-DEV-722-K1改路径判域-开发.patch` | 33890 | `7375309773ef3a5387c2ef6e76524e18` |
| `DONE_DS-DEV-722.md` | 251 | `6140805069745d9a38d7e999c9f22ffc` |
| `证据-E6-两文件patch自足性.log` | 621 | `c40a60fda05b4b6d717fa17881b878fc` |

E1–E5/E1b/E1c 沿用 attempt 3 机出证据，逐字节复制保留 mtime 与原指纹；E6 为新增实跑。

## 二、R11 FAIL 阻断项补正核验

- QA-359 attempt 2 结论：**C2 FAIL（阻断）**——attempt 3 patch 仅 `scripts/queue_ticket.py`（212/33），漏 `orchestrator/v1/tests/test_dev722_k1_path_domain.py`；其余 C1、C3*、C4–C10 全过，R8 delta 10/10，代码本体通过；触 R7「自述与实物不一致」。
- attempt 4 patch `git apply --numstat` = **2 文件**：`scripts/queue_ticket.py` 212/33 + `orchestrator/v1/tests/test_dev722_k1_path_domain.py` 382/0（698 行 +594/−33）；`git apply --check` 对 clean HEAD `d93f942` rc=0。
- E6 独立树 apply 后两文件与现网逐字节 IDENTICAL，且仅凭 patch 直接跑 `pytest orchestrator/v1/tests/test_dev722_k1_path_domain.py` → **30 passed**，消除 QA 的 C3 字面失败。
- 源码零改动（未重写 attempt 3 已过代码），未触 721/723/纲领/台账本体/生产库；K-1 仅正文告警、patch 目标路径零命中禁改域。

## 三、放行

- **#733 执行中 → 待复核**；**#734 暂缓 → 已派发**（派单尾追加 R10 attempt 4 指纹，票 `_queue/inbox/DS-QA-359.3.md`）。
- R11 仅补核 C2/C3 与 E6 自足性，C1/C4–C10 及 R8 delta 沿用首轮结论（基线漂移按 PM-1691 登记；现网代码 ≠ HEAD 入库基线）。
- R11 PASS 后立即按 §十提交 722 两文件入库（与 721 新测同文件两单按序共存）；禁 `git add .` / `git add -A`。

*PM · PM-1694 · 2026-12-28*
