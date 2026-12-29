# 派单：DS-DEV-725 · SYS-9 模型健康熔断 · 开发

> **单号** DS-DEV-725｜**索引** #740｜**派单回合** PM-1708（2026-12-29）
> **承接角色**：开发（本轮由 PM 按规格最小改法实施，R11 独立复核 DS-QA-363）｜**优先级** P0
> **来源**：顾问规格 `虚拟团队/流转/顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §三（用户 2026-12-29 批准推进）；
> 证据：2026-12-28 magpie 路由到不支持 function call 的模型，de 会话启动即死、monitor 每分钟空投、5 张票卡约 2 小时；
> 2026-12-29 07:09 又遇 Cloudflare 400 / ModelScope 409。
> **基线**：master `62afb4e` + 本次施工（`scripts/model_health.py` 新增、`queue_monitor.py` 接线、`config/model_health.yaml` 新增、新测）

```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/", "config/", "orchestrator/v1/tests/"]
  parallel_ok: true
```

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 索引同主题在办 | `grep -n "SYS-9\|模型熔断" 虚拟团队/流转/00-任务闭环索引.md` | 无同主题在办单 | PM / PM-1708 |
| 台账水位 | `tail -c 3000 虚拟团队/05-台账.md` | 末回合 PM-1707（结案 738/739） | PM / PM-1708 |
| 编号占用 | `grep -rn "DS-DEV-725\|DS-QA-363" 虚拟团队/` | 未占用 | PM / PM-1708 |
| 白名单 | `grep -n DS-DEV-725 虚拟团队/白名单.md` | 不在白名单（常规单） | PM / PM-1708 |
| 现网 monitor 行为 | `grep -n "def plan_round\|def run_round" scripts/queue_monitor.py` | 单角色严格串行、无健康判定 | PM / PM-1708 |

## §一 目标

把「模型坏死 2 小时静默停摆」变成「5 分钟内停投并告警」：发现坏死 → 停投 → 告警 → 半开探活 → 恢复后自动续投。
编排层不替 magpie 选模型，只对**投递健康**做机械判定。

## §二 取件指纹（施工件，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/model_health.py` | 17739 | 2026-12-29 10:11:31 | `502a3fb42bceb9101639b671b3fb6829` |
| `config/model_health.yaml` | 1126 | 2026-12-29 10:11:36 | `0a78a61db6354a31808e9bf51607e29b` |
| `scripts/queue_monitor.py` | 56915 | 2026-12-29 10:12:13 | `0c19978a8b68a493622931f422b9968c` |
| `orchestrator/v1/tests/test_sys9_model_health.py` | 10329 | 2026-12-29 10:12:30 | `c2a0ff6212c4aea8589933715319cf0d` |

## §三 实现要点（已落地，供 R11 逐条核）

1. `scripts/model_health.py`（新，纯只读判定 + `_state/` 状态 IO）：
   - 配置：`config/model_health.yaml`，`enabled` 默认 **false**；`FT_MODEL_HEALTH=off/on` 可强制覆盖。
   - 死亡判定：投递后 `death_window_s`（180s）内无认领，或投递日志命中 `signatures` 词表 → 记一次死亡。
   - 熔断：连续 `max_consecutive_deaths`（2）次死亡 → `state=open`，停止投递，写 `alarm.jsonl`。
   - 半开探活：`half_open_s`（600s）后 `trip_status` 返回 `half_open`，只放行一条；探活成功复位，再死重新计时。
   - 手动复位：`model_health.py reset <role>`，保留 `manual_reset_at` 供审计。
   - 状态文件：`_queue/_state/circuit_<role>.json`、投递标记 `_queue/_state/poll_<role>.json`。
   - `sweep_deaths()` 用 `claim_ts` 回调判定「投递后已认领=成功」，不直接读票，便于单测与沙箱。
2. `scripts/queue_monitor.py` 接线（4 处，均在既有流程内，不改票/不改索引/不改台账）：
   - `run_round` 开头 `sweep_deaths`（`spawn` 且开关开时才跑）；
   - `apply_circuit` 过滤本轮候选（open 全停、half_open 只放一条）；
   - poll 成功后写投递标记（带 `log` 路径与票号）；
   - 事件日志：`model_death` / `model_trip` / `model_recover` / `poll_circuit_open` / `poll_half_open` / `model_health_failed`；
   - 返回体新增 `model_health: {enabled, deaths, circuit_skipped}`。
   - 开关关或模块异常 → 行为与现在完全一致（异常只记 `model_health_failed`，不拖垮值班员）。
3. 签名词表可配置：新增签名只改 `config/model_health.yaml`，不改代码（单测覆盖）。

## §四 验收门槛（R11 逐条）

| 编号 | 判据 |
|---|---|
| C1 | 四件齐 + §二 指纹逐行实算一致（size/MD5/mtime） |
| C2 | 默认关：`enabled=false` 时 `run_round` 不写 `_state/`、不改变投递集合（与基线同输入同输出） |
| C3 | 连续 2 次死亡 → 第 3 次不投递、`circuit_<role>.json` `state=open`、`alarm.jsonl` 有 `model_circuit_trip` 行（票仍在 inbox、不丢不重） |
| C4 | 半开探活：`half_open_s` 后放行且只放行一条；探活认领 → `recover` + 计数清零；探活再死 → 重新计时 |
| C5 | 手动复位即时生效（`reset` 后 `trip_status=closed`） |
| C6 | 签名词表可配置（新增词命中、无词不误判）；日志扫描只读尾部 8KB |
| C7 | 接线无回归：`orchestrator/v1/tests` 全量绿（`PYTHONPATH=orchestrator/v1`）；`bash -n` 不涉及本单 |
| C8 | 零越权：未改 `_check_patch`/`_check_matrix`/K-1 判域；未写库；未改票格式；未动 `data/` |
| C9 | 告警格式向后兼容（`at`/`task`/`reasons` 保留，附加 `role`/`signature`/`deaths`） |

## §五 执行约束

- 只改 §二 四件；禁 `git add .` / `git add -A`，点名 add。
- 禁写库、禁碰 `data/`、禁改复权口径、禁改 `src/`。
- 熔断开关默认关：灰度观察一轮真实流转后再由用户决定是否常开。

## §六 交付物

`交付-DS-DEV-725-…-开发.md` + 四件代码 + `DONE_DS-DEV-725.md`（stage=dev/status=done）+ patch。

## §七 零越权边界

不改编排协议、不改索引/台账（PM 记）、不碰 SL 线、不做 SYS-11（须等 SYS-9/10 结案后另派）。

## §八 后续流程

受理检查 → 粗评 → R11（DS-QA-363）→ 结案评审 → 结案 → git 入库。

## §九 依据

顾问规格 §三；`虚拟团队/流转/协议-自流转目录待办盘-v2-常驻轮询唤醒-PM.md` §五；`scripts/queue_monitor.py` 现有投递链。

## §十 Git 结案提交锁定（四字段）

| 字段 | 内容 |
|---|---|
| 归属线 | 系统线（结案人=PM） |
| 预取编号 | DS-QA-363（R11） |
| 结案判据 | C1–C9 全 PASS（含全量回归绿） |
| 交付物边界 | §二 四件 + 交付/回执/patch；不得扩缩 |
