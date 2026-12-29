# 粗评：DS-DEV-728 · 写库备份改表级快照 + 派单模板与粗评核查同步 · PM 自查

> **单号** DS-DEV-728｜**索引** #745｜**粗评回合** PM-1740（2026-12-29）
> **被评交付** `虚拟团队/流转/交付-DS-DEV-728-写库备份改表级快照与派单模板-开发.md`（8,633 B / `2202a286b414301f8e39b610d19364e2`）
> **patch** `虚拟团队/流转/patch-DS-DEV-728-table-snapshot-scope-check.patch`（31,338 B / `4bed162bdeea1bbc3c910cb9b66186cb`）
> **结论**：**PASS_WITH_CAVEAT**（C1–C5 全过，4 条 CAVEAT 不阻断 R11）

## 一、受理与取件核验

| 项 | 实算 | 判定 |
|---|---|---|
| 交付件 | 8,633 B / `2202a286…`（与 outbox `DS-DEV-728.1` 逐字节一致） | ✅ |
| patch | 31,338 B / `4bed162b…`（同上） | ✅ |
| 建议条文 | 2,462 B / `738b08f3…`（已导出流转根） | ✅ |
| `scripts/db_snapshot.py` | 25,290 B / `f6602442fbce88a6baee20386e8d4cf5`（与 patch 输出逐字节一致） | ✅ |
| `scripts/backup_scope_check.py` | 6,831 B / `1c61b76b45305317431ec3313240cb28`（新增，与 patch 输出一致） | ✅ |
| 证据矩阵 7 件 | E1–E5 + S1 + S2 MD5 7/7 与交付件一致 | ✅ |

## 二、C1–C5 独立复算

| 判据 | PM 实测 | 判定 |
|---|---|---|
| C1 表级快照等价 | 交付 E1：3 表 COUNT/md5 与源一致、仅含目标表 + `sqlite_sequence`；PM 合成库探针 `--tables t` 产出仅 1 表、`quick_check=ok` | PASS |
| C2 体积匹配 | 交付 E2：294,912 B / 26,243,072 B = 1.12% ≤ 5%；快照/目标表数据 1.014 ≤ 1.5 | PASS |
| C3 整库强制理由 | PM 探针：缺 `--full-db-reason` 被拒（拒绝生成）；带理由 rc=0 且 manifest `mode=full` | PASS |
| C4 轮转与红线 | PM 跑 `.venv/bin/python scripts/db_snapshot.py --selftest` 全过（keep=2、红线保护、R3 缺理由拒绝、R4 表级仅目标表、R5 缺表拒绝）；交付 E4 表级连跑 3 次同族留 2 份、红线三库 0 命中 | PASS |
| C5 粗评工具四态 | PM 探针：table 一致 `VERDICT: PASS` rc=0；缺表 `VERDICT: FAIL` rc=2；full 无理由 FAIL；full 有理由 >1G WARN（交付 E5） | PASS |
| 反例 R1–R4 | E 证据：空表清单拒绝、不存在表拒绝、旧 manifest 缺 mode FAIL、无 manifest FAIL | PASS |

**全量回归（PM 干净 A/B）**：HEAD vs HEAD + 728 两件（`db_snapshot.py`、`backup_scope_check.py`，模板已在 HEAD）
基线 `3 failed, 736 passed, 3 skipped, 97 subtests passed`；打后 `3 failed, 736 passed, 3 skipped, 97 subtests passed`；
失败集逐条相同（`test_g4_fingerprint_check.py` 3 项，环境性）。零新增失败。

## 三、CAVEAT 四条

1. **模板 hunk 已被 729 结案提交提前带入 HEAD**：`git log -S'§二-B 备份范围'` 指向 `8f3d6988`（PM-1735 729 结案）；729 patch 基于含 728 改动的工作区生成，交叉带入 728 的 §二-B。当前 HEAD `scripts/dispatch_template.md` 17,788 B / `89ef3a67…` 已含 §二-B 且该行已按 729 规则写 `.venv/bin/python`。因此 728 patch 整体 `git apply --check` 失败（模板 hunk 不匹配），逐件核对两代码文件可干净应用到 HEAD；入库只提交两代码文件，模板不重复改。
2. **交付件证据矩阵标题为 `## Evidence Matrix（证据矩阵）` 且无 `解释器` 行**：交付 17:02 早于 729 规则派发（17:20）/入库（22:29），`interpreter_version_check.py` FAIL 属追溯适用，不判交付缺陷；R11 报告须用精确 `## Evidence Matrix` + `解释器` 行 `3.14.10`。
3. **派单 §二 基线表失真**：现表列 `db_snapshot.py 25290/f6602442`、`dispatch_template.md 17788/89ef3a67` 为 728 施工后实物（PM-1728 刷新时工作区已含 728 自身改动）；施工前真实基线为交付件自述 `971ce98e` + `db_snapshot.py 10,495/4fb48af0…`、`dispatch_template.md afe3cb4c…`（HEAD `db_snapshot.py` 实算 10,495/`4fb48af0…` 可证）。
4. **建议条文未落笔**：`建议条文-03-开发规范§六-写库备份改表级快照.md` 仅文本，待 R11 通过、结案时由 PM 落笔 `纲领/03-开发规范.md` §六 并登记 `VERSION.md`。

## 四、放行

C1–C5 全过、PM 独立复算一致；放行 R11 独立复核（DS-QA-368 / #754）。R11 须重点独立核实 CAVEAT 1（模板已在 HEAD 的逐件比对）与 CAVEAT 3（真实基线）。

*PM（本会话） · 2026-12-29 · PM-1740 · DS-DEV-728 粗评 PASS_WITH_CAVEAT*
