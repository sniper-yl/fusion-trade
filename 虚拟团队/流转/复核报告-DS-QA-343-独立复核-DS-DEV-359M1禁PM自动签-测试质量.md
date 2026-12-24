# 复核报告：DS-QA-343 · R11 独立复核 DS-DEV-359 自流转维护小单（M1/F-5 禁 PM 自动签）

> **单号**：DS-QA-343｜**索引**：#703｜**派发回合**：PM-1598｜**角色**：测试/质量（R11 独立复核）
> **被复核单**：DS-DEV-359（#701）｜**基线**：`f138601`（派单 §四；当前 HEAD `2ad1517` 已含 PM 放行提交，隔离验证一律在 `git archive f138601` 干净树进行）
> **性质**：纯文档/只读复核（不写库、不改码、不 commit、未碰索引/台账）
> **被复核交付件**：`虚拟团队/流转/交付-DS-DEV-359-自流转维护小单-开发.md`（11,965 B，MD5 `eb7fcef4e4798f743503af200ef3028b`）
> **被复核 patch**：`虚拟团队/流转/patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch`（24,458 B，MD5 `a13ed5eb83f6eeb6bc7e77aac1b66fae`）
> **独立性**：独立会话、独立干净树、独立探针（自写 `/tmp/dsqa343_probe/probe_qa343.py`，不引用开发测试模块）；不采信开发/PM 自述

## §〇 结论

**PASS_WITH_CAVEAT**（不阻断）

- C1–C6、C8–C10 全部通过；M1 四例行为契约与幂等/零投递/不记 backoff 经独立探针亲核成立。
- **C-1（带注，不阻断）**：patch 改动 4 文件，超出白名单 2 文件（`wakeup.py` + 新增 `test_dev359_fixes.py`）；多出的 `test_wakeup.py`（35 行改）与 `test_done_stage_352.py`（23 行改）经逐行核对，**均为断言级旧断言改写（旧断言预设「pm 审阅轮自动投递」与新 M1 契约冲突）+ 纯测试新增，零实现逻辑** → 按 C7 同意 CAVEAT，不判 FAIL。
- 全量回归对照：基线 484 用例（5F+1E，均环境预置缺口）→ patch 后 491 用例（同 5F+1E 逐字相同，+7 新用例全绿），零新增失败。

## §一 取件自检（五要素）

| 项 | 核对结果 |
|---|---|
| ① 派单件 | `虚拟团队/流转/派单-DS-QA-343-独立复核-DS-DEV-359M1禁PM自动签-测试质量.md` 在位，46 行 / 4,404 B |
| ② 被复核交付件 | 在位；MD5 = `eb7fcef4e479`（全值 `eb7fcef4e4798f743503af200ef3028b`）= 派单头一致 |
| ③ 被复核 patch | 在位；MD5 = `a13ed5eb83f6`（全值 `a13ed5eb83f6eeb6bc7e77aac1b66fae`）= 派单头一致 |
| ④ 判据条数 | 派单 §二 C1–C10 共 10 条，逐条独立探针 |
| ⑤ 报告落点 | 本文件（先落骨架再逐项追加，§〇 现已填实） |
| 邻单指纹 | 指向 359/343，未指向 340/341/342/344 → 非错单 |

## §二 判据逐项（C1–C10）

