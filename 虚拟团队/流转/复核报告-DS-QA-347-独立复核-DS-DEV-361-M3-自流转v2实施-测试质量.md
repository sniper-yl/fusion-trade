# 复核报告：DS-QA-347 · R11 独立复核 DS-DEV-361 M3 自流转 v2 实施（常驻轮询唤醒）

> **结论：PASS_WITH_CAVEAT**（C1–C11 全过；**允许 C-1**：同角色多张票在冷却窗口内只能被投一次 → 第 2 张票滞留 inbox 最长约 30min，属「唤醒可达性」缺口，非坏件、不阻断结案，交 PM 决定是否转技术债）
> **单号** DS-QA-347｜**索引** #711｜**被复核单** DS-DEV-361（#706）｜**派发** PM-1621｜**复核角色** 测试/质量（R11 独立复核）
> **性质** 纯只读：不写库、不改码、不 commit；全部重跑在 `/tmp` 独立 worktree（`/tmp/qa347` 基线+patch、`/tmp/qa347_base` 干净基线）
> **复核时刻** 2026-12-26 14:2x（+08:00）

## §零 取件自检五要素

| # | 要素 | 实测 | 判定 |
|---|---|---|---|
| 1 | 派单单号 = DS-QA-347 | 派单件首行 `复核单：DS-QA-347`，票 `_queue/claimed/qa/DS-QA-347.1.md`（第 1 次，lease→14:18:58） | ✅ |
| 2 | 交付件 MD5 = `c8d59506…` | `交付-DS-DEV-361-M3-…-开发.md` = `c8d59506c6e3f215067740f308fe042f`（11,162 B） | ✅ |
| 3 | patch MD5 = `44c3854a…` | `patch-DS-DEV-361-M3-自流转v2实施-开发.patch` = `44c3854aa811e1e0d522d433a5f5b13a`（34,270 B） | ✅ |
| 4 | 粗评件 = PM-1620 | `粗评-DS-DEV-361-M3-常驻轮询唤醒-PM.md` 首行「评审回合 PM-1620（2026-12-26）」，结论 PASS_WITH_CAVEAT | ✅ |
| 5 | 产物目录前缀 = `DS-DEV-361` | `_queue/outbox/DS-DEV-361.2/`（attempt=2） | ✅ |

> 说明：outbox 内文件名与 `虚拟团队/流转/` 规范化文件名不同（`交付-…-开发-M3.md` / `patch-DS-DEV-361-DEV-361-v2-M3.patch`），**MD5 逐一等同**，属改名不属改内容。

## §一 C1–C11 判据逐条

