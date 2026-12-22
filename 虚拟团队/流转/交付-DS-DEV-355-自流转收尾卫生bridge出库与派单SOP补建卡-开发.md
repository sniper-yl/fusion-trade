# 交付：DS-DEV-355 · 自流转收尾卫生 —— ① `state/bridge/` 运行时态出库 ② 派单 SOP 补「建卡」

> **单号**：DS-DEV-355　**索引**：#686　**派单回合**：PM-1517　**承接角色**：开发（本会话）
> **R11**：预取 DS-QA-336（#687），dev 不代判、不写复核报告
> **基线**：派单记 `706d258`；第一次投递 based on HEAD `ed5acf8`；**第二次投递（本件）patch 重出 against HEAD `ac18086`（PM-1518）**——`ac18086` 仅动管道/台账文件，与本单文件域（`.gitignore` / `versioning_policy.md` / `dispatch_template.md` / `state/bridge/`）零交集，base blob 实测一致（`.gitignore`=`179ad7f`、`dispatch_template.md`=`f799ae2`），`git apply --check` PASS
> **工作区**：独立 detached worktree `/tmp/dsdev355_wt`（改后工作树）；apply 口径验证 `/tmp/dsdev355_verify2`（HEAD `ed5acf8` 干净树）；**第二次 patch 重出 worktree `/tmp/dsdev355_regen`（HEAD `ac18086`，验证后移除）**
> **交付时间**：2026-12-22

> **⚠️ 第二次投递更补（2026-12-22 PM-1518 R7 注记，本件按此修正）**：
> 1. **回执落点修正**：第一次投递的回执投到了骨架「收取通过后的归档目录」（见 §十一 登记），收取侧 `locate` 只扫 `sessions/<role>/` 故看不见 → 卡片停在 dev 未收取（旧回执现居 `tasks/rejected/DONE_DS-DEV-355.md`）。**正确落点 = `orchestrator/v1/sessions/dev/DONE_DS-DEV-355.md`**（front-matter `task_id` / `stage: dev`（= board 当前阶段）/ `role: dev`）。
> 2. **patch 重出**：PM-1518 在 §乙追加「要求 5：回执落点」，须写进 `dispatch_template.md` §十一；因要求 5 晚于第一次 patch（15:09），**patch 已按仅增口径重出**——新 patch MD5 `4cba5143c2da239fbef4bfbde8f99fc0`（1854 行 / 233,891 B），与旧 patch（`168bf6ce6ddd…` / 1850 行）`diff` 仅差 dispatch_template 段的 `index` 行、`@@ +149,33 @@` 计数与新增 4 行（④ 回执落点），其余逐字节相同；`git apply --check` PASS。交付件 + 派单件不在 patch 内（§乙 边界不变）。

---

## §一 改了什么（仅派单允许面）

| # | 改动 | 落点 |
|---|---|---|
| 1 | **17 个 bridge 跟踪文件出库**：`git rm --cached -- <17 路径>`，磁盘文件全部保留（未 `rm`、未 `mv`、未归档） | `orchestrator/v1/state/bridge/{out,recon}/*.md`（17 个，见 §五） |
| 2 | **`.gitignore` 增整目录规则**：`orchestrator/v1/state/bridge/`（+2 行，含 1 行注释；原 heartbeat/watchdog 两行保留不动，整目录行覆盖它们） | `.gitignore:43-44` |
| 3 | **`versioning_policy.md` 同步**：§2 类别 B 中 bridge 由「两个 json」升级为「整目录（含 recon/ out/ 与两只 json）」，注明日期 2026-12-22 与依据 #686；§1 类别 A 中 `bridge/recon/*.md`、`bridge/out/*.md` 两行同步移出（避免 A/B 自相矛盾） | `orchestrator/v1/config/versioning_policy.md:23`（删 2 行 A）、`:38`（B 整目录行） |
| 4 | **`dispatch_template.md` 末尾新增 §十一**（派单三步 + 三条验证 + 不建卡后果含 PM-1517 实测 + `create` 报「已存在于骨架」处置 + **④ 回执落点（PM-1518 要求 5，第二次投递补）**）；既有 §零~§十 一字未改（只增不删，+30 行） | `scripts/dispatch_template.md:152-181` |

