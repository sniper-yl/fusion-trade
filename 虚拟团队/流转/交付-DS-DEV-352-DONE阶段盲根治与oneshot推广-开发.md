# 交付：DS-DEV-352 · DONE 阶段盲判据根治 + `zcode_oneshot` 推 dev/de/pm（开发）

> **单号**：DS-DEV-352　**索引**：#680　**台账回合**：DEV-101（本回合）　**派单**：PM-1510
> **承接角色**：开发（本会话）　**R11**：适用，预取 **DS-QA-333**（dev 不代判、不写复核报告）
> **基线**：HEAD `b929502`（= 派单 commit；工作区独立 `/tmp/dsdev352_wt`，未在 PM 主仓改任何文件）
> **结案预取**：PM-1511　**结论自评**：PASS 候选（§四 分档由 PM / R11 判定）

---

## §一 范围与影响面（先看这个）

**做了两件，且只做这两件（派单 §一 甲/乙）**：

1. **D1 根治**：DONE 判定从「单号键」改为 **`(单号, 阶段)` 复合键**，`wakeup.py` 与 `adapters/zcode_oneshot.py` **共用同一实现** `orchestrator/v1/done_receipt.py`。
2. **`agents.yaml` 推广**：`zcode_oneshot` 前置到 **dev / de / pm** 三角色链首；`qa` 保持；`ar / guardian / supervisor` **零改动**；兜底顺序不变。

**未做（派单 §七 零越权边界）**：不修 D2/D3/D4（`three_read.subject_level` / 读③交付件口径 / `dispatch --id --stage`）、不推 `ar/guardian/supervisor`、不改 `DONE` 命名契约主体、不判 gate、不写 `复核报告-*.md`、不写索引/台账（本交付件与回执除外）、不并入 DS-DEV-345 阶段 2。

**文件面（10 个，全部在 §十-④ 清单内）**：

| # | 文件 | 性质 | 行数 |
|---|---|---|---|
| 1 | `orchestrator/v1/done_receipt.py` | **新增**（唯一实现） | 201 |
| 2 | `orchestrator/v1/wakeup.py` | 修改 | +71/−? |
| 3 | `orchestrator/v1/adapters/zcode_oneshot.py` | 修改 | 64 行变更 |
| 4 | `orchestrator/v1/config/agents.yaml` | 修改 | 8 行变更 |
| 5 | `orchestrator/v1/tests/test_done_stage_352.py` | **新增**（14 例） | — |
| 6 | `orchestrator/v1/tests/test_zcode_oneshot.py` | 修改（夹具补 `stage:`） | 3 处夹具 |
| 7 | `orchestrator/v1/tests/test_wakeup_completion_contract.py` | 修改（夹具补 `stage: dev`） | 2 处夹具 |
| 8 | `orchestrator/v1/tests/test_dev337.py` | 修改（夹具补 `stage: dev`） | 1 处夹具 |
| 9 | `orchestrator/v1/tests/test_zcode_adapters.py` | 修改（期望链） | 期望表 |
| 10 | `orchestrator/v1/tests/test_adapters.py` | 修改（期望链） | 期望表 |

> **第 6–10 项是既有测试的夹具/期望适配，不是新增用例**——按派单 §十-④ 第 4 行「如并入既有测试文件须在交付件声明」在此声明：因判据改为复合键，旧夹具里**裸写 `DONE_<tid>.md`（无 `stage:`）** 的回执在新判据下属于「无阶段证据」→ 按 fail-safe 判未完成（这是**预期行为**，不是回归），故给这些夹具补上其卡片阶段对应的 `stage:` frontmatter（check / dev），并把两处「链首类型」期望表同步为推广后的真实链。详见 §六「如实登记」。

**实盘零触碰**：未在真实 `orchestrator/v1/state/` 与 `sessions/` 下写任何伪造 DONE（沙箱一律 `mock.patch.object(safeio, "V1_ROOT", tmp)`，与既有 `WakeupSandbox` 同款）；未 `git add`/`commit`；未动 `data/`、未碰分钟线库。

---

## §二 §三-A 正向门槛逐条映射（A1–A6）

### A1 复合键 + 两处共用同一实现 ✅