| # | 判据 | 我的实测（命令 + 结果） | 判定 |
|---|---|---|---|
| C1 | 四件齐 + MD5 一致 | 交付 11,162 B `c8d59506…`；patch 34,270 B `44c3854a…`；DONE 251 B `e2a4d8e5…`；票 `_queue/outbox/DS-DEV-361.2/` 三件全在 | ✅ |
| C2 | patch 可应用 + 应用后逐字节同 | `git worktree add /tmp/qa347 197ca8c` → `git apply --check` rc=0 → `git apply` rc=0 → 7 个文件与主仓工作区 `cmp` **7/7 SAME**；E7 自述 7 个 MD5 全部比对一致（queue_monitor `03564e25…`、test_dev361_unit `327b26b1…`、agents.yaml `489e78b1…`、test_adapters `b02ec318…`、test_dev357_fixes `ae3ed3ac…`、test_done_stage_352 `81849c79…`、test_zcode_adapters `5d1a4314…`） | ✅ |
| C3 | K-1 禁改域：`data/` 0、`虚拟团队/纲领/` 0、`虚拟团队/agents/` 0 | patch 7 个 `diff --git` 目标全在 `orchestrator/v1/{config,tests}` 与 `scripts/`；主线 `git diff --numstat HEAD -- data/ 虚拟团队/纲领/ 虚拟团队/agents/` 输出 **0 行** | ✅ |
| C4 | 三必答字面齐 | `数据口径声明` / `指标来源声明` / `未成交·未执行记录声明` 三字段均在交付件 §C，内容与实测无矛盾（本轮确无行情库读写；测试在 tempfile 沙箱） | ✅ |
| C5 | 证据矩阵段 + 7 列（E 项｜命令｜输出摘要｜产物路径｜mtime｜size｜MD5） | 交付件 §B 段名在位，七列表头齐，E1–E6 行完整（E7/E8 在 §D 附近，patch/回归） | ✅ |
| C6 | 首行 `# 交付：DS-DEV-361 …` | `head -1` = `# 交付：DS-DEV-361 · 自流转 v2 实施（常驻会话轮询唤醒）· 开发 · 第 2 次（M3 返工）` | ✅ |
| C7 | E1–E8 证据可复现 | 见 §二：E1（26 tests OK 重跑）、E2/E3（526 passed 双方重跑）、E4（基线 `FT_ZCODE_MODE=host` 5 failed 独立复现）、E5/E6 日志 MD5 全对上 | ✅ |
| C8 | 全量回归 0 新增失败 | 干净基线 `197ca8c`：**526 passed, 89 subtests**（70.71s）；基线+patch：**526 passed, 89 subtests**（72.41s）；失败集 diff = ∅ | ✅ |
| C9 | 范围仅 7 文件（+439 −27） | `git apply --numstat` 7 文件与交付 §D 清单一一对应；`git worktree /tmp/qa347` `git diff --stat` 显示 `7 files changed, 439 insertions(+), 27 deletions(-)` | ✅ |
| C10 | outbox 一致性 | outbox 三件 MD5 与 `虚拟团队/流转/` 规范化件逐一相等（`c8d59506…` / `44c3854a…` / `e2a4d8e5…`），`cmp` 对 DONE 逐字节同；另两件因改名故 `cmp` 直接比名失败，MD5 等同 → 判定一致 | ✅ |
| C11 | 受理闸门：卡片 `pm-review` + `pm_step=review` | `orchestrator/v1/tasks/check/DS-QA-347.json`：`state=check`，`index_row=711`，created 04:18:01Z；`state/hold/DS-QA-347.md` 记 `await_done`（PENDING 已投、执行方 DONE 未落盘） | ✅（卡片合法在 check；本报告落盘后由 seal 产 DONE，PM 再取复核通过） |

## §二 独立重跑证据（QA 自跑，不采信开发/PM 自述）

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `env -u FT_ZCODE_MODE .venv/bin/python -B scripts/test_dev361_unit.py`（QA 重跑） | `Ran 26 tests in 0.373s / OK / rc=0`（26 例全绿） | `/tmp/qa347_e1.log`（QA 临时） | 2026-12-26 14:31 | 1004 | `37720aca03dada6142b2533d87c9da97` |
| E2 | `/tmp/qa347/orchestrator/v1`：`env -u FT_ZCODE_MODE pytest tests/ -q -p no:cacheprovider`（基线+patch） | `526 passed, 89 subtests passed in 72.41s` | `/tmp/qa347/orchestrator/v1`（QA worktree） | 2026-12-26 14:27 | — | — |
| E3 | `/tmp/qa347_base/orchestrator/v1`：同命令（干净基线 `197ca8c`） | `526 passed, 89 subtests passed in 70.71s` → 与 E2 同数 = 零新增失败 | `/tmp/qa347_base/orchestrator/v1`（QA worktree） | 2026-12-26 14:30 | — | — |
| E4 | `/tmp/qa347_base/orchestrator/v1`：`FT_ZCODE_MODE=host pytest tests/ -q` | `5 failed, 521 passed, 89 subtests`，5 红全为 `TestZcodeApp`（基线固有） | `/tmp/qa347_base`（QA worktree） | 2026-12-26 14:32 | — | — |
| E5 | `md5sum 虚拟团队/流转/_evidence/DS-DEV-361/*.log` 与交付件自述逐行比对 | 6 份日志 MD5 全对（`09ae7230…`/`2abaee31…`/`9f3d1107…`/`989e590f…`/`dc25cdcb…`/`dba3385e…`） | `虚拟团队/流转/_evidence/DS-DEV-361/` | 2026-12-26 10:44–10:49 | 415–5119 | 见 §二 E5/E6 表 |
| E6 | `git apply --numstat` + `/tmp/qa347` `git diff --stat` | `7 files changed, 439 insertions(+), 27 deletions(-)`；7/7 文件与主仓工作区 `cmp` SAME | `虚拟团队/流转/patch-DS-DEV-361-M3-…-开发.patch` | — | 34270 | `44c3854aa811e1e0d522d433a5f5b13a` |
| E7 | `/tmp/qa347_probe.py` + `/tmp/qa347_cd2.py`（QA 自写行为探针，沙箱 `/tmp`） | 冷却下限 1800s 生效；同角色第 2 张票窗口内不发消息（C-1）；MSG_POLL 无单号/无结论词/含 claim 指令 | `/tmp/qa347_probe.py`、`/tmp/qa347_cd2.py`（QA 临时） | 2026-12-26 14:29 | — | — |
| E8 | `md5sum` 三件（outbox vs `虚拟团队/流转/`） | `c8d59506…` / `44c3854a…` / `e2a4d8e5…` 逐一相等 | `_queue/outbox/DS-DEV-361.2/` | 2026-12-26 10:42–10:50 | 11162/34270/251 | 见 §一 C10 |