**未改**：`虚拟团队/纲领/*`、`orchestrator/v1/*.py`、`orchestrator/v1/adapters/*`、`tests/*`、`data/`、在办单现场（353/354/314 的卡片/hold/PENDING/回执）。

---

## §二 验收 A1–A6 逐条映射

### A1 出库且磁盘保留 —— ✅ PASS

- `git ls-files orchestrator/v1/state/bridge/` 改后 = **0 行**（空）。
- 17 个路径逐个 `[ -f ]` 全 True（worktree `find` 计 17 个文件；主仓磁盘原封未动，主仓桥目录 19 文件含 ignored 两只 json）。
- `git diff --cached --name-only --diff-filter=D HEAD` 排序后与改前 `git ls-files` 17 行**逐行相等**（`diff` 空，见 §五清单）。

### A2 ignore 整目录 —— ✅ PASS

`.gitignore` diff 仅 +2 行（`git diff --cached .gitignore`）：

```diff
+# DS-DEV-355（#686）：桥整目录出库（含 recon/ out/ 与两只 json）；桥产物不再入版本库，磁盘保留
+orchestrator/v1/state/bridge/
```

原 43–44 两行保留（现为 45–46 行）：
```
orchestrator/v1/state/bridge/heartbeat.json
orchestrator/v1/state/bridge/watchdog_state.json
```
未放宽任何其他路径（diff 只此 2 行）。`git check-ignore -v` 实测三条路径均命中 `.gitignore:44`：
```
.gitignore:44:orchestrator/v1/state/bridge/	orchestrator/v1/state/bridge/recon/probe-dev355.md
.gitignore:44:orchestrator/v1/state/bridge/	orchestrator/v1/state/bridge/out/probe-dev355.md
.gitignore:44:orchestrator/v1/state/bridge/	orchestrator/v1/state/bridge/heartbeat.json
```

### A3 污染已止（探针实测） —— ✅ PASS

在 `/tmp/dsdev355_wt` 建 `bridge/recon/probe-dev355.md` 与 `bridge/out/probe-dev355.md`，`git status --porcelain` 与建前逐字节一致；删除探针后再次逐字节一致，`??` 计数 = 0（完整输出见 §六）。
`cmp` 结论：`probe_status_identical`、`after_status_identical`、`untracked_count=0`。

### A4 `test_m6_346.py` 主仓跑仍 14 passed / 75 subtests —— ✅ PASS

主仓实测（只读，未改主仓）：
```
$ cd /home/super/workbuddy/fusion-trade && PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests/test_m6_346.py -q -p no:cacheprovider
..............                                                        [100%]
14 passed, 75 subtests passed in 0.16s
```
磁盘 17 文件全在（A1），`tests/test_m6_346.py` 零改动（R6）。
全量回归计数见 §四（worktree 基线 vs 改后失败集逐项一致，零新增失败）。

### A5 `dispatch_template.md` 只增 §十一 —— ✅ PASS

- `git diff --cached -U0 scripts/dispatch_template.md | grep '^-[^-]' | wc -l` = **0**（无任何删除行）。
- 唯一 hunk：`@@ -151,0 +152,30 @@`（仅在文件末尾 152 行起增 30 行）。
- 既有 §零~§十 编号/语义一字未改；新增 §十一 含：① 三步（落盘派单件 → 索引状态列改「已派发」→ `create` 建卡）、② 三条验证（`board` / `state/hold/<单号>.md` / `wakeup.jsonl` `delivered` 且 `stage`/`role` 正确）、不建卡后果（PM-1517 实测 14 小时空转 / 40 秒内 delivered）、③ `create` 报「已存在于骨架」→ 不得重复建卡、改 `board`/`show`、**④ 回执落点（PM-1518 要求 5，第二次投递补：`sessions/<role>/DONE_<单号>.md` 为唯一投递点，`state/receipts/` 仅收取通过后归档）**。完整 diff 见 §七。