| 调用方 | 位置 | 实际代码 |
|---|---|---|
| `wakeup._done_landed` | `orchestrator/v1/wakeup.py:396-405` | `return done_receipt.done_landed(task_id, stage, role, root=_v1_root())` |
| `adapters/zcode_oneshot._done_exists` | `orchestrator/v1/adapters/zcode_oneshot.py:87-96` | `return done_receipt.done_landed(task_id, stage, role, root=_v1_root())` |

**唯一实现**：`orchestrator/v1/done_receipt.py`（新建 201 行）——
- `done_landed(task_id, stage, role=None, root=None, observations=None) -> bool`：复合键判定本体；
- `stage_events(task_id, stage, role=None, root=None, observations=None) -> dict`：可观测结果（`done/hits/unattributed`，给 wakeup 写日志）；
- `other_stage_hits(...)`：同单**别阶段**回执（只告警，**不得**当本阶段完成）；
- `declared_stage / infer_stage / stage_of / iter_done_files / candidate_dirs`。

**wakeup 侧接入点（3 处）**：
- `wakeup.py:447`（`clear_on_progress` 的 episode 解除）：`if _done_landed(tid, r.get("role"), stg)` —— `stg = r.get("stage")` 在作用域；
- `wakeup.py:646`（**投递前** 新增复合键判定）：`pre_res = done_receipt.stage_events(...)`，`done=True` → 写 `event=completed, channel="(stage-composite)", done_stage, done_hits` 并 `continue`（不重投）；`done=False` 时把 `unattributed` 观测串进 `warnings`；**注意不阻塞投递**——这正是 A2/R1 的入口保证；
- `wakeup.py:708`（投递后 `completed` 分支）：改用 `stage_events`，新增字段 `done_stage`/`done_hits`，观测进 `warnings`。

**zcode_oneshot 侧接入点（2 处 + 1 个 helper）**：
- `_deliver` 开头 `done_receipt.stage_events(...)`（`done` → `turn_state="completed"`, `skipped_duplicate=True`）；
- `other_stage_hits(...)` → 生成可观测串「阶段 X 未见回执，但同单其它阶段回执在案 → …（按未完成处理，值得重投）」，经 `_note_obs` 串进 `DeliveryResult.detail`；
- `_note_obs(res, obs)`（静态方法）：把观测串成 detail 的一部分（A3「留可观测日志」的落点）。

**两处口径一致的单元证据**：`test_done_stage_352.py::TestA1SameImplementation::test_a1_both_callers_agree` —— 同一组写盘场景（dev 回执在案）下，`wakeup._done_landed(tid,"dev")` 与 `_done_exists(tid,"dev")` 返回值逐一致；`test_a1_stage_scopy_downstream` 证 test/pm-review 两处同判 False。

**「阶段证据为何不可被伪造 / 错认」**（派单 §一 甲.2 要求写明）：
1. **主判据 = 回执 frontmatter `stage:`**。回执是角色写盘、随审计链落 `state/receipts/` 的**正文一部分**；伪造它等同于篡改审计件（既有红线「伪造 DONE」兜底）。它**不是**由路径/任务号前缀猜的——旧缺陷正是「文件名含单号即算」，本实现显式禁掉该联想（`done_receipt.py:24` 注释）。
2. **存量回执（无 `stage:`）的唯一机械来源 = 归档时戳文件名** `DONE_<tid>_<YYYYMMDDhhmmss>.md`（`_STAMP_RE`，8+6 位纯数字）——由 `advance` 收取当刻命名，不依赖正文、不依赖角色自述；存量语料实测该形态只出现在 `test` 阶段收尾（QA 复核产出被归档），故 `_LEGACY_STAMP_STAGE = "test"`。
3. **无法归属 → 判未完成**（`unattributed`，附可观测告警），绝不当命中。
4. **目录不参与阶段判定**：`sessions/<role>/` 与 `state/receipts/` 同为候选集，不按目录名猜 stage（存量样本已核：`sessions/qa/` 下也有 check/dev 阶段件）。

### A2 DS-DEV-351 场景复现 ✅（与 R1 同一组用例）

`test_done_stage_352.py::TestA2DSDEV351Scenario::test_a2_test_stage_spawns_even_with_dev_receipt`：
- 沙箱落 `DONE_DS-DEV-352-A2.md`（`stage: dev`）→ 以 test 阶段跑 `run_wakeup` →
  - `state/oneshot` 出现新状态文件 `*__test.json`（**spawn 已发生**，确定性证据）；
  - `wakeup.jsonl` 对应 `delivered` 事件的 `stage == "test"`、`role == "qa"`；
  - **断言 `skipped_duplicate` 事件为空**。

