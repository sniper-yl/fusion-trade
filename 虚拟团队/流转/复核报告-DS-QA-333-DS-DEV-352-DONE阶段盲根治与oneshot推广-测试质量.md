# 复核报告 · DS-QA-333 · DS-DEV-352 DONE 阶段盲根治与 oneshot 推广 · 测试/质量

> **单号**：DS-QA-333（R11）　**被复核单**：DS-DEV-352（#680，待复核）　**复核人**：测试/质量（独立会话，非子代理）
> **复核单**：`虚拟团队/流转/复核单-DS-QA-333-DS-DEV-352-DONE阶段盲根治与oneshot推广-测试质量.md`（mtime 12:11:48）
> **派单**：`虚拟团队/流转/派单-DS-DEV-352-…-开发.md`（mtime 10:22:55）　**交付**：`交付-DS-DEV-352-…-开发.md`（mtime 11:50:00）
> **本报告 mtime**：2026-12-22 13:1x（晚于复核单/派单/交付，满足 R11.1）
> **基线**：`0382a74`（被复核基线）· patch MD5 `bfaed4f26e6d1605197082fd654be590`（实核一致）
> **取证**：独立 worktree `/tmp/qa333_wt`（0382a74+patch）、基线 `/tmp/qa333_base`、探针 `/tmp/qa333_probe.py`、输出 `/tmp/qa333_*.txt`（结案同批删）

## 独立性声明（R11 必填）

本报告全部数字与结论由复核方独立产出，**不采信 PM 粗评与开发自述**：自建 worktree（基线 `0382a74`）+ 自 apply patch（正向/反向 `--check` 均 rc=0）→ 独立跑全量 pytest（patched 与 baseline 各一轮，逐文件 stdout 落盘）；自造独立探针 `/tmp/qa333_probe.py`（复用 WakeupSandbox 基础设施，场景/断言自造，**不调用 dev 的 `test_done_stage_352.py` 断言**）覆盖 A2/R1、A3 四态、R2/R3/R4/R5、A5；逐 hunk 直读 `done_receipt.py`/`wakeup.py`/`zcode_oneshot.py` diff；对 5 个存量测试逐文件 diff 判「夹具 vs 断言放宽」；逐消费方读 v1bridge/orchestrator/writeback/safeio。全程未在 PM 主仓 apply、未改主仓代码（`orchestrator/v1/done_receipt.py` 主仓不存在=代码仅在 patch）、未写 `data/`、未写 `交付-*.md`、未改索引状态列、未判 gate、未消耗 R3（未跑 `--official`）。

## 一、复跑环境与命令

```bash
# 独立 worktree（基线 0382a74）→ apply patch（不碰 PM 主仓）
git worktree add --detach /tmp/qa333_wt 0382a74
git -C /tmp/qa333_wt apply --check <patch>   # rc=0（正向）
git -C /tmp/qa333_wt apply <patch>
git -C /tmp/qa333_wt apply -R --check <patch> # rc=0（反向）
git -C /tmp/qa333_wt status --porcelain      # 8 M + 2 ??（文件域 10，与 §十-④ 一致）

# 全量（patched）
env -i PATH=/usr/bin:/bin HOME=/home/super PYTHONPATH=orchestrator/v1 \
  /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests -q     # → 409 passed, 6 failed, 84 subtests
# 全量（baseline 0382a74，无 patch，另一 worktree /tmp/qa333_base）
… -m pytest orchestrator/v1/tests -q                                                          # → 395 passed, 6 failed, 84 subtests
# 派单点名 4 文件 + 新增
… -m pytest test_zcode_oneshot.py test_wakeup.py test_wakeup_completion_contract.py test_wakeup_pointer_stage.py test_done_stage_352.py -q  # → 68 passed
# 自造独立探针
env -i … PYTHONPATH=/tmp/qa333_wt/orchestrator/v1 .venv/bin/python /tmp/qa333_probe.py         # → ALL_PROBES_PASS=True
```

**全量计数结论**：patched **409 passed / 6 failed / 84 subtests**；baseline **395 passed / 6 failed / 84 subtests**；409=395+14（新增）。**6 项失败 patched 与 baseline 逐项 ID 完全一致**（`diff` 两文件失败集=IDENTICAL），故**零新增失败**。

**6 项失败的根因（复核方独立核实，修正开发「live cron」表述）**：失败集= `test_m6_346.py::LiveWriteExclusion`（`test_t1_live_write_surfaces_excluded` 5 subtest + `test_t3_e4_live_write_ignored_but_leak_caught`）。该测试属 **DS-DEV-346 既有**（commit 78b79d1，352 未触碰该文件/`drill/m6_e2e_drill.py`）。其判据依赖 `_external_hb` 类 B 分支：`V1_ROOT/state/<host>/status.json` **磁盘存在**才把 `state/zcode_app/*` 归为外部活写入；隔离 worktree 不含 gitignore 的运行时 `state/zcode_app/*/status.json` → 分类退化为 False → 测试失败。**在 PM 主仓（含 live `state/zcode_app/{ar,de,dev}/status.json`）同一文件 `test_m6_346.py` 实跑 14 passed / 75 subtests 通过**。故 6 项为 **worktree 隔离 artifact + DS-DEV-346 已知 flaky 限制**，非 352 回归、非 live cron 随机。