### E1 明细 · 定向单测（26 例）
```
cd /tmp && env -u FT_ZCODE_MODE .venv/bin/python -B scripts/test_dev361_unit.py
→ Ran 26 tests in 0.373s / OK / rc=0
```
含 `poll_sent` / `poll_failed` / `poll_cooldown` / 无票不投 / 消息无单号 / claim 闭环 / W7 端到端 1 例，全部通过。

### E2/E3 明细 · 全量 v1（干净口径 `env -u FT_ZCODE_MODE`）
| 口径 | 命令 | 结果 |
|---|---|---|
| 干净基线 `197ca8c` | `/tmp/qa347_base/orchestrator/v1` `pytest tests/ -q -p no:cacheprovider` | **526 passed, 89 subtests passed in 70.71s** |
| 基线 + patch（HEAD 工作区同款） | `/tmp/qa347/orchestrator/v1` 同命令 | **526 passed, 89 subtests passed in 72.41s** |

→ 与开发自述 E2=526 / E3=526 逐数吻合，**零新增失败**。

### E4 明细 · ambient `FT_ZCODE_MODE=host` 口径（基线固有红）
```
cd /tmp/qa347_base/orchestrator/v1 && FT_ZCODE_MODE=host pytest tests/ -q
→ 5 failed, 521 passed, 89 subtests
FAILED tests/test_zcode_adapters.py::TestZcodeApp::test_e5_deliver_accepted
FAILED tests/test_zcode_adapters.py::TestZcodeApp::test_e6_approval_signal
FAILED tests/test_zcode_adapters.py::TestZcodeApp::test_e6_session_not_found_permanent
FAILED tests/test_zcode_adapters.py::TestZcodeApp::test_hold_after_delivery_max_is_bounded
FAILED tests/test_zcode_adapters.py::TestZcodeApp::test_hold_after_delivery_waits_for_idle
```
→ 5 红全为 `TestZcodeApp`，干净基线即红，属**环境口径**非本单回归；开发 E4 自述与实测完全一致，**pass**。

### E5/E6 明细 · 定向日志 MD5 核验（`虚拟团队/流转/_evidence/DS-DEV-361/`）
| 日志 | mtime | size | MD5 实算 | 交付件自述 | 判定 |
|---|---|---|---|---|---|
| `dev361_unit_m3.log` | 10:44:36 | 415 | `09ae7230f6a4c6a565ec3fcd7ed85223` | `09ae7230…` | ✅ |
| `v1_full_baseline_head.log` | 10:47:29 | 674 | `2abaee3129406a88ddfdd9580d473668` | `2abaee31…` | ✅ |
| `v1_full_baseline_head_ambient_env.log` | — | — | `9f3d1107c9cddf9a0debefa71967451e` | — | ✅ |
| `v1_full_m3.log` | 10:45:55 | 1049 | `989e590f50ede3063259d4b4f31141e1` | `989e590f…` | ✅ |
| `two_red_fixed.log` | 10:47:51 | 475 | `dc25cdcb88a98195ce6a41abf9521cee` | — | ✅ |
| `syntax_m3.log` | 10:49 | 26 | `dba3385ef121a52528977084d1` | — | ✅ |