### A6 policy 同步 —— ✅ PASS

`versioning_policy.md`：
- §2 类别 B：原两行 `bridge/heartbeat.json` + `bridge/watchdog_state.json` → 一行整目录：
  `orchestrator/v1/state/bridge/  # 整目录（含 recon/ out/ 与 heartbeat/watchdog_state.json）——DS-DEV-355 #686 · 2026-12-22 变更：DSH 桥退场，桥产物不再承载审计裁决；原 §1 类别 A 的 recon/out 两行同步移出，17 个旧跟踪件已 git rm --cached 出库（磁盘保留）`
- §1 类别 A：移出 `bridge/recon/*.md`、`bridge/out/*.md` 两行（见 §十 自曝项 2）。

---

## §三 反例门槛 R1–R7 实测

| # | 反例 | 实测结果 | 判定 |
|---|---|---|---|
| R1 | 用 `rm` / `git rm`（不带 `--cached`）删文件 | 仅用 `git rm --cached`；17 路径 worktree 逐个 `is_file` True；主仓桥目录仍 19 文件（含 ignored 两只） | ✅ 未触发 |
| R2 | `.gitignore` 只写 `recon/` 漏 `out/` | 写的是整目录 `orchestrator/v1/state/bridge/`；`out/` 与 `recon/` 探针均命中 `.gitignore:44`，status 无泄漏 | ✅ 未触发 |
| R3 | 超范围 `git rm -r --cached state/` | `git diff --cached --name-status HEAD` 仅 **17 D + 3 M**；删除集与改前 `git ls-files bridge/` 逐行相等 | ✅ 未触发 |
| R4 | 把整个 `state/` 或 `orchestrator/` 加 ignore | `.gitignore` diff 仅 +2 行（整目录 bridge 规则 + 注释），无其他路径 | ✅ 未触发 |
| R5 | 改 `dispatch_template.md` 既有节编号/语义 | diff 删除行 = 0，唯一 hunk `@@ -151,0 +152,30 @@` | ✅ 未触发 |
| R6 | 删/改 `test_m6_346.py` 的 `LEAK_BRIDGE` | 改动集无 `tests/`；该文件零改动 | ✅ 未触发 |
| R7 | 把 `state/bridge/` 移到别处或改名 | 路径原样保留；主仓磁盘 17 文件仍原位，桥 `heartbeat.json` 仍由桥写（`ts 2026-12-22T06:49:33Z`, `host dsh-windows`, `mode loop`） | ✅ 未触发 |

---

## §四 全量回归（及 §三-C 其它门槛）

### 4.1 全量 `pytest orchestrator/v1/tests`

| 阶段 | 命令（独立 worktree，`/home/super/workbuddy/fusion-trade/.venv/bin/python`） | 结果 |
|---|---|---|
| 开工前基线（`/tmp/dsdev355_wt` @ `ed5acf8`，未改） | `PYTHONPATH=orchestrator/v1 ... -m pytest orchestrator/v1/tests -q -p no:cacheprovider` | **13 failed, 402 passed, 84 subtests passed** in 54.26s |
| 改后（同 worktree，改动 staged） | 同上 | **13 failed, 402 passed, 84 subtests passed** in 54.00s |

- 失败集**逐项一致**（`diff` 空，`FAILED_SET_IDENTICAL`）：13 failed 均为 worktree 缺 ignored 运行时态（`state/zcode_app/` 等）导致的环境性失败，**零新增失败**（自曝见 §十-1）。
- 主仓 `test_m6_346.py` 亲跑 **14 passed / 75 subtests passed**（见 §二 A4）。

