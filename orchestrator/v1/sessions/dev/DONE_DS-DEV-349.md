---
task_id: DS-DEV-349
stage: dev
role: dev
created_at: 2026-12-21T14:40:00Z
done_at: 2026-12-21T15:05:00Z
---

# DONE · DS-DEV-349 · doc_maintenance_check A/B/C 分类升级

> **单号**：DS-DEV-349　**索引**：#676（已派发）　**台账回合**：DEV-099
> **承接角色**：开发（本会话）　**R11**：预取 DS-QA-329（dev 不代判）
> **上游**：PM-1498（versioning_policy.md 落地，commit `226c5dd`）

## 一、改了什么（只动派单允许面）
- `scripts/doc_maintenance_check.py`（+233/−8）：备份与 git 同步项新增
  - `_policy_patterns()`：从 `orchestrator/v1/config/versioning_policy.md` 解析 A（表格）/B（代码块）/C（段落）三类路径 → 正则；**脚本零分类字面量**；
  - `_status_entries()` + `_classify_status()`：`git status -z --untracked-files=all` 逐文件归类 A（未跟踪审计件→WARN）/B（机器态泄漏→WARN）/C（已跟踪 churn→INFO）/U（policy 未覆盖→INFO）；
  - policy 缺失/不可解析 → WARN；输出分类计数 + 明细（前 8）+ 分类动作；
  - `DOC_MAINT_ROOT` 沙箱根覆盖（取证用）与 `_git(strip=False)`（`-z` 原样解析）。
- **未动**：versioning_policy.md 正文、.gitignore、orchestrator 运行逻辑、索引/台账正文、其余 4 项判据。

## 二、验收（§三-A / §三-B）
- A1–A5 全过；R1（A→WARN）/R2（B→WARN）/R3（仅 C→INFO）三条反例全过；附加 R4（只改 policy、脚本零改动 → U 变 B）证明单一源。
- 真实仓：`A 33｜B 0｜C 112｜U 4` → WARN（A 类为 SL-* 待守门人归线件）。
- 硬编码 grep = 0；py_compile OK；patch 双向 check rc=0（基线 `f270dc0`）。
- 证据 `data/dsdev349/`（real_run / r1 / r2 / r3 / r4 / hardcode_grep + build_sandboxes.sh）。

## 三、遗留（详见交付件 §三）
1. 派单称「第 6 项」，现行脚本为第 4 项（`check_backup_and_git`），按语义定位、未改编号；
2. U 类暴露 policy 缺口 5 处（`05-台账.md` / `00-任务闭环索引.md` / `流转/待转发清单.md` / `tasks/test` / `scripts/*`），本单禁改 policy，只登记；
3. ahead/behind 判据用英文关键字、本机 git 输出「领先 21」→ 实际从不触发，且权威远端应改 gitea（PM-1497），本单未动，建议另单。

## 四、交付物
- `虚拟团队/流转/交付-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.md`
- `虚拟团队/流转/patch-DS-DEV-349-doc_maintenance_check-A-B-C分类升级-开发.patch`（309 行，MD5 `03ae93e72202bd7fad9eb467c1caa61f`）
- 本件 `orchestrator/v1/sessions/dev/DONE_DS-DEV-349.md`

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未判 gate；未代签 R11（DS-QA-329 待派）。

*开发（本会话） · 2026-12-21 · DEV-099 · 转 PM 受理 + DS-QA-329 独立复核*