### A3 存量 88 份回执向后兼容 ✅

| 样本形态 | 判据结果 | 证据 |
|---|---|---|
| `stage: <当前阶段>` | **命中 → completed** | `test_r5_stage_receipt_completed_no_redeliver` |
| `stage: <别的阶段>`（如 dev 回执查 test） | **不命中**（`other_stage_hits` 告警） | `test_a2_*`、`test_r1_*` |
| 无 `stage:` + 时戳归档件 `_YYYYMMDDhhmmss.md` | 推断 `test` → 仅当当前阶段= test 才命中 | `test_a3_stamped_legacy_archive_is_test_stage` |
| 无 `stage:` + 无时戳（`unattributed`） | **判未完成 + 可观测告警** | `test_a3_legacy_no_stage_not_completed`、`test_r2_legacy_receipt_redelivers_with_observation` |
| frontmatter 有 stage 但文件名带时戳 | **stage 优先**（时戳只在无 stage 时启用） | `test_a3_stage_declared_wins_over_stamp` |

**真实语料扫描**（`/tmp/dsdev352_receipt_corpus.json`，149 个 `DONE_*` 文件：`state/receipts/` 88 + `sessions/*/` 60 重叠去重）：
- declared stage 分布：dev 48 / test 43 / 无 stage 38 / check 10 / qa 6 / ar 3 / done 1；
- 无 stage 38 份中，无时戳不可归属（`unattributed`）**37 份** → 一律判未完成 + 告警；时戳件 1 份 → 归 `test`；
- 结论：**没有一份存量回执产生假「已完成」**；面板里旧的「已归档即可跳过」语义被严格收窄为「本阶段才可跳过」。

### A4 `agents.yaml` diff ✅

```diff
--- a/orchestrator/v1/config/agents.yaml
+++ b/orchestrator/v1/config/agents.yaml
@@ -12,11 +12,17 @@
 roles:
   pm:
     adapters:
+      # DS-DEV-352 推广（Gap-1）：先修 D1「DONE 阶段盲」再推 —— zcode_oneshot 前置到
+      #   pm/dev/de 三角色链首（与 qa 同款：一次性非 resume，无 resident_deactivated）。
+      #   D1 修复 = (单号, 阶段) 复合键判据（done_receipt.done_landed），depend on 本单；
+      #   观察期回滚：本行删去 zcode_oneshot 即回落 zcode_app（见交付件）。
+      - {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
       - {type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_PM_SESSION}"}
       - {type: orca_cli, binary: "${ORCA_BIN}", session: "${FT_PM_ORCA_SESSION}"}
       - {type: fs_queue}
   dev:
     adapters:
+      - {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
       - {type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_DEV_SESSION}"}
       - {type: orca_cli, binary: "${ORCA_BIN}", session: "${FT_DEV_ORCA_SESSION}"}
       - {type: fs_queue}
@@ -25,7 +31,6 @@
       # PM-1463 方案A 灰度（qa 先行）：一次性非 resume 无常驻运行时，从根上消除
       #   resident_deactivated(-32004)/turn_killed；完成判据=DONE（343 契约不变）。
       #   zcode_app 保留为兜底（oneshot 二进制缺失 retryable=False → 链式降级）。
-      #   灰度验收（3–5 真实派单零异常）通过后再推 dev/de/pm。
       - {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
       - {type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_QA_SESSION}"}
       - {type: orca_cli, binary: "${ORCA_BIN}", session: "${FT_QA_ORCA_SESSION}"}
@@ -36,6 +41,7 @@
       - {type: fs_queue}
   de:
     adapters:
+      - {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
       - {type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_DE_SESSION}"}
       - {type: fs_queue}
   guardian:
```

**链终态（A4 期望，`test_a4_agents_yaml_chain_heads` 逐条断言）**：