## 二、A1–A6 逐项独立取证

| # | 判据 | 证据 | 判定 |
|---|---|---|---|
| **A1** | 两处共用同一实现、无各自实现残留 | `wakeup.py:405` `return done_receipt.done_landed(task_id, stage, role, root=_v1_root())`；`adapters/zcode_oneshot.py:96` 同款转发；两文件 grep `startswith("DONE_")`/`p.name in exact` **零命中**（旧「含单号即命中」已删）；唯一实现 `done_receipt.py` | **PASS** |
| **A2** | DS-DEV-351 场景：dev 回执在案 → test 首次必 spawn | **自造探针 A2/R1**：沙箱落 `DONE_…-A2.md(stage:dev)`；`done_landed(tid,'test')=False`（直判）；`run_wakeup` 后 `state/oneshot/…__test.json` 出现（spawn 确定性证据）、`delivered.stage=test`、`skipped_duplicate=0` | **PASS** |
| **A3** | 存量回执向后兼容 + 无法归属留观测 | **自造探针 A3 三态**：(1) 无 stage 无时戳→dev/test 全 False + `遗留回执缺 stage 且不可归属` 观测；(2) 时戳件 `DONE_X_<14位>.md`→仅 test 命中、dev 不命中；(3) `stage:dev`+时戳→声明优先（dev True / test False）。`done_receipt.infer_stage` 仅时戳件→test，其余→unattributed | **PASS** |
| **A4** | pm/dev/de 链首=oneshot；qa 不变；ar/guardian/supervisor 不动；兜底不变 | patched `agents.yaml` 解析：pm/dev/de/qa=`[oneshot,zcode_app,orca_cli,fs_queue]`，de=`[oneshot,zcode_app,fs_queue]`，ar/guardian/supervisor=`[zcode_app,fs_queue]`；diff `7+/1−`（3 条 oneshot + 4 行说明 + 删 1 行过期注释）；每链尾 fs_queue 不变 | **PASS** |
| **A5** | 三段 e2e 各独立 spawn + 独立 DONE | **自造探针 A5**：同一单 dev→test→pm-review，`delivered` stage 序列=`['dev','test','pm-review']`、`skipped_duplicate=0`；每段 `state/oneshot/<tid>__<stage>.json` 独立落盘 | **PASS** |
| **A6** | M6 24h 观测方案（判据命令+字段+判读）；真实 24h 不在本单 | 交付 §二 A6 给出采集字段（event/task_id/stage/role/channel/turn_state/done_file/done_stage/done_hits/warnings）、只读判据命令、PASS/回滚判读表；明确「真实 24h 判定不在本单，挂结案后观察期」 | **PASS** |

## 三、C-1 / C-2 / C-3

**C-1 行数**：`done_receipt.py` 实测 **200 行**（交付件记 201，差 1）——非功能偏差，以 patch 实况 200 为准（登记 D-1）。

**C-2 五个存量测试逐文件 diff（核「夹具非断言放宽」）**：

| 文件 | 改动 | 断言是否放宽 |
|---|---|---|
| test_zcode_oneshot.py | 3 处夹具 DONE 由裸 `"x"` → frontmatter `task_id+stage: check` | **否**：`turn_state=="completed"`/`skipped_duplicate` 断言原样保留 |
| test_wakeup_completion_contract.py | `_write_done` 助手补 `stage: dev` frontmatter | **否**：断言未动 |
| test_dev337.py | 夹具 DONE `"#\n"` → frontmatter `stage: dev` | **否**：断言未动 |
| test_zcode_adapters.py | 期望链首表 qa→(qa/dev/pm)、de→oneshot | **否**：`assertIsInstance`/`assertEqual` 原样，仍严格校验链结构 |
| test_adapters.py | 期望链表 pm/dev/de 增 oneshot | **否**：断言循环不变 |

结论：5 文件改动均为**夹具补 `stage:` / 期望链同步**，**无 `assert` 删除、无恒真化、无跳过**——非断言放宽。**PASS**。

**C-3 逐个消费方（核无第二跨阶段完成判定）**：
- `wakeup._done_landed` / `zcode_oneshot._done_exists`：均转发 `done_receipt.done_landed` 复合键（已改）。**PASS**。
- `v1bridge.locate/collect/validate`：`stage=task["state"]`（当前卡阶段），`expected_role(test→qa，其余→task role)`；`validate` 拒收条件含 `done.parent.name != exp`（角色目录不符）与 `fm.role != exp` 与 `mtime < pending_epoch`（时序倒挂）。同角色各阶段用**同名** `DONE_<tid>.md`（check/dev 同一文件、收取即归档），故以「当前卡阶段 + 期望角色目录 + 时序」实质阶段内。**未新增跨阶段判定**（且 patch 未触碰 v1bridge）。**PASS（附观察 D-4：validate 未比较 frontmatter `stage`，属既有属性）**。
- `orchestrator.py:918`：仅构造 PENDING 提示串引用 `done.name`，**不扫描既有 DONE、不写 DONE**，非完成判定。**PASS**。
- `writeback.py:71` / `safeio.py:137`：**路径守卫**（拒写 `DONE_*`），非完成判定。**PASS**。
- `drill/m6_e2e_drill.py:541`：演练沙箱自写 DONE（模拟执行方），非真实回执消费；`:749` 为 DONE-guard（真实 sessions 零新增）。**PASS**。