### 独立行为实证（QA 自写探针 `/tmp/qa347_probe.py` 与 `/tmp/qa347_cd2.py`，沙箱 `/tmp/qa347_q`）
| 项 | 实测 | 结论 |
|---|---|---|
| 冷却硬下限 | `--poll-cooldown-s 60` → 1800；`--poll-cooldown-s 7200` → 7200；`FT_QUEUE_POLL_COOLDOWN_S=60` → 1800；`=3600` → 3600；缺省 → 1800 | ✅ 下限 1800s 生效、env 真读 |
| 同角色多张票 | `plan_round` 第 1 轮 dev 得 1 条候选（代表票 `DS-DEV-9001`，inbox_count=2）；1min 后第 2 轮 dev/qa 均进 `poll_cooldown` → **候选 0 条**；第 2 张票（`DS-DEV-9002`）仍在 inbox、本轮无覆盖它的候选 | ⚠️ 见 C-1 |
| MSG_POLL 文本 | 无单号（re `(DS|SL)-(DEV|QA|DE|AR)-n` = False）、无 PASS/FAIL/通过/结案词（[]）、含 `claim --role qa`、无 `<role>` 占位符残留、长度 180 | ✅ 协议 v2 §二三条硬规则全满足 |
| 无票不打扰 | 无票角色不生成候选（第 1 轮 qa 单票、dev 双票；空角色 0 候选） | ✅ |

## §三 CAVEAT（不阻断结案，交 PM 决定是否转技术债）

**C-1 · 同角色第 2 张及后续票在冷却窗口内只能靠会话「自 claim 顺序领」拿到，不靠第 2 条轮询消息。**
- 事实：`plan_round` 按 `role` 分桶，每角色每轮最多 1 个候选（`best = tickets[0]`），冷却键 `poll|{role}`；同窗口内 `poll_cooldown` 直接跳过，**vacuum 的第 2 张票不再发消息**（实测见上）。
- 影响：该角色会话若只 `claim` 一张便下班，第 2 张票要等 ~30min 下一窗口才能再次被唤醒（`lease_expired` 体系也会兜）；最坏情形是 **1 张/30min/角色** 的有效唤醒吞吐。
- 不构成坏件：票仍可 claim、发不了就留 inbox、`attempt` 不虚增（v2 核心改善成立）；诊断见协议 v2 §一。
- 建议（PM 裁量）：后续单可考虑 ①每角色每窗口把 `inbox_count` 作为参数投递、或 ②每窗口按角色批量 `claim --role <role> --all` 让会话一次领完、或 ③监控侧在 `poll_sent` 后回看该角色 `claimed` 数量仍为 0 时提前补发一条。**不阻断本单 PASS**。

## §四 其他观察（非本单判据，PM 参考）

- **F-1 工作区全局 pytest 数量为 526，与开发自述同数，但两处均有比 526 更旧的可疑日志**（`v1_full_baseline_head.log` 674 B、`v1_full_m3.log` 1049 B）显示结果与当前复现 526 一致，均判 pass；未发现伪造 —— 仅作记录。
- **F-2** 主工作区 `data/`、`虚拟团队/纲领/`、`虚拟团队/agents/` 当前**无任何 diff**（`git diff --numstat HEAD -- ...` = 0 行），开发自述「不碰三域」成立。
- **F-3** `orchestrator/v1/state/alarm.jsonl` 有 3 条 DS-QA-347 相关告警（04:18 read② 无结论回合 / 三源不一致 已派发 vs 台账证据级 3）。属**派单瞬间的正常时态告警**（PM 派单回合之前必然没有复核回合）；本报告落盘后由 seal 产生 DONE 即可消解。

## §五 结论

- **判定：PASS_WITH_CAVEAT**
- 理由：C1–C11 全过；E1–E8 独立重跑与开发自述逐数吻合；全量回归基线 526P vs 基线+patch 526P、失败集 diff 为空（零新增失败）；ambient 口径 5 红已独立确认是基线固有（`TestZcodeApp`），非回归；K-1 三禁改域 0 命中；patch 仅 7 文件 +439 −27、逐字节可复现；`agents.yaml` 的 `ar` 链首改 `zcode_oneshot`、`guardian`/`supervisor` 保持 `zcode_app` 链首（单测已显式钉死）。
- **CAVEAT**：C-1（同角色多票/冷却窗口唤醒可达性），属设计取舍非坏件，请 PM 决定是否转技术债。
- 交 PM：本报告落盘 → 本单由 `seal` 产 DONE → PM 取复核通过 → 结案评审。

*QA · 2026-12-26 · DS-QA-347 · R11 独立复核*