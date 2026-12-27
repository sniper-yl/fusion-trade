# 粗评：DS-DEV-719 · 台账 NUL 字节清洗脚本（只读扫描 + 可回滚清洗）· PM

> **单号** DS-DEV-719｜**索引** #724｜**评审回合** PM-1668（2026-12-27 20:30）
> **交付件** `_queue/outbox/DS-DEV-719.1/交付-DS-DEV-719-台账NUL清洗脚本-开发.md`（6,941 B / `f88c6881293e81d3cf5542b46b895253`）
> **patch** `patch-DS-DEV-719-台账NUL清洗脚本-开发.patch`（14,979 B / `1753831b75b634b4f7f3f32e5015f424`，2 文件 / 452 行：新建 `scripts/ledger_nul_clean.py` + 新测）
> **回执** `DONE_DS-DEV-719.md`（251 B / `44874f5444f2264d8d324d194801e0d6`）
> **基线** 派单 `8b4ae60`；施工时 HEAD `9cd2fd0`
> **结论**：**PASS**

---

## §一 三源核验

| 源 | 实测 |
|---|---|
| 索引 | #724 **已派发**（PM-1659）→ **待复核** |
| 台账 | PM-1659 派单 → dev 19:50 accepted（19:48 seal）→ `pm_inbox/DS-DEV-719.md` |
| 交付件 | 三件齐 + 证据 5 件（`_evidence/DS-DEV-719/`，4,041 B：E1 1,521 / E2 974 / E3 213 / E4 251 / E5 842） |

## §二 PM 亲核（本轮独立实跑）

| # | 亲核项 | 实测 |
|---|---|---|
| 1 | patch 文件域 | `+++` 两行 = 新建 `scripts/ledger_nul_clean.py` + 新建 `orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`，与派单白名单一致，**0 夹带**；`data/`/`.sql` 命中 0 |
| 2 | clean HEAD 可应用 | `/tmp/dev719r`（HEAD `9cd2fd0`）`git apply --check` rc=0、apply 成功 |
| 3 | 单测绿 | `/tmp/dev719r` 独立复跑 `test_dev719_ledger_nul_clean.py` **7 passed**（T19-1..T19-4 四路径含备份缺失中止/校验失败回滚） |
| 4 | 只读扫描可跑 | 同树跑 `python scripts/ledger_nul_clean.py`（默认只读）→ NUL=2,529、行 84874（offset 7963481–7966009）；**前后 SHA-256 不变**（实测 `29db8f92da05f8962bcded0d292f5a37f97d37b8a5fcbc649ffbec1da978cfbe`，与交付件 §一 一致） |
| 5 | 证据 MD5 复算 | E1–E5 逐件 `md5sum` 与交付件 §四 表 5/5 对拍一致 |
| 6 | 零写库/不 commit | 交付件声明 + patch 无写库调用；本单产物全部在 `scripts/` + tests，未碰 `data/` |

## §三 CAVEAT

无。脚本默认只读、`--apply` 需显式 `--yes` + 备份 + 后置校验（`sha256(before.replace(b"\x00","")==sha256(after))` 且 NUL 归零，失败原子回滚 exit≠0），设计符合 T19-2/T19-3。

## §四 结论

**PASS**：放行 R11 独立复核（**DS-QA-356 / #729**，纯只读）。**台账本体的 `--apply` 清洗由 PM 在 R11 PASS 后手动执行**（本单只交付脚本，不动台账，符合派单 §三「人闸」约束）。

*PM · 2026-12-27 · PM-1668 · 粗评 PASS*