**C-3 总判**：无第二个**跨阶段**完成判定。**PASS**。

## 四、R1–R5 自造探针 + 契约/未扩面

自造探针 `/tmp/qa333_probe.py`（输出 `/tmp/qa333_probe_out.txt`）实测：

| # | 场景 | 实测 | 判定 |
|---|---|---|---|
| **R1** | 旧 dev 回执在案 + test 首次投递 | 必 spawn（`__test.json`）、`skipped_duplicate=0`、`delivered.stage=test` | **PASS** |
| **R2** | legacy 无 stage + 当前阶段未完成 | `done_landed=False`、`completed=0`、`delivered=1`、unattributed 观测在 warnings | **PASS** |
| **R3（双向）** | 同(task,stage) 存活进程 | `state/oneshot/*.json` before==after（pid 未替换）、`skipped_duplicate=1`、`delivered=0`（**存活守卫未被复合键绕过**） | **PASS** |
| **R4** | 墙钟超时 + 无本阶段 DONE | 重 spawn、`delivered` detail 含「超墙钟」、旧 pid 被替换（**护栏未漏触发**） | **PASS** |
| **R5（双向）** | 本阶段回执确在案 | `completed=1`、`done_stage=dev`、`done_hits=['DONE_…R5.md']`、`delivered=0`（**防过度 fail-safe，不无限重投**） | **PASS** |

> R3 与 R5 双向均验：R3 防「放宽过头」（存活进程仍拦），R5 防「fail-safe 过头」（本阶段回执→completed 不重投）。

**契约常量**：`DEFAULT_MODE="guarded"`、`DEFAULT_MAX_RUNTIME_S=7200.0` 未改（zcode_oneshot.py:52-53 原样）。**PASS**。
**未扩面**：`git diff --name-only` 零触及 `three_read`/`dispatch*`（D2/D3/D4 未夹带）；文件域严格 10 个（§十-④）。**PASS**。

## 五、D 项登记

- **D-1（C-1 行数笔误）**：`done_receipt.py` 实测 200 行，交付记 201（差 1，非功能）。
- **D-2（基线登记口径）**：交付 §一记「基线 HEAD `b929502`」，复核单/派单记 `0382a74`/`a4bb169`；复核以 `0382a74` 为基线实测 patch 正向/反向 check 均 rc=0、apply 干净——以 patch 实物为准，正文基线表述差异不影响交付有效性。
- **D-3（6 项失败根因修正）**：全量 6 失败=`test_m6_346::LiveWriteExclusion`（DS-DEV-346 既有），**隔离 worktree 下 `_external_hb` 类 B 因缺 `state/zcode_app/*/status.json` 退化为非外部→失败；主仓 live 状态实跑该文件 14 passed/75 subtests 通过**。patched 与 baseline 失败集逐一致 → **零新增失败**。开发「live cron」归因不精确，实为 worktree 隔离 + 346 已知 flaky；建议后续将 346 该测试改为在测试内落 `status.json` 或不依赖磁盘（观察项交 PM）。
- **D-4（v1bridge 观察项，既有、非本单引入）**：`v1bridge.validate` 未比较回执 frontmatter `stage`（仅角色目录+role 字段+mtime）；同角色各阶段用同名 `DONE_<tid>.md` 且收取即归档，实质阶段内。patch 未触碰 v1bridge，不构成本单 FAIL；建议后续加固（观察项）。
- **D-5（复核方自查）**：全程只读；未在 PM 主仓 apply（worktree 在 `/tmp`）；未改主仓代码（`done_receipt.py` 仅存于 patch）；未写 `data/`、未写交付件/索引；主仓 staged=0；未判 gate、未消耗 R3、未写复核报告以外的流转件；临时件 `/tmp/qa333_*` 结案同批删。

## 六、结论：**PASS**

A1–A6 全 PASS；R1–R5 全过（R3/R5 双向均验）；C-2 五文件夹具改动非断言放宽；C-3 无第二个跨阶段完成判定；全量 patched 409 vs baseline 395 逐一致 6 失败（**零新增失败**，根因 worktree 隔离 artifact 已在主仓证通过）。契约 `DEFAULT_MODE/DEFAULT_MAX_RUNTIME_S` 未改；未扩面（three_read/dispatch 零触碰）；文件域 10 精确。

**可进入结案链条件**：无阻断项。D-1（行数笔误）、D-2（基线口径）、D-3（346 隔离 flaky 归因）、D-4（v1bridge 观察项）均为非阻断登记，建议随结案留痕或另立观察项；不影响本单目标（D1 复合键根治 + 三角色推广）。

*测试/质量（独立会话） · 2026-12-22 · DS-QA-333 · DS-DEV-352 R11 独立复核*