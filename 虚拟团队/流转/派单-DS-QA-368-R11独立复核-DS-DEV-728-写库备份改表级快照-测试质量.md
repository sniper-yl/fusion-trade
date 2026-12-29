```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

# 派单：DS-QA-368 · R11 独立复核 DS-DEV-728 写库备份改表级快照 + 派单模板与粗评核查同步 · 测试质量

> **单号** DS-QA-368｜**索引** #754｜**派单回合** PM-1740（2026-12-29）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1
> **被复核单**：DS-DEV-728（#745）· 第 1 次交付
> **施工基线**：交付件自述 `master@971ce98e`；729 已先行结案入库（HEAD `8f3d6988`），本单待 R11 通过后结案入库

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #745 | 已派发 → 本单受理通过 → 待复核（PM-1740） | PM 2026-12-29 |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-728-写库备份改表级快照与派单模板-开发.md` | 8,633 B / `2202a286b414301f8e39b610d19364e2` | PM 2026-12-29 |
| patch | `虚拟团队/流转/patch-DS-DEV-728-table-snapshot-scope-check.patch` | 31,338 B / `4bed162bdeea1bbc3c910cb9b66186cb` | PM 2026-12-29 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-728-写库备份改表级快照与派单模板-PM自查.md` | PASS_WITH_CAVEAT（C1–C5 全过，4 条 CAVEAT） | PM 2026-12-29 |

## §一 取件指纹（被复核单交付物，只读）

| 文件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-728-写库备份改表级快照与派单模板-开发.md` | 8633 | `2202a286b414301f8e39b610d19364e2` |
| `虚拟团队/流转/patch-DS-DEV-728-table-snapshot-scope-check.patch` | 31338 | `4bed162bdeea1bbc3c910cb9b66186cb` |
| `虚拟团队/流转/粗评-DS-DEV-728-写库备份改表级快照与派单模板-PM自查.md` | 4412 | `7794d30e8a480488de917f23929f089b` |

## §二 复核判据（C1–C5 + R1–R5，须独立复算，不采信交付件/PM 自述）

1. **C1 表级快照正确性**：`scripts/db_snapshot.py` 新增 `--tables` 只备份指定表（DDL/索引/触发器/`sqlite_sequence`），逐表 `COUNT(*)` + md5 与源一致、未声明表不含；独立用合成库或交付 E1 复跑验证。
2. **C2 体积匹配**：表级快照 ≤ 源库 ×5% 且 ≤ 目标表数据 ×1.5；独立核实 E2 实测数字。
3. **C3 整库强制理由**：缺 `--full-db-reason` → rc≠0 且不产快照；带理由 → 成功且 manifest `mode=full` 含理由原文；独立复跑。
4. **C4 轮转与红线保护**：`--selftest` 全过；同族 keep=2、manifest 同步轮转；红线三库 0 命中候选；独立复跑 `--selftest` 与 `data_copy_sweep.py --selftest`。
5. **C5 粗评工具四态**：`scripts/backup_scope_check.py`：table 一致 PASS、table 缺表 FAIL、full 无理由 FAIL、full 有理由 >1G WARN；四组各给命令 + rc + 判定行，独立复跑。
6. **反例 R1–R5**：空表清单拒绝、不存在表拒绝、旧 manifest 缺 `mode` FAIL、无 manifest FAIL、只跑语法检查不算验证（交付须以实测为准）。
7. **零越权与回归**：不改 `data/`、不写生产库、不改纲领正文、不改 `scripts/data_copy_sweep.py`；全量回归干净 A/B 失败集相同（PM 实测 `3 failed/736 passed` vs `3 failed/736 passed`，3 项 g4 环境性）。

## §三 CAVEAT 四条（须独立核实，不得采信自述）

1. **模板 hunk 已被 729 结案提交提前带入 HEAD**：`8f3d6988`（PM-1735）含 728 的 `dispatch_template.md` §二-B；当前 HEAD 模板 17,788 B/`89ef3a67…` 已含该段且按 729 规则写 `.venv/bin/python`。请逐件核实：728 patch 整体 `git apply --check` 失败仅因模板 hunk 已在 HEAD；`scripts/db_snapshot.py` 25,290 B/`f6602442…`、`scripts/backup_scope_check.py` 6,831 B/`1c61b76b…` 与 patch 输出逐字节一致且可干净应用到 HEAD；确认 HEAD 模板 §二-B 与交付要求一致、无功能缺失。
2. **交付件证据矩阵标题为 `## Evidence Matrix（证据矩阵）` 且无 `解释器` 行**：交付 17:02 早于 729 规则派发；`interpreter_version_check.py` FAIL 属追溯适用。R11 报告本身须用精确 `## Evidence Matrix` + `解释器` 行 `3.14.10`。
3. **派单 §二 基线表失真**：现表列 728 施工后实物（`db_snapshot.py 25290/f6602442`、`dispatch_template.md 17788/89ef3a67`）；施工前真实基线以交付件自述 `971ce98e` + `4fb48af0…` / `afe3cb4c…` 为准（HEAD `db_snapshot.py` 10,495/`4fb48af0…` 可证）。
4. **建议条文未落笔**：`虚拟团队/流转/建议条文-03-开发规范§六-写库备份改表级快照.md` 仅文本，待 R11 通过后 PM 落笔 `纲领/03-开发规范.md` §六 并登记 `VERSION.md`。

## §四 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；结论字段 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；三必答齐全。
- 不采信开发/PM 自述，全部命令独立实跑并把输出落盘留证；禁写库、禁改 `data/`、禁代签结案。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