| 角色 | 链 | 变化 |
|---|---|---|
| pm | oneshot → zcode_app → orca_cli → fs_queue | **+oneshot 首位** |
| dev | oneshot → zcode_app → orca_cli → fs_queue | **+oneshot 首位** |
| de | oneshot → zcode_app → fs_queue | **+oneshot 首位** |
| qa | oneshot → zcode_app → orca_cli → fs_queue | 不变（只删一行过期注释） |
| ar | zcode_app → fs_queue | **不动** |
| guardian | zcode_app → fs_queue | **不动** |
| supervisor | zcode_app → fs_queue | **不动** |

`fallback: fs_queue` 与 `wakeup:` 参数块未动；`DEFAULT_MODE=guarded`、`DEFAULT_MAX_RUNTIME_S=7200`、`DONE` 为唯一完成判据（DS-DEV-343 契约）全部保留。

### A5 沙箱 e2e（同单 dev → test → pm-review 三段独立 spawn）✅

`test_done_stage_352.py::TestA5SandboxE2E::test_a5_three_stages_independent` 实跑证据（同一单 `DS-DEV-352-A5`）：

```
delivered  #1  role=dev  stage=dev        channel=zcode_oneshot  turn_state=accepted
delivered  #2  role=qa   stage=test       channel=zcode_oneshot  turn_state=accepted
delivered  #3  role=pm   stage=pm-review  channel=zcode_oneshot  turn_state=accepted
skipped_duplicate: []          ← 三段无任何假跳过
state/oneshot/: DS-DEV-352-A5__dev.json, DS-DEV-352-A5__test.json, DS-DEV-352-A5__pm-review.json
```

- 三段 `delivered` 的 `stage` 序列 = `["dev", "test", "pm-review"]`（断言逐项）；
- 每段落盘一份**独立** `state/oneshot/<tid>__<stage>.json`（每 spawn 同步写出 = 确定性证据；假 CLI 的 argv 日志是异步子进程写，有窗口，不作判据）；
- 每段结束后落该阶段独立 DONE（`put_done(tid, stage)`），下一段仍必须 spawn（正是 D1 修复的核心行为）。

> 说明：测试内 `wakeup.jsonl` 在沙箱临时目录（`<tmp>/wakeup.jsonl`），每段用 `t0 + N 小时` 跨过 900s 退避窗；跑完即删，不落盘到真实 `state/`。

### A6 M6 观测交付（24h 方案 + A5 证据）✅

**判定对象**：「连续 24h 零人工介入、全链 ≥1 单」——**真实 24h 判定不在本单**（派单 §八：挂 PM 结案后观察期）。

**观测采集字段（`orchestrator/v1/state/wakeup.jsonl` 每行）**：

| 字段 | 含义 | 取值 |
|---|---|---|
| `event` | 事件类型 | `delivered` / `completed` / `skipped_duplicate` / `probe` / `escalate` |
| `task_id` / `stage` / `role` | 复合键三要素 | 例如 `DS-DEV-352` / `test` / `qa` |
| `channel` | 投递通道 | `zcode_oneshot` / `(stage-composite)`（投递前判定命中） |
| `turn_state` | 回合态 | `accepted` / `completed` |
| `done_file` | 是否命中本阶段回执 | `true` |
| `done_stage` | 命中的阶段 | e.g. `test` |
| `done_hits` | 命中的回执文件 | e.g. `["DONE_DS-DEV-352.md"]` |
| `warnings` | 可观测告警（含 `unattributed` 观测串） | 见 A3 |

**判据命令**（只读，**不改**任何文件）：

```bash
# ① 24h 窗口内交付/完成/假跳过三计数（按 stage 分组）
python - <<'PY'
import json, collections, pathlib, time
p = pathlib.Path("orchestrator/v1/state/wakeup.jsonl")
rows = [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if l.strip()]
cut = time.time() - 24*3600
win = [r for r in rows if float(r.get("ts") or 0) >= cut]  # 无 ts 字段则按 mtime 截取
c = collections.Counter((r.get("event"), r.get("stage"), r.get("channel")) for r in win)
for k, v in sorted(c.items(), key=lambda kv: -kv[1]):
    print(k, v)
bad = [r for r in win if r.get("event") == "skipped_duplicate"
       and not r.get("done_file") and r.get("channel") == "zcode_oneshot"]
print("可疑假跳过（非 DONE 命中的 skipped_duplicate）:", len(bad))
PY

# ② 阶段盲回归哨兵：同单 stage 维度 delivered 数
grep -o '"task_id": "[^"]*"\|"stage": "[^"]*"\|"event": "[^"]*"' orchestrator/v1/state/wakeup.jsonl | \
  paste - - - | sort | uniq -c | sort -rn | head -40

# ③ unattributed 观测是否出现（A3 告警存在性）
grep -c '遗留回执缺 stage 且不可归属' orchestrator/v1/state/wakeup.jsonl || true
```

