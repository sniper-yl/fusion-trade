---
task_id: DS-DEV-361
stage: dev
role: dev
---

# 完成回执：DS-DEV-361（dev 阶段，角色 dev）· R7 返工交付（§十二 M1）

- 返工依据：PM-1609 粗评 R7 缺陷 D-1（`poll_role` 不传 `session` → 一律 `host_unavailable`、票永不离开 inbox）；本轮回合 **DEV-117**
- 返工范围：**只做 §十二 M1**（M1-1 会话解析接回 loader 正路 / M1-2 detail 可辨识 / M1-3 mode 依赖显式化 + 部署口径）+ 同件 C-19（`FT_QUEUE_POLL_COOLDOWN_S` 真读）；首轮 T1–T4 实现未改
- 交付件：`虚拟团队/流转/交付-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.md`（22,828 B，MD5 `87889882ec8e9abc834fd670d8ba20ec`，现行版含 §七 R7 返工正文与 V1–V6 原始输出）
- patch：`虚拟团队/流转/patch-DS-DEV-361-自流转v2实施-常驻轮询唤醒-开发.patch`（10,517 B，MD5 `45d27467a2aa171a5a424c514422923f`，**2 文件**：`scripts/queue_monitor.py` + `scripts/test_dev361_unit.py`）
- 基线：`8b7591f`（当前 HEAD；首轮 12 文件 patch 已入 `4a0e948`，故返工不再以 `9201611` 重出全量）→ 干净 detached worktree `git apply --check` rc=0 → `git apply` rc=0 → 解出物 2/2 与工作区逐字节相等（`517f527f…` / `a7a4908b…`）
- 改动：`poll_role` 改走 `adapters.loader.load_chain(role, probe_alive=False)` 取链内 `zcode_app` 的 `_session` 注入 `ZcodeAppAdapter(session=…)`（`grep sess_ scripts/queue_monitor.py` rc=1 零命中、无硬编码）；detail 改可辨识 `no_registry` / `no_session` / `mode_inline` / `host_start_failed` / `loader_error:…`；`--poll-cooldown-s` 默认 `None` 时真读 `FT_QUEUE_POLL_COOLDOWN_S`（硬下限仍 ≥1800）；`test_dev361_unit.py` 新增 `T5SessionInjectionTest` 5 用例（含非 mock：读真实 `state/agents_runtime.json` + `_Spy` 拦截构造参数断言 session 非空且等于注册表值）
- 验收真跑：V1 `FT_ZCODE_MODE=host` 沙箱真票 → `polled[0]={"ok":true,"channel":"zcode_app"}` + `_log` 落 `poll_sent`；V2 空盘 → `polled=[]`、`_log` 不存在；V3 立即二次跑 → `poll_cooldown`；V4 inline 有票 → `detail=mode_inline`、票留 inbox、`attempt: 1` 不变；V5 非 mock 用例绿；V6 定向 **18/18** 绿 + dev360 回归 **30/30** 绿 + 全量 v1 **602 passed / 91 subtests passed**（`pytest orchestrator/v1`，PM 同口径；`orchestrator/v1/tests` 子目录为 511/89），零新增红
- 部署口径：值班员 cron 行必须 `source /home/super/.orca/wb-sign-notify/wakeup_env.sh`（含 `FT_ZCODE_MODE=host` 与 `ZCODE_BIN`）；未导 host 时 detail 记 `mode_inline`，不再笼统报宿主不可用
- 禁改与边界：`orchestrator/v1/wakeup.py`、`orchestrator/v1/orchestrator.py` `git diff --stat` 空输出；零写库（全沙箱 `/tmp/q361_*`）；未 commit/push、未改索引状态、未改台账既有结论
- 副作用（如实声明）：V1 真跑在 `state/zcode_app/qa/` 起/复用宿主，并按协议 §二 模板（不带单号）向 qa 常驻会话投一条消息——彩排必需，未触碰卡片/索引/台账
- 结论：R7 返工交付完成，待 PM 粗评 + R11 独立复核（DS-QA-345 / #707）
- 产出会话：开发（本会话，R7 返工）