| # | 判据 | 独立探针结果 | 判定 |
|---|---|---|---|
| C1 | 三件齐 + MD5 + 可应用 | 交付件/patch 在位且 MD5 与派单头一致；`git archive f138601` → `git apply --check` rc=0、`git apply` rc=0；解出 4 文件 md5 与当前 HEAD 同路径逐字节一致（`cmp` SAME，wakeup.py `5f36c60a…`） | ✅ |
| C2 | M1 四例行为契约 | 独立探针直调 `wakeup.run()`：①pm+pm-review → 0 adapter 调用、`pm_inbox/DS-DEV-958.md` 落盘（含 task_id/stage/reason=pm_sign_not_automatable）、`wakeup.jsonl` 仅 `manual_sign_required`；②pm+test-review → 同①；③qa+test（非 pm 角色）→ 1 次投递 + `delivered`、无 `manual_sign_required`；④pm+test（非签字段 stage）→ 1 次投递 + `delivered`、无 `manual_sign_required` | ✅ |
| C3 | 幂等 | 同 (tid, stage) 连跑两次：adapter 调用均 0；`pm_inbox` 仍 1 份、内容逐字节相同、mtime 不变；`manual_sign_required` 事件仅 1 条 | ✅ |
| C4 | 不入 backoff / 不写 delivered | ①② 事件序列仅 `manual_sign_required`，无 `delivered`、无 `escalated`/`exhausted`、无 wake_count 递增；代码层 `manual_sign_required` 分支在 backoff/max_wakes 计数前 return（wakeup.py L878-889） | ✅ |
| C5 | R3 不变式 | `wakeup.py` 内 `safeio.v1_write(` 唯一写点 count=1（L305，经 `_v1_write` 统一入口）；patch 未新增因子试验、未触碰 `data/`、未消耗 R3 | ✅ |
| C6 | 零越权 | `git apply --stat`：4 文件 = `wakeup.py`（+103）+ `test_dev359_fixes.py`（+228 新增）+ `test_wakeup.py`（+35/−）/ `test_done_stage_352.py`（+23/−）；未改 `scripts/`、`v1bridge.py`、`orchestrator.py`、`state_map.py` | ✅ |
| C7 | 扩围定性复核 | 4 文件 vs 白名单 2：多出 `test_wakeup.py` 与 `test_done_stage_352.py`；逐 hunk 核对**仅断言级改写**（`assertTrue(spawn)`→`assertFalse(spawn)` + `manual_sign_required` 断言 + `delivered` 阶段列表调整）及纯测试新增（`test_pm_review_manual_sign_not_escalated`），**无任何实现逻辑** | ✅ 同意 CAVEAT |
| C8 | 生产实据 | `state/pm_inbox/DS-QA-342.md`（654 B，12:20:50）字段为 `stage: test-review`/`待签动作：close`；`DS-DEV-359.md`（658 B，16:31:01）与 `DS-DEV-360.md`（658 B，17:35:54）字段为 `stage: pm-review`/`待签动作：accept/review`；front-matter 8 字段（task_id/stage/role/event/reason/created_at/hold/card_state）与 `pm_manual_sign_request()` 输出逐字段一致 | ✅ |
| C9 | 回归 | 隔离树 `python3 -m unittest tests.test_dev359_fixes`：Ran 6 OK（0.157s）；全量 `unittest discover -s tests`：patch 后 Ran 491（5F+1E），pristine 基线 Ran 484（同 5F+1E，失败点逐字相同：`test_zcode_adapters` 5 项需 ZCode 宿主 + `test_ds_dev_354_stage` import error）→ 零回归，净增 7 用例全绿 | ✅ |
| C10 | 报告规范 | 本报告含 Evidence Matrix 七列，E1–E5 行首恰为 E1…E5，七列齐（E 项/命令/输出摘要/产物路径/mtime/size/MD5） | ✅ |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum 交付-DS-DEV-359-*.md patch-DS-DEV-359-*.patch`；`git archive f138601 \| tar -x -C /tmp/dsqa343 && cd /tmp/dsqa343 && git apply --check <patch>` | 交付 `eb7fcef4e479…`、patch `a13ed5eb83f6…`；`apply_check_rc=0` `apply_rc=0`；4 文件与 HEAD 逐字节 SAME | `/tmp/dsqa343`（干净基线树）；`虚拟团队/流转/交付-DS-DEV-359-自流转维护小单-开发.md`；`虚拟团队/流转/patch-DS-DEV-359-M1-F5-PM签字段零spawn-开发.patch` | 交付 2026-12-24 16:24:24；patch 2026-12-24 16:29:06 | 交付 11965 B；patch 24458 B | 交付 `eb7fcef4e4798f743503af200ef3028b`；patch `a13ed5eb83f6eeb6bc7e77aac1b66fae` |
| E2 | `python3 /tmp/dsqa343_probe/probe_qa343.py`（独立沙箱直调 wakeup.run()，四例 + 幂等） | case1 pm+pm-review: calls=0 inbox=1 events=[manual_sign_required] PASS；case2 pm+test-review: 同 PASS；case3 qa+test: delivered PASS；case4 pm+test: delivered PASS；idempotency: 二次跑 inbox 仍 1 份/内容同/mtime 同/事件 1 条 PASS；`ALL_PASS=True` | `/tmp/dsqa343_probe/probe_qa343.py` | 2026-12-24 20:47（本回合） | 探针脚本字节见文件 | — |
| E3 | `cat orchestrator/v1/state/pm_inbox/*.md`；`grep manual_sign_required orchestrator/v1/state/wakeup.jsonl` | DS-QA-342.md（654 B，stage=test-review，待签 close）；DS-DEV-359.md / DS-DEV-360.md（各 658 B，stage=pm-review，待签 accept/review）；8 个 front-matter 字段与实现一致；wakeup.jsonl 有 `manual_sign_required` 生产事件 | `orchestrator/v1/state/pm_inbox/DS-QA-342.md`、`DS-DEV-359.md`、`DS-DEV-360.md` | 12-24 12:20:50 / 16:31:01 / 17:35:54 | 654 / 658 / 658 B | 生产件（非交付件，不设 MD5 判据） |
| E4 | `cd /tmp/dsqa343/orchestrator/v1 && python3 -m unittest tests.test_dev359_fixes`；`python3 -m unittest discover -s tests`（对照 `/tmp/dsqa343_base` 基线同跑） | 定向 Ran 6 OK 0.157s；全量 patch 后 Ran 491 FAILED(failures=5, errors=1)，基线 Ran 484 FAILED(failures=5, errors=1)，失败集合逐字相同（5×test_zcode_adapters + 1×test_ds_dev_354_stage import error，环境预置缺口）；零新增失败 | `/tmp/dsqa343_probe/full_suite.log`；`/tmp/dsqa343_probe/base_suite.log` | 2026-12-24 20:50（本回合） | 491 / 484 用例 | — |
| E5 | `grep -c "safeio.v1_write(" wakeup.py`；`git apply --stat <patch>`；逐 hunk 审 `test_wakeup.py`/`test_done_stage_352.py` diff | `safeio.v1_write(` count=1（L305）；patch stat 4 文件 +373/−16（wakeup.py +103、test_dev359_fixes.py +228、test_wakeup.py +35/−、test_done_stage_352.py +23/−）；两额外测试文件仅断言级改写 + 纯测试新增，无实现逻辑 | `/tmp/dsqa343/orchestrator/v1/wakeup.py`；patch 文件 | 2026-12-24 16:29:06 | wakeup.py 见 md5 | wakeup.py `5f36c60a5dcd0897516c3bad114a7b39` |

## §三 红线 / 约束核对

- **R11 独立性**：本报告由独立 QA 会话产出；clean 树验证、自写探针、独立重跑全量对照，未采信开发/PM 自述数字。
- **R3**：仅测试/文档动作，零因子试验、零数据面改动、`data/` 零写入。
- **R7（写库红线）/复权口径**：本单不触碰行情库与复权口径，无影响。
- **工作区边界**：全部探针在 `/tmp` 隔离树 + `tempfile` 沙箱运行；未向仓库 `state/` 写入（生产 `pm_inbox` 仅只读查看）；未 commit/push、未改索引/台账/角色文件。
- **结论口径**：PASS_WITH_CAVEAT（附件 C-1：patch 4 文件扩围属断言级，同意 CAVEAT）。

## §四 CAVEAT 逐条

- **C-1（带注，不阻断）**：patch 超白名单 2 文件的额外 2 个测试文件（`test_wakeup.py`、`test_done_stage_352.py`）为旧断言与新 M1 契约冲突的必要同步（断言级改写）+ 1 个纯测试新增，无实现逻辑；同意 PM 粗评 CAVEAT 定性，不判 FAIL。
