# 结案评审：DS-DEV-719（#724）+ DS-QA-356（#729）· 台账 NUL 字节清洗脚本 · PM

> **单**：DS-DEV-719（#724）｜**R11**：DS-QA-356（#729）
> **R11 报告**：`_queue/outbox/DS-QA-356.1/复核报告-DS-QA-356-独立复核-DS-DEV-719-台账NUL清洗脚本-测试质量.md`（MD5 `0a0c466ff37a6682db9037edf85629df`，结论 **PASS**，C1–C9 全过）
> **R11 回执**：DONE `17fb5350d4583e34a6cc96cbd4b874d7`
> **交付件**：`_queue/outbox/DS-DEV-719.1/交付-DS-DEV-719-台账NUL清洗脚本-开发.md`（6,941 B / `f88c6881293e81d3cf5542b46b895253`）
> **patch**：`patch-DS-DEV-719-台账NUL清洗脚本-开发.patch`（14,979 B / **`b983b22994b602b9794490197b3c784e`**）
> **代码**：已临时落码工作区（`scripts/ledger_nul_clean.py` + `orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`，与 clean 树 apply 结果逐字节相同）
> **结论**：**PASS 接受 → 结案**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #724 **待复核**（PM-1668 粗评 PASS）→ 本次 **结案**；#729 **已派发** → **结案** |
| 台账 | PM-1667/1668 派单回合 → 19:38 起工 → 19:48 交付 5 件 → 19:50 accepted；R11 20:30 派（PM-1668）→ 20:57 seal → 21:00 accepted |
| 交付件 | 5,598? 否：**6,941 B** `f88c6881…`（与派单一致）；patch 与 DONE 的**派单登记 MD5 与实物不符**（见 §三 C-1），实物与 `.accepted_manifest.json`、证据 E5 一致 |

## §二 R11 结论（采信并复核）

- DS-QA-356 判 **PASS**，C1–C9 全过：默认只读（真实台账扫描前后 SHA-256 完全不变）、备份前置与失败中止、后置校验 + 原子回滚、四路径单测。
- **PM 独立复核（本轮亲跑，不采信自述）**：
  - `/tmp/cl719`（clean HEAD `eb52d52`）`git apply` 14,979 B patch rc=0，仅落 2 个新文件（`scripts/ledger_nul_clean.py`、`orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`）。
  - 同树 `pytest test_dev719_ledger_nul_clean.py` → **7 passed in 1.12s**。
  - 主仓工作区同名两文件与 clean 树 apply 结果 **逐字节相同**（`diff -q` 无差异）→ 工作区临时落码与 patch 一致，可直接入库。
  - 交付件三处主张（默认只读 / 备份前置 / 后置校验）与代码实现一一对应（脚本 docstring 与 `--apply` 分支实测）。

## §三 CAVEAT 处置

| # | 内容 | 处置 |
|---|---|---|
| C-1 | 派单 §一 第 3、4 项登记的 patch / DONE MD5（`1753831b…` / `44874f54…`）与实物不符（实物 `b983b229…` / `c9e6ad81…`）；**size 完全一致**（14,979 / 251 B） | **登记在案的派单侧登记错误，非交付缺陷**。以实物 + `.accepted_manifest.json` + 证据 E5 为准；本评审记入 §一 正确值。与 DS-QA-355 attempt 1 HOLD 同族 → 已并入 **G-4 指纹登记前置校验** 立项依据（见 PM-1674） |
| C-2 | 派单对 `--apply` 设人闸（PM 手动执行清洗） | **维持不改**：清洗属 C-8 台账写操作，本单只交付脚本，不执行清洗；台账 NUL 的处置另开单或按 `纲领/08` 维护动作走 |

## §四 结案动作

1. 代码入库：`scripts/ledger_nul_clean.py`、`orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`（点名提交，禁止 `-A`/`.`）。
2. 交付件/patch/DONE/证据 5 件复制到 `虚拟团队/流转/` 正式入库（保留 outbox 原样）。
3. 索引 #724 / #729 → **结案**；台账本回合（PM-1675）。
4. 推送 `gitea master`（禁止 origin/gitee）。

*PM · 2026-12-27 · PM-1675 · 结案评审 DS-DEV-719 + DS-QA-356*