### 4.2 其它门槛

- `python scripts/doc_maintenance_check.py`（用 `.venv/bin/python`）：**rc=0**；输出 WARN 2 项属于既有/待入库状态（① 流转索引差 +1 因本单新增交付件未登记，待 PM；④ 审计游离 A 类含本单待入库件与既有 `_resolved` 件）——非本单代码回归，按 AGENTS 开工自检纳入状态回报。
- **零写库**：`git status --porcelain data/` 为空。
- **不碰在办单**：未写/未删 `state/hold/DS-DEV-353.md` / `DS-DEV-354.md`、`tasks/*/DS-DEV-353|354.json`、`sessions/dev/PENDING_DS-DEV-35*.md`；本会话仅写本单交付件 + patch + 回执，以及 `/tmp/dsdev355_*` 独立 worktree。
- `git status data/` 空；无 `generate`/写库脚本执行；无 R3 消耗。

---

## §五 `git ls-files` 前后差集清单（恰 17 个路径）

改前 `git ls-files orchestrator/v1/state/bridge/`（17 行 = 改后 `git diff --cached --diff-filter=D` 集合，`diff` 为空）：

```
orchestrator/v1/state/bridge/out/DS-DEV-351-4d4c8c2b92.md
orchestrator/v1/state/bridge/out/DS-DEV-351-c81e7c0e47.md
orchestrator/v1/state/bridge/out/DS-DEV-351-d85bbd6473.md
orchestrator/v1/state/bridge/recon/DS-DEV-318-7684725bdc.md
orchestrator/v1/state/bridge/recon/DS-DEV-318-76d5598fbc.md
orchestrator/v1/state/bridge/recon/DS-DEV-345-411ee5a352.md
orchestrator/v1/state/bridge/recon/DS-DEV-345-5ce3d68388.md
orchestrator/v1/state/bridge/recon/DS-DEV-345-8fb0d26841.md
orchestrator/v1/state/bridge/recon/DS-DEV-345-db94d25590.md
orchestrator/v1/state/bridge/recon/DS-DEV-346-44166bea70.md
orchestrator/v1/state/bridge/recon/DS-DEV-346-54aff7e6af.md
orchestrator/v1/state/bridge/recon/DS-DEV-346-5d212e8b10.md
orchestrator/v1/state/bridge/recon/DS-DEV-351-9268bb8312.md
orchestrator/v1/state/bridge/recon/DS-QA-331-4bd3327e3d.md
orchestrator/v1/state/bridge/recon/DS-QA-331-9926c9e00f.md
orchestrator/v1/state/bridge/recon/SL-AR-031-79ed87aa1b.md
orchestrator/v1/state/bridge/recon/SL-AR-032-ab863d143e.md
```

改后 `git ls-files orchestrator/v1/state/bridge/` = **空（0 行）**。
改动集（`git diff --cached --name-only HEAD` 非 bridge 部分）= `.gitignore`、`orchestrator/v1/config/versioning_policy.md`、`scripts/dispatch_template.md`（3 M；合计 20 条 = 17 D + 3 M）。

---

## §六 A3 探针取证（建/删两次 `git status --porcelain` 输出）

> worktree `/tmp/dsdev355_wt`；探针为 `bridge/recon/probe-dev355.md` + `bridge/out/probe-dev355.md`（空文件）。

**建探针前**（`/tmp/dev355_st_before.txt`）：
```
M  .gitignore
M  orchestrator/v1/config/versioning_policy.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-4d4c8c2b92.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-c81e7c0e47.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-d85bbd6473.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-318-7684725bdc.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-318-76d5598fbc.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-411ee5a352.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-5ce3d68388.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-8fb0d26841.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-db94d25590.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-44166bea70.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-54aff7e6af.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-5d212e8b10.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-351-9268bb8312.md
D  orchestrator/v1/state/bridge/recon/DS-QA-331-4bd3327e3d.md
D  orchestrator/v1/state/bridge/recon/DS-QA-331-9926c9e00f.md
D  orchestrator/v1/state/bridge/recon/SL-AR-031-79ed87aa1b.md
D  orchestrator/v1/state/bridge/recon/SL-AR-032-ab863d143e.md
M  scripts/dispatch_template.md
```