**判读口径（PASS / 回滚触发）**：

| 观测 | PASS 判读 | 回滚触发（按 §五 回滚步骤） |
|---|---|---|
| 24h 内 ≥1 单走完 dev → test → pm-review | 三段各有 `delivered`，且**无** `skipped_duplicate`（或仅有 `done_file=true` 的合法跳过） | 任一阶段**零 spawn 却出现 completed**（假成功回归） |
| `channel=zcode_oneshot` 的 `delivered` | 每阶段首个投递均 `zcode_oneshot`（或 has no binary 时降级 `zcode_app`） | 出现 `channel=zcode_app`/`fs_queue` 且非二进制缺失导致 |
| `done_stage` | 与 `stage` 逐条相等 | 出现 `done_stage != stage` 的 completed（阶段盲复活） |
| `warnings` 中 `unattributed` | 可出现（旧回执），不惊动 | 与「本阶段 completed」同现（旧回执被误当命中） |
| 其余事件 | 无异常 | 连续 3 tick `skipped_duplicate` 且无 `done_file`（进程挂死未被墙钟回收） |

**A5 证据**：见上 A5（三段独立 spawn + 独立 DONE + 零 `skipped_duplicate`，沙箱实跑）；24h 真判留待 PM 观察期。

---

## §三 §三-B 反例门槛 R1–R5 实测

| # | 反例输入 | 期望 | 实测（用例名） | 结果 |
|---|---|---|---|---|
| R1 | 旧 dev 阶段 `DONE_<tid>.md`（`stage: dev`）在案 + 同单 test 首次投递 | 必须 spawn；`wakeup.jsonl` 无 `skipped_duplicate=True` | `TestA2DSDEV351Scenario::test_r1_no_skipped_duplicate_in_log` + `test_a2_*` | ✅ spawn（`*__test.json` 新状态文件），`skipped_duplicate` 空，`delivered.stage=test` |
| R2 | legacy 回执（无 `stage`）+ 当前阶段未完成 | 不得判 completed；重投由既有守卫兜住 | `TestA3LegacyCompat::test_r2_legacy_receipt_redelivers_with_observation` | ✅ 判未完成 → spawn；detail/warnings 带 `遗留回执缺 stage 且不可归属` |
| R3 | 同 `(task_id, stage)` 已有存活进程 | 仍不重复 spawn | `TestR3LivePidGuard::test_r3_live_pid_skips` | ✅ `state/oneshot/*.json` 快照 before==after（pid 未被替换），`skipped_duplicate` 有、`delivered` 无 |
| R4 | 墙钟超时（`max_runtime_s` 调小）且无本阶段 DONE | killpg + 重 spawn（计 n） | `TestR4WallClock::test_r4_wallclock_kill_respawn` | ✅ 旧 pid 被杀、新状态文件刷新、`delivered` 计一次（护栏未被新判据绕过） |
| R5 | 本阶段回执确在案 | 必须判 completed，不得无限重投 | `TestR5RealDoneCompleted::test_r5_stage_receipt_completed_no_redeliver` + `test_r5b_done_in_sessions_dir_counts` | ✅ 投递前 composite 判定命中 → `completed` 且不 spawn；`sessions/<role>/` 同判 |

**反例补充（不占 R 编号，属 A3 边界）**：`test_a3_stage_declared_wins_over_stamp`（stage 优先于时戳推断）、`test_a3_stamped_legacy_archive_is_test_stage`（时戳件仅 test 阶段命中）。

---

## §四 §三-C 回归（全量 pytest 亲跑 + 基线对照）

**跑法**（隔离环境；`env -i` 避免宿主 env 干扰）：

```bash
env -i PATH=/usr/bin:/bin HOME=/home/super PYTHONPATH=orchestrator/v1 \
  /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests -q
```

