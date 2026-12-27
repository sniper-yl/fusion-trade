# 粗评 · DS-DEV-722 · K-1 禁改路径改「patch 目标路径判域 + 本线豁免」· PM · 2026-12-28

> **单号** DS-DEV-722｜**索引** #733｜**角色** 开发（系统线）｜**线**：系统线 DS
> **派单基线** `087f138`｜**现 HEAD** `139a8fd`
> **结论**：**PASS**（T22-1~T22-4 落地，patch 对 clean HEAD 可应用、新测 16/16、K-1 判域按设计生效；CAVEAT 1 条见 §三，非阻断）

## §一 四件齐全性 + 指纹（逐件实算）

| 件 | 路径 | size(B) | MD5 | 实测 |
|---|---|---|---|---|
| 交付件 | `_queue/outbox/DS-DEV-722.1/交付-DS-DEV-722-K1改路径判域-开发.md` | 7145 | 8da44cbcc99… | ✅ 首行 `# 交付：DS-DEV-722`，三必答 + Evidence Matrix 七列 |
| patch | `_queue/outbox/DS-DEV-722.1/patch-DS-DEV-722-K1改路径判域-开发.patch` | 22510 | 见派单登记 | ✅ 含 2 文件（`queue_ticket.py` + 新测） |
| 回执 | `_queue/outbox/DS-DEV-722.1/DONE_DS-DEV-722.md` | 251 | 见派单登记 | ✅ stage=dev，未写 done |
| 证据 | `_queue/outbox/DS-DEV-722.1/证据-E1~E5.log` | 56,351 | 见交付件登记 | ✅ 5 件 + E1b |

**指纹机核（G-4，本单 PM 自测）**：`fingerprint_check.py verify` 首跑 FAIL（5 处 MISSING）——**根因是 G-4 工具扫描域漏 `.log` 后缀**，非交付件手抄（5 个 MD5 与实物逐字节一致）。已修工具（补 `.log` 后缀）+ 补单测，复跑 **PASS**（5/5 命中、size 全一致）。

## §二 PM 亲核（实跑，非采信自述）

1. **patch 对 clean HEAD 可应用**：`git archive HEAD` → 独立目录 `git apply --check` **rc=0**；正向 apply 后解出物 `scripts/queue_ticket.py`、`orchestrator/v1/tests/test_dev722_k1_path_domain.py` 与工作区**逐字节一致**（diff -q 无输出）。
2. **新测真跑**：`.venv/bin/python -m pytest orchestrator/v1/tests/test_dev722_k1_path_domain.py -q` → **16 passed**。
3. **代码在位**：`_patch_target_paths()`（619）、`_forbidden_path_hits()`（646）、`_text_domain_refs()`（670）、`_forbidden_domain_refs()`（688）均在 `scripts/queue_ticket.py`；`_patch_target_paths` 出现 2 次（定义 + 调用）。
4. **K-1 判域设计正确性（证据 E3/E4 复看）**：SL 票（正文/patch 提及 `data/` 与 `SL-*`，patch 目标 `src/factors/`）→ **判通过、仅告警**；纯文档无 patch → **K-1 不拦**；DS 票 patch 目标命中禁改域 → 仍判失败。与 T22-1~T22-4 设计口径一致。
5. **未入主仓确认**：`git status --porcelain` 显示 `M scripts/queue_ticket.py` + `?? test_dev722_k1_path_domain.py`——**未入库**，结案时由 PM 点名提交。

## §三 CAVEAT

- **C-1（G-4 工具缺陷，已修）**：`fingerprint_check.py` 扫描域原只覆盖 `.md/.patch/.txt/.json`，漏证据日志常用 `.log` 后缀，对全 `.log` 证据的 722 交付件误判 MISSING。**已补 `.log` 后缀 + 补单测 `test_verify_matches_log_evidence`（7/7 过）**，并用 722 交付件当验收样本复跑 PASS。登记为 G-4 自身缺陷修复，随本单一起入库。

## §四 下一步

- 派 R11 独立复核（DS-QA-359），判据：C1 patch 解出物=交付件声明、C2 新测独立复跑、C3 K-1 判域三态（SL 告警通过/纯文档不拦/DS 域失败）、C4 契约兼容（`check_delivery` 签名不变）。
- 复核通过后 PM 点名提交（`scripts/queue_ticket.py` + 新测 + 本粗评 + 交付件指针）→ 结案评审 → 索引 #733 置「结案」。

*PM · 2026-12-28 · PM-1682 · 粗评 DS-DEV-722*