**建探针后**（`/tmp/dev355_st_probe.txt`）——与建前逐字节一致（`cmp` 通过）：
```
M  .gitignore
M  orchestrator/v1/config/versioning_policy.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-4d4c8c2b92.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-c81e7c0e47.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-d85bbd6473.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-318-7684725bdc.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-318-76d5598fbc.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-411ee5a352.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-5ce3d68388.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-8fb0d26841.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-db94d25590.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-44166bea70.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-54aff7e6af.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-5d212e8b10.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-351-9268bb8312.md
D  orchestrator/v1/state/bridge/recon/DS-QA-331-4bd3327e3d.md
D  orchestrator/v1/state/bridge/recon/DS-QA-331-9926c9e00f.md
D  orchestrator/v1/state/bridge/recon/SL-AR-031-79ed87aa1b.md
D  orchestrator/v1/state/bridge/recon/SL-AR-032-ab863d143e.md
M  scripts/dispatch_template.md
```
（无新增 `??` 行）

**删除探针后**（`/tmp/dev355_st_after.txt`）——与建前逐字节一致（`cmp` 通过），`grep -c '^??'` = **0**：
```
M  .gitignore
M  orchestrator/v1/config/versioning_policy.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-4d4c8c2b92.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-c81e7c0e47.md
D  orchestrator/v1/state/bridge/out/DS-DEV-351-d85bbd6473.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-318-7684725bdc.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-318-76d5598fbc.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-411ee5a352.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-5ce3d68388.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-8fb0d26841.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-345-db94d25590.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-44166bea70.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-54aff7e6af.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-346-5d212e8b10.md
D  orchestrator/v1/state/bridge/recon/DS-DEV-351-9268bb8312.md
D  orchestrator/v1/state/bridge/recon/DS-QA-331-4bd3327e3d.md
D  orchestrator/v1/state/bridge/recon/DS-QA-331-9926c9e00f.md
D  orchestrator/v1/state/bridge/recon/SL-AR-031-79ed87aa1b.md
D  orchestrator/v1/state/bridge/recon/SL-AR-032-ab863d143e.md
M  scripts/dispatch_template.md
```
探针删除后 `find orchestrator/v1/state/bridge -type f` = 17（磁盘文件未因出库减少）。

---

## §七 `dispatch_template.md` 只增 diff

