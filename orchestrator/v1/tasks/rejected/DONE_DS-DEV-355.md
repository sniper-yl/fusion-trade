---
task_id: DS-DEV-355
stage: dev
role: dev
created_at: 2026-12-22T07:13:00Z
done_at: 2026-12-22T07:14:00Z
---

# DONE · DS-DEV-355 · 自流转收尾卫生 —— ① `state/bridge/` 运行时态出库 ② 派单 SOP 补「建卡」

> **单号**：DS-DEV-355　**索引**：#686　**派单回合**：PM-1517　**承接角色**：开发
> **R11**：预取 DS-QA-336（#687），dev 不代判
> **基线**：`ed5acf8`（派单记 `706d258`，本单文件域零变更）　**工作区**：`/tmp/dsdev355_wt`（独立 worktree）

## 产出

- 交付件：`虚拟团队/流转/交付-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.md`
  - MD5：`6c441fdda28bfba856d4be4a2ac3ac13`（332 行）
- patch：`虚拟团队/流转/patch-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.patch`
  - MD5：`168bf6ce6ddd17fee21233e18be6dbda`（1850 行；`git diff --cached --binary HEAD` 导出）

## 三件改动（只动派单允许面）

1. `git rm --cached` 17 个 bridge 跟踪文件（磁盘全保留）；`git ls-files orchestrator/v1/state/bridge/` = 0。
2. `.gitignore` +2 行：`# DS-DEV-355…` 注释 + `orchestrator/v1/state/bridge/`（原 heartbeat/watchdog 两行保留）。
3. `versioning_policy.md`：§2 类别 B bridge 两 json → 整目录（含 recon/ out/，注日期 2026-12-22 + 依据 #686）；§1 类别 A 的 recon/out 两行同步移出。
4. `scripts/dispatch_template.md`：末尾新增 §十一「派单三步 + 三条验证」（+26 行，既有 §零~§十 一字未改，删除行 0）。

## 验证摘要

| 项 | 结果 |
|---|---|
| A1 17 文件磁盘保留 / ls-files 空 / 差集恰 17 | PASS（逐文件 `[ -f ]` True；差集 diff 空） |
| A2 ignore 整目录 | PASS（`.gitignore:44`；check-ignore recon/out/heartbeat 均命中） |
| A3 探针建/删两次 status 逐字节一致，无 `??` | PASS（`cmp` 通过，untracked=0） |
| A4 主仓 `test_m6_346.py` | `14 passed, 75 subtests passed` |
| A5 template 只增 | PASS（`@@ -151,0 +152,26 @@`，删除行 0） |
| A6 policy 同步 | PASS（整目录 + 日期 + #686） |
| 全量回归（worktree 基线 vs 改后） | `13 failed, 402 passed, 84 subtests passed` 两侧完全一致，失败集逐项一致（零新增） |
| `doc_maintenance_check.py` | rc=0（WARN 为既有/待入库状态，交付件 §十-4 已记） |
| data 零写 / 在办单零触碰 | PASS |

## patch apply 口径（必须遵守）

```bash
git apply --cached 虚拟团队/流转/patch-DS-DEV-355-*.patch
git checkout-index -f -- .gitignore orchestrator/v1/config/versioning_policy.md scripts/dispatch_template.md
```

**禁止** `git apply --index` / 裸 `git apply`：实测会把 17 个 bridge 文件从磁盘删除，违反 A1。已在 `/tmp/dsdev355_verify2` 实测两步口径：staged 20（17 D + 3 M）、磁盘 17 文件在、`??`=0。

## 三必答

- 数据口径：不适用（零写库、未改数据/复权口径）
- 指标来源：不适用（无指标计算）
- 未成交：不适用（非交易/回测）

完整 A1–A6 映射、R1–R7 实测、探针输出、template diff、自曝项与 MD5 表见交付件。