| 口径 | 结果 | 失败明细 |
|---|---|---|
| **本单改动后**（`/tmp/dsdev352_wt`） | **409 passed, 6 failed, 84 subtests**（64.21s） | `test_m6_346.py::LiveWriteExclusion` 6 项 |
| **基线**（`a4bb169` 独立 worktree `/tmp/dsdev352_base`） | **395 passed, 6 failed, 84 subtests**（64.15s） | **同 6 项** |

- **新增 14 例**（`test_done_stage_352.py`）全绿；395 + 14 = 409 ✅；
- 6 项失败 = `LiveWriteExclusion`（`test_t1_live_write_surfaces_excluded` 5 subtests + `test_t3_e4_live_write_ignored_but_leak_caught`）——**基线同样 6 项失败**，原因是 `orchestrator/v1/state/zcode_app/{dev/resp.jsonl,dev/events.jsonl,deliver.jsonl,dedup.json,qa/req.jsonl}` 被活的 cron 实时写入（`实盘文件内容变化：… resp.jsonl`），属环境固有、**非本单回归**；
- 派单点名四文件全绿（`test_zcode_oneshot.py` / `test_wakeup.py` / `test_wakeup_completion_contract.py` / `test_wakeup_pointer_stage.py` = 54 passed）；
- `python scripts/doc_maintenance_check.py` **rc=0**（2 WARN：① 流转索引 登记 2483 / 实际 2487 差 +4——本单新落盘 3 件 + 未登记流转件，按机制由 PM 重跑索引；② A 类审计游离 3 = 本单交付件/patch/回执待 PM 结案点名 add，**预期**——dev 不执行 commit；C 类 churn 111 为 cron 活写）。

---

## §五 回滚步骤（PM 结案后 24h 观察期内可用）

**回滚 = 三角色各删一行**（`agents.yaml` 中 `zcode_oneshot` 行删去即回落 `zcode_app`）：

```yaml
# orchestrator/v1/config/agents.yaml —— 删掉这 3 行（pm/dev/de 链首各一行）：
- {type: zcode_oneshot, binary: "${ZCODE_BIN}"}
```

- 删后：pm/dev/de 立马走 `zcode_app`（原链首），`qa` 仍 `zcode_oneshot`（不变），`ar/guardian/supervisor` 本就没动；
- 代码侧判据（`done_receipt` 复合键）**不回滚**——它修的是「阶段盲」缺陷，不依赖是否启用 oneshot；即使全链退回 `zcode_app`，复合键判据仍正确；
- 如要连同代码回滚：`git apply -R 虚拟团队/流转/patch-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.patch`（反向 apply 已 `--check` 通过，rc=0）；
- 回滚后必须重启 wakeup 定时任务（`wakeup` 每 tick 重新加载 `agents.yaml`）。

---

## §六 如实登记（须 PM 知悉）

1. **既有测试夹具的 `stage:` 补写（5 个文件）**：判据改为复合键后，旧夹具里裸写 `DONE_<tid>.md`（无 `stage:`）按新契约属「无阶段证据」→ fail-safe 判**未完成**，考试点（旧测试本意「回执落盘即 completed」）会失败。这是**预期行为变化**，不是回归：给这些夹具补上其卡片阶段对应的 `stage:`（`test_zcode_oneshot.py` t3/t3b/w3 → `check`；`test_wakeup_completion_contract.py` b01/d02、`test_dev337.py` → `dev`），并同步两处链首期望表（`test_zcode_adapters.py::test_e7_real_config_file`、`test_adapters.py::test_real_config_file_loads`）。
   - **这也意味着**：任何外部脚本/文档若仍按「`DONE_<tid>.md` 落盘即完成」行事，需要知道现在**必须带 `stage:`**（或走时戳归档件）。这是 DS-DEV-343 契约在「复合键」下的必要收紧，已在 `done_receipt.py` docstring 写明。
