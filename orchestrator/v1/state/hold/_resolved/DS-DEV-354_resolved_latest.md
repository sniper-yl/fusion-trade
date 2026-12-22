# HOLD：DS-DEV-354（索引 #684）

- 时间：2026-12-22T13:00:09Z｜类型：drift
- 处置：停在该态，禁自动推进/禁伪造（立项单 §一.3 + DS-DEV-052 §一.4）

## 原因
- 索引态倒退：当前 test-review（复核通过）vs 索引「待复核」——视为漂移，停单

## 三源快照
```json
{
  "index": {
    "found": true,
    "row": 684,
    "section": "DS",
    "status_raw": "**待复核**",
    "status_word": "待复核",
    "invalid_word": false,
    "tid_in_row": true,
    "row_head": "**DS-DEV-354**（测试基础设施加固 D-3 + 收取侧加固 D-4：① `test_m6_346::Live",
    "remark": "【PM-1515 派单】来源 = `复核报告-DS-QA-333` §五 D-3/D-4（R11 独立复核登记的非阻断观察项）+ 用户 2026-12-22 点名「合并成一个 P3 单」；**取号说明**：#683 已被 `派单-DS-DEV-353` §十② 预取给 DS-QA-334（尚未物化），按「编号只增不复用」本单取 #684，R11 预取 DS-QA-335（#685）；**PM 只读复核的代码事实**：`drill/m6_e2e_drill.py:340-347` 类 B 读 `V1_ROOT/state/<host>` 磁盘；类 D `endswith(\"/status.json\")` 兜底故失败集中在同树 `events.jsonl`/`deliver.jsonl`/`dedup.json`/`qa/req.jsonl`；测试自设 `self.d.root` 无法隔离该判据（F3）；`v1bridge.py:125-138` 现有四条拒收无 stage 比较；**硬约束**：不得削弱 `_external_hb` 三条「绝不放宽」清单、不得删改既有断言、`done_receipt.py`/`wakeup.py`/`zcode_oneshot.py`/`agents.yaml` 零改动（352 边界）、两轮全量（主仓 + 干净 worktree）失败集须逐一致；结案预取 PM-1516；派单文件 `流转/派单-DS-DEV-354-测试基础设施与收取侧加固-开发.md` **【PM-1517 建卡入管道】** 同 #682：`create --index-row 684 --task-id DS-DEV-354 --role DEV` → advance inbox→check、PENDING 投 `sessions/dev/`、hold=await_done；wakeup 2026-12-22T06:53:13Z `delivered`（stage=check/role=dev）；结案预取回合由 ~~≥PM-1517~~ 顺延为 **≥PM-1518**（PM-1517 已被建卡回合占用，R7 注记落派单件 §十②） **【PM-1517 索引词 已派发→执行中】** 卡片已投递且 dev 侧已开工/已投指针 → 按「执行中」登记，使 `DONE_<单号>.md` 的 `stage: dev` 与卡片阶段一致（352 复合键 `(task_id, stage)` 下，卡片停在 `check` 而回执写 `stage: dev` 会被 fail-safe 判未完成而反复重投；DS-DEV-346 先例：`sync_from_index[执行中]` → `dev` → `stage_done[dev]`）。**【PM-1518 索引词 执行中→已派发 更正】** 回退 PM-1517 的超额声明：三读口径要求索引词级别**严格等于**台账证据级，而台账对 DS-DEV-353/354/355 的可判级回合仅 PM-1512/PM-1517（level 1=派单）——三源不一致（索引 2 ≠ 台账 1）导致 `advance` 三单全部 `write_hold(drift)` 停单。实测依据：DS-DEV-355 有 oneshot 实投（pid 3163430 在跑）属真开工，DS-DEV-353/354 仅有 `state/dispatch/dev/` 指针文件、dev 角色无常驻会话（`ps` 无 dev zcode_app）→ 尚未开工。处置：三行状态词先回退「已派发」解 drift、让 wakeup 恢复重投把 353/354 也拉起；待实测到 dev 侧开工后再由 PM 台账登记「执行中」（level 2）并同步索引与卡片，不提前声明。**【PM-1518 索引词 已派发→执行中 再登记（有据）】** drift 解除后 wakeup 于 2026-12-22T07:25:37Z 把 DS-DEV-353/354 也走 oneshot 实投（pid 3187198 / 3187212，`turn_state=accepted`），DS-DEV-355 已于 07:00:25Z oneshot 实投（pid 3163430）并已 07:15Z 交付（交付件 + `DONE_DS-DEV-355.md` 落盘）→ 三单均有 dev 侧开工实据，按「执行中」登记；台账 PM-1518 以 level 2 落据（三读等值口径下索引词与证据级一致），`advance` 对齐后三张卡 `check`→`dev`，回执 `stage: dev` 与卡片阶段一致。 **【PM-1519 R7 更正「真开工」+ dev 通道切换】** PM-1518 的「三单 oneshot 实投＝真开工」判据不足，已更正：三个 oneshot 进程墙钟 22/22/12min 而 CPU 仅 **2/2/3s**、`~/.zcode/cli/rollout/` 内**无任何骨架投递的模型请求**、日志仅内置任务噪声 → **从未发出过一次模型请求**；`state/dispatch/dev/` 只是 `fs_queue` **降级通道**留痕（353/354 指针 `created_at 06:53:13Z`），dev 无消费者读它 → **不是活队列**。用户 2026-12-22 裁定 dev 改走 **GUI 常驻会话单通道**（`state/agents_runtime.json` 的 `dev.zcode_app = sess_23a54d25-a62b-4779-a248-8b5d43e815c3`，该会话 rollout 含本单且仍在写）→ PM 已停 `3187198`/`3187212`/`3197534` 三个挂起进程（零产出、零写入），`config/agents.yaml` 的 `roles.dev.adapters` **临时只留 `fs_queue`**（恢复口径写在该块注释：三单结案后原样加回 `zcode_oneshot` + `zcode_app`，不改代码）。索引词维持「执行中」：353 的 patch 已由 GUI 会话产出（10 files changed, 567 insertions(+), 20 deletions(-)，`git apply --check` rc=0）。台账 PM-1519。 **【PM-1526 粗评 PASS + PM-1527 升待复核】** 粗评件 `流转/粗评-DS-DEV-354-测试基础设施与收取侧加固-PM.md`：受理检查 8 项全过（三必答 `sign_gate` **(True,[])** / patch MD5 `fd87dd1b…` / 文件域 3 件 2改+1新 / 零写库）；**A1–A6、R1–R6 PM 亲核全过**（A1 自建 worktree `/tmp/pm354_a1` 复现 **6 failed/13 passed/70 subtests**；A2 同树 patch 后 **18 passed/75 subtests** 且哨兵残留 **0**、主仓真实 `status.json` 未新建未覆盖；A3 PM 自写探针 12 路径 **ALL_FALSE_OK**；A6 删除行 **0** / `assert` **21→21** / `TRUE_POLLUTION` **7** / 新增 `skip` **0**）；回归 **3 failed / 412 passed / 89 subtests**，3 红（`test_adapters::test_real_config_file_loads`、`test_done_stage_352::test_a4_agents_yaml_chain_heads`、`test_zcode_adapters::test_e7_real_config_file`）为 **PM-1519 把 `roles.dev.adapters` 临时只留 `fs_queue`** 引起的既有漂移，非本单新增；**口径更正（R7）**：dev 直接改主仓工作区（未提交），交付件「未 apply patch 入主仓」实为「未入库/未提交」，故主仓 `git apply --check` 报「已存在/上下文不符」＝已应用而非补丁损坏；**第三方在途**：`adapters/zcode_oneshot.py`（17:10→17:16）与 `tests/test_zcode_oneshot.py`（17:16）被另一会话编辑、自述事由「DS-TEST-5」而索引与 `虚拟团队/` 全目录零命中（未立项）→ 非本单、使 passed 比交付件多 1，登记为 QA 观察项 O-2。R11 → **DS-QA-335**（#685）。",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/流转/00-任务闭环索引.md"
  },
  "ledger": {
    "tid": "DS-DEV-354",
    "rounds_mentioning": 9,
    "evidence_level": 3,
    "judged_rounds": [
      {
        "round": "回合 · PM-1515 · 2026-12-22 · DS-DEV-354 立项派发（D-3 测试基础设施 + D-4 收取侧加固，合并 ",
        "level": 1
      },
      {
        "round": "回合 · PM-1517 · 2026-12-22 · DS-DEV-353/354 补建卡入管道（自流转点着）+ DS-DEV-355 派",
        "level": 1
      },
      {
        "round": "回合 · PM-1518 · 2026-12-22 · 管道复位与开工登记：DS-DEV-353/354/355 执行中（三单 onesho",
        "level": 2
      },
      {
        "round": "回合 · PM-1526 · 2026-12-22 · DS-DEV-354 粗评 PASS（受理检查 + D-3 隔离 worktree ",
        "level": 3
      },
      {
        "round": "回合 · PM-1527 · 2026-12-22 · DS-QA-335 立项派发（对 DS-DEV-354 的 R11 单 · 测试基础",
        "level": 1
      },
      {
        "round": "回合 · PM-1531 · 2026-12-22 · DS-QA-335 R11 回执到账 + 台账被整文件覆盖事故处置（恢复自 5bd7",
        "level": 3
      }
    ],
    "subject_rounds": [
      {
        "round": "回合 · PM-1515 · 2026-12-22 · DS-DEV-354 立项派发（D-3 测试基础设施 + D-4 收取侧加固，合并 ",
        "level": 1,
        "rollback": false
      },
      {
        "round": "回合 · PM-1518 · 2026-12-22 · 管道复位与开工登记：DS-DEV-353/354/355 执行中（三单 onesho",
        "level": 2,
        "rollback": false
      },
      {
        "round": "回合 · PM-1526 · 2026-12-22 · DS-DEV-354 粗评 PASS（受理检查 + D-3 隔离 worktree ",
        "level": 3,
        "rollback": false
      },
      {
        "round": "回合 · PM-1531 · 2026-12-22 · DS-QA-335 R11 回执到账 + 台账被整文件覆盖事故处置（恢复自 5bd7",
        "level": 3,
        "rollback": false
      }
    ],
    "peak_level": 3,
    "last_judged_round": "回合 · PM-1531 · 2026-12-22 · DS-QA-335 R11 回执到账 + 台账被整文件覆盖事故处置（恢复自 5bd7",
    "source": "/home/super/workbuddy/fusion-trade/虚拟团队/05-台账.md"
  },
  "artifacts": {
    "tid": "DS-DEV-354",
    "deliverables": [
      {
        "name": "交付-DS-DEV-354-测试基础设施与收取侧加固-开发.md",
        "mtime": "2026-12-22T09:29:15Z",
        "epoch": 1797931755.9286609,
        "prefix": "交付-"
      }
    ],
    "reports": [
      {
        "name": "复核报告-DS-QA-335-DS-DEV-354-测试质量.md",
        "mtime": "2026-12-22T09:54:23Z",
        "epoch": 1797933263.7652218,
        "qa_order": "DS-QA-335",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-335-独立复评-DS-DEV-354测试基础设施与stage比对-测试质量.md"
      },
      {
        "name": "复核报告-DS-QA-335-独立复评-DS-DEV-354测试质量.md",
        "mtime": "2026-12-22T09:39:39Z",
        "epoch": 1797932379.7246897,
        "qa_order": "DS-QA-335",
        "order_timing": "ok",
        "order_file": "派单-DS-QA-335-独立复评-DS-DEV-354测试基础设施与stage比对-测试质量.md"
      }
    ],
    "flow_dir": "/home/super/workbuddy/fusion-trade/虚拟团队/流转"
  }
}
```