```diff
diff --git a/scripts/dispatch_template.md b/scripts/dispatch_template.md
index f799ae2..a208b55 100644
--- a/scripts/dispatch_template.md
+++ b/scripts/dispatch_template.md
@@ -151,0 +152,30 @@
+
+---
+
+## §十一 派单三步 + 三条验证（建卡入管道 · 2026-12-22 DS-DEV-355 补）
+
+> **背景**：骨架推进只认 `orchestrator/v1/tasks/*/*.json` 任务卡；只落盘派单件 + 改索引状态列、**不建卡 = 单子不进管道**（此前由 DSH 看板投影代劳建卡，平台退场后暴露）。
+> **不建卡的后果**：PM-1517 实测 DS-DEV-353/354 派单件落盘 **14 小时**、`tasks/` 七目录全空、`wakeup.jsonl` 零投递（0 投递 / 0 回执 / 0 交付，表面「已派发」实则空转）；补 `create` 建卡 + `advance` 后 **40 秒内** 两单各产生 `delivered`（`stage=check` / `role=dev`）。
+
+### ① 派单三步（缺一不可）
+
+1. **落盘派单件**：写 `虚拟团队/流转/派单-<单号>-<简称>-<角色>.md`（前置核实表已填、`pre_dispatch_check.sh <单号>` rc=0）。
+2. **改索引状态列**：本线任务表该单状态列改为「已派发」（受控六词）。
+3. **`create` 建卡（进管道）**：
+   ```bash
+   .venv/bin/python orchestrator/v1/orchestrator.py create --index-row <N> --task-id <单号> --role <DE|DEV|QA|AR> --title "<简称>"
+   ```
+
+### ② 三条验证（派单后 5 分钟内必须看到）
+
+- `orchestrator.py board` 列出该单，且状态与索引词对齐；
+- `orchestrator/v1/state/hold/<单号>.md` 出现（`await_done` 为正常态）；
+- `orchestrator/v1/state/wakeup.jsonl` 出现该单 `delivered` 记录，且 `stage` / `role` 正确。
+
+### ③ `create` 报「已存在于骨架」的处理
+
+说明该单**已在管道**：**不得重复建卡**，改用 `orchestrator.py board` / `show` 查现状；状态若与索引不一致，按流程修正而非重建。
+
+### ④ 回执落点（2026-12-22 PM-1518 补 · DS-DEV-355 本单踩到的坑）
+
+执行方交付回执**必须**投 `orchestrator/v1/sessions/<role>/DONE_<单号>.md`（与本角色 `PENDING_<单号>.md` 同目录，骨架收取侧 `locate` 只扫 `sessions/<role>/`）；`orchestrator/v1/state/receipts/` 只是骨架收取**通过后**归档落点（`v1bridge.collect` 自行 `_move_keep` 过去），**不得作为投递点**。投错目录 → `locate` 看不见 → 卡片停在原阶段不收取（表面已交付、实则空等）。
```

（`git diff --cached -U0 scripts/dispatch_template.md | grep '^-[^-]' | wc -l` = **0**。）

---

## §八 patch 导出与 apply 口径（**重要**）

### 8.1 patch 信息

- 路径：`虚拟团队/流转/patch-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.patch`
- 生成命令：第一次在 `/tmp/dsdev355_wt`（HEAD `ed5acf8`）；**第二次（本件）在 `/tmp/dsdev355_regen`（HEAD `ac18086`），全部改动 staged 后 `git diff --cached --binary HEAD > <patch>`**
- 大小：**1854 行 / 233,891 B**；MD5：**`4cba5143c2da239fbef4bfbde8f99fc0`**（第一次版 1850 行 / `168bf6ce6ddd17fee21233e18be6dbda`，因 PM-1518 要求 5 重出；与旧版 diff 仅 ④ 段 4 行新增 + `index`/hunk 计数，无删除）
- 内容：17 个 `D`（bridge 文件从索引删除，含文件内容删除段以避免"空文件删除"歧义）+ 3 个 `M`（三件文本改动）。`git apply --check` 在 main repo（HEAD `ac18086`）树 **rc=0**（已实测）。

### 8.2 **apply 口径（PM 结案时按此）**

> **必须用 `--cached`，禁止 `git apply --index` 或裸 `git apply`！**
> 实测（`/tmp/dsdev355_verify`）：`git apply --index <patch>` 会把 17 个 bridge 文件**从磁盘删除**（`orchestrator/v1/state/bridge: 没有那个文件或目录`），**违反 A1「磁盘文件必须保留」**。

正确两步（已在 `/tmp/dsdev355_verify2` 干净 `ed5acf8` 树实测通过）：

```bash
P=虚拟团队/流转/patch-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.patch
git apply --cached "$P"
git checkout-index -f -- .gitignore orchestrator/v1/config/versioning_policy.md scripts/dispatch_template.md
```

实测结果（verify2）：staged = **20 条（17 D + 3 M）**；`git ls-files orchestrator/v1/state/bridge/` = 0；磁盘 bridge 文件 = **17**；`git status --porcelain` 的 `??` = **0**；`.gitignore` 第 44 行为整目录规则；`scripts/dispatch_template.md` 末行已在 §十一。
（等价替代：`git apply --cached "$P"` 后手工把三件 `git checkout-index -f --` / 从 patch 工作树复制；核心是 **index 删、磁盘不删**。）

---

## §九 三必答

1. **数据口径**：不适用 —— 本单属工程/仓库卫生，未改任何数据层、因子、复权口径；零写库（`git status --porcelain data/` 为空）。
2. **指标来源**：不适用 —— 不涉及任何指标计算或回测/信号。
3. **未成交**：不适用 —— 非交易执行/模拟盘场景。
4. **补充**：本单未引入/修改复权口径（`adj_factor`/`level_tag` 零触碰）。

---

## §十 如实登记（自曝项 + 独立裁量点）

1. **worktree 全量基线 13 failed 属环境差异（非本单引入）**：`/tmp/dsdev355_wt` 在 `ed5acf8` 干净树、未做任何本单改动时，`pytest orchestrator/v1/tests` 已 **13 failed, 402 passed, 84 subtests passed**（失败集中在 `test_m6_346.py` 5 个 subfail + `test_zcode_adapters.py`/`test_zcode_oneshot.py`，根因为 worktree 缺主仓 ignored 运行时态如 `state/zcode_app/`）。改后结果计数完全一致、失败集逐项相同（零新增失败）。主仓 `test_m6_346.py` 亲跑仍 **14 passed / 75 subtests passed**（本单未动主仓磁盘/索引）。
2. **`versioning_policy.md` 改动超出字面「§2 同步」**：除 §2 两行→一行整目录外，还把 §1 类别 A 中 `bridge/recon/*.md`、`bridge/out/*.md` 两行移出（否则同一路径同时列 A 与 B 自相矛盾）。若 PM 认为 §1 应保留审计声明，可在结案前改回并另注；本交付选择「B 独占整目录」与 .gitignore 一致。
3. **patch apply 风险已实测**（见 §八）：`git apply --index` 会删磁盘，已用 `--cached` + `checkout-index` 两步验证通过；请 PM 严格按此口径。
4. **`doc_maintenance_check.py`**：rc=0；WARN ①（流转索引实际 2517 vs 登记 2516，+1 因本单交付件落盘尚未登记，待 PM 结案时重跑索引）与 WARN ④（审计游离 A 类含本单待入库 patch/交付 + 既有 `_resolved` 件）均属待入库/既有状态，非本单回归。
5. **`dispatch_template.md` 新增节位置**：严格按派单「建议置于 §十 之后，编号 §十一」追加在文件末尾（第 152–181 行，含 §十一 全节 + ④ 回执落点）；既有内容未改。
6. **worktree 临时目录未删**：`/tmp/dsdev355_wt`、`/tmp/dsdev355_verify`、`/tmp/dsdev355_verify2` 留作 PM/QA 复核；按派单「取证临时件结案同批删除」由结案批次清理。
7. **主仓当前状态**：主仓 HEAD（第一次投递 `ed5acf8` → 第二次投递时 `ac18086`）的 17 个 bridge 文件仍为已跟踪（因按 §七-2 未在主仓 apply patch）；待 PM apply 本 patch 后 `git ls-files` 归零。本会话在主仓只新增本交付件、patch、回执三份未跟踪文件，未 stage/commit 任何内容。
8. **未更新 `versioning_policy.md` §0 的历史计数行**（「git ls-files 实测 310 个已跟踪」）：该行是 PM-1498 当时的取证描述，非本单改动范围，保留原文不动；如需刷新由 PM 决定。
9. **回执落点错误（第一次投递，已纠正）**：第一次投递把回执投到了骨架「收取通过后」归档路径一侧（收取侧 `locate` 只扫 `sessions/<role>/`，看不见 → 卡片停在 `dev` 未收取）。第二次投递按 PM-1518 R7 注记**在正确落点重写回执** = `orchestrator/v1/sessions/dev/DONE_DS-DEV-355.md`（front-matter `task_id` / `stage: dev`〔= `board` 实测卡片当前阶段〕/ `role: dev`）。旧错位回执经管道复位现居 `orchestrator/v1/tasks/rejected/DONE_DS-DEV-355.md`，本会话未动；该坑已按 §乙要求 5 写进 `dispatch_template.md` §十一 ④。
10. **patch 重出（PM-1518 §乙追加要求 5）**：要求 5（回执落点）于 15:29 写入派单，晚于第一次 patch 导出（15:09），原 patch 的 §十一 缺 ④。本会话在 `/tmp/dsdev355_regen`（HEAD `ac18086`）apply 旧 patch → 仅在 §十一 末尾追加 ④（+4 行，既有 ①②③ 一字未动）→ `git diff --cached --binary HEAD` 重导出。新 patch MD5 `4cba5143c2da239fbef4bfbde8f99fc0` / 1854 行 / 233,891 B；与旧 patch（`168bf6ce6ddd…` / 1850 行）逐行 diff：仅 dispatch_template 段 `index` 行、`@@ -151,0 +152,30 @@` 计数与 ④ 段 4 行新增，**无任何删除**（其余 hunk 逐字节相同）。`git apply --check` 于 main repo（HEAD `ac18086`，本单文件域零变更）rc=0 实测。A1–A6 全部按现状复验通过（A4 主仓亲跑 14 passed / 75 subtests、A3 探针在 regen worktree 复测不可见、F5 heartbeat ts `2026-12-22T06:49:33Z` 桥仍在跑）。

---

## §十一 MD5 表

| 文件 | 路径 | 行数/大小 | MD5 |
|---|---|---|---|
| patch | `虚拟团队/流转/patch-DS-DEV-355-自流转收尾卫生bridge出库与派单SOP补建卡-开发.patch` | 1854 行 / 233,891 B | **`4cba5143c2da239fbef4bfbde8f99fc0`**（第一次版 1850 行 / `168bf6ce6ddd17fee21233e18be6dbda`，因 PM-1518 要求 5 重出） |
| `.gitignore`（改后） | `.gitignore` | 54 行 | `e5a0fcf883a0a61e21cae9618af64e9c` |
| `versioning_policy.md`（改后） | `orchestrator/v1/config/versioning_policy.md` | 61 行 | `38b680a409d0f20806cb6b12cfc20172` |
| `dispatch_template.md`（改后） | `scripts/dispatch_template.md` | 181 行 | `07307637f2ac40e5d6e51d0e1bfae54a`（第二次；第一次版 177 行 / `ddff4275d1a137d239d585ee6c09ae6c`） |
| 参考（改前） | `.gitignore` @ ed5acf8 | — | `a6399452b9df3ac96fe4f093660926a2` |
| 参考（改前） | `versioning_policy.md` @ ed5acf8 | — | `2db8edb1dcb09ec7e8c05e2ada805ea4` |
| 参考（改前） | `dispatch_template.md` @ ed5acf8 | — | `48859e77fbd0cbd7906ae872cbfd04af` |
| 磁盘保留证据 | `orchestrator/v1/state/bridge/recon/DS-DEV-346-54aff7e6af.md`（未改） | — | `1be1e4cfb9db00d184be97b42ac5f3b0` |
| 交付件 | 本文件 | — | 见回执/台账登记（自指不列） |
| 回执 | `orchestrator/v1/sessions/dev/DONE_DS-DEV-355.md`（第二次投递落点；第一次误落归档路径的回执现居 `orchestrator/v1/tasks/rejected/DONE_DS-DEV-355.md`，不作数） | — | 见回执文件 MD5 |

**验收人请按 `纲领/05 §一` 校验：patch + 交付件 + 回执均已落 PM 主仓可读落点；未导出=未交付已满足。**