2. **`_done_landed` 第 3 参缺省（`clear_on_progress` 调用点）**：`wakeup.py:447` 传入 `stg = r.get("stage")`；若某 episode 记录缺 `stage`，`done_landed(stage=None)` → 判**未完成**（fail-safe，episode 不解除）。这与旧行为（单号命中即解除）不同，但符合派单 §一 甲.3「证据不足 → 判未完成」。
3. **`unattributed` 观测串**：格式为 `"<tid>: 阶段 <stage> 未完成；遗留回执缺 stage 且不可归属 → <文件列表>（按未完成处理，不静默跳过）"`，出现在 `wakeup.jsonl` 的 `warnings` 字段与适配器 `DeliveryResult.detail`（`｜观测：…` 后缀）。真实语料 149 文件中 37 份属此类。
4. **未合并到 `state/receipts/` 的回执（`sessions/<role>/` 下提前落盘的）同样纳入复合键判定**（`candidate_dirs` 双目录），不按目录名猜阶段。
5. **patch 含 2 个新文件**：`git diff` 不会自动包含未跟踪文件，patch 由 `git diff`（8 个已跟踪文件）+ 两条 `git diff --no-index /dev/null <new file>` 拼接；`git apply --check --cached`（基线干净树）rc=0、`-R --check`（改动后树）rc=0，双向均通过。
6. **全量 pytest 的 6 项失败**：基线同样 6 项（m6_346 活写干扰），已在 §四 对照；建议 PM 粗评时以「同环境同时点」复核（cron 活跃窗口会随机化）。
7. **`test_wakeup.py::TestE7RegressionSource::test_no_platform_names_or_absolute_paths`**：禁止 `wakeup.py` 出现平台专名（`zcode/orca/trae/...`，大小写不敏感）——本单在 wakeup.py 的注释/docstring 中改用「一次性通道适配器」表述，未写 `zcode_oneshot` 字样；该守卫**通过**。

---

## §七 交付物与 MD5

| 文件 | 路径 | 大小/行 | MD5 |
|---|---|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.md` | 328 行（本文件；MD5 见台账 DEV-101 / 回执） | — |
| patch | `虚拟团队/流转/patch-DS-DEV-352-DONE阶段盲根治与oneshot推广-开发.patch` | 1022 行 | **`bfaed4f26e6d1605197082fd654be590`** |
| 回执 | `orchestrator/v1/state/receipts/DONE_DS-DEV-352.md`（带 `stage: dev`） | — | （见回执） |
| 测试文件 | `orchestrator/v1/tests/test_done_stage_352.py`（14 例） | — | 见 patch 内 |
| 唯一实现 | `orchestrator/v1/done_receipt.py` | 201 行 | 见 patch 内 |

**patch 双向校验**：
- 基线干净树：`git apply --check --cached <patch>` → **rc=0**；
- 改动后树：`git apply --check -R <patch>` → **rc=0**。

**证据文件（/tmp，结案同批删除）**：
- `/tmp/dsdev352_full_pytest.txt`（409 passed / 6 failed / 84 subtests）
- `/tmp/dsdev352_base_pytest.txt`（395 passed / 6 failed / 84 subtests）
- `/tmp/dsdev352_receipt_corpus.json`（149 文件 stage 语料清单）
- `/tmp/dsdev352_wt`（改动 worktree）、`/tmp/dsdev352_base`（基线 worktree）

---

## §八 三必答（数据口径 / 指标来源 / 未成交）

- **数据口径**：不涉及行情/复权/数据层，未触碰 `data/` 与分钟线库（`adj_factor`/`level_tag` 完全未涉及）。
- **指标来源**：无收益类指标；本单交付的是判定逻辑（`done_receipt`）与链路配置（`agents.yaml`）。
- **未成交不涉及**：纯 orchestrator 控制面，无交易语义。

---

## §九 承诺与边界

- 未 `git add` / `git commit`（工作区改动全部留在 `/tmp/dsdev352_wt`，由 PM 结案提交按 §十-④ 点名 add）；
- 未改索引状态/行号、未判 gate、未写 `复核报告-*.md`（R11 由 **DS-QA-333** 独立承担）；
- 未修 D2/D3/D4、未推 `ar/guardian/supervisor`、未改 `DONE` 命名契约主体、未并入 DS-DEV-345 阶段 2；
- 未在真实 `orchestrator/v1/state/` 与 `sessions/` 下写任何伪造 DONE（沙箱全部 `safeio.V1_ROOT` monkeypatch 或 `/tmp`）；
- 已把交付件 + patch 同批导出到 PM 主仓 `虚拟团队/流转/`（⑤-4「未导出到 PM 可读落点 = 未交付给 PM」已满足）。

*开发（本会话） · 2026-12-22 · DEV-101 · DS-DEV-352 交付 · 转 PM 受理 + DS-QA-333 独立复核（R11）*
