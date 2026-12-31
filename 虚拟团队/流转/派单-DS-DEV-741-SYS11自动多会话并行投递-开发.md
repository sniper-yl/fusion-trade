```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/", "config/", "orchestrator/v1/tests/"]
  parallel_ok: true
```

# 派单：DS-DEV-741 · SYS-11 自动多会话并行投递 · 开发

> **单号** DS-DEV-741｜**索引** #773｜**派单回合** PM-1795（2026-12-31）
> **派发角色** PM｜**承接角色** 开发（开发）｜**优先级** P1｜**R11 适用**（另派 DS-QA-380，预取号）
> **施工基线** `master@ddbf10ac`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-741`
> **model_tier**：`strong`（投递层判定改动 + 新单测 + 沙箱回放）
> **来源**：用户 2026-12-31 指令「请立单 SYS-11 自动多会话并行投递」+ 顾问规格 `虚拟团队/流转/顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §五（前置 SYS-9/DS-DEV-725 与 SYS-10/DS-DEV-726 均已结案）
> **红线段**：SYS-11 属系统线（dev 执行、qa 复核、PM 结案），不占策略线 de 通道。

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 索引同主题在办 | `grep -n "SYS-11\|并行投递" 虚拟团队/流转/00-任务闭环索引.md` | 无同主题在办单 | PM / PM-1795 |
| 前置单结案 | 索引 #740 DS-DEV-725（SYS-9）与 #741 DS-DEV-726（SYS-10） | 均「结案」 | PM / PM-1795 |
| 台账水位 | `grep -oE "^## 回合 PM-[0-9]+" 虚拟团队/05-台账.md \| tail -1` | 末回合 PM-1794 | PM / PM-1795 |
| 编号占用 | `grep -rn "DS-DEV-741\|DS-QA-380\|#773" 虚拟团队/` | 未占用 | PM / PM-1795 |
| 白名单 | `grep -n DS-DEV-741 虚拟团队/白名单.md` | 不在白名单（常规单） | PM / PM-1795 |

## §一 任务目标

把 `scripts/queue_monitor.py` 的投递判定从「同角色有在手票就整轮不唤醒（单角色严格串行）」改为
**角色上限内且在飞票不冲突就再开会话**，并保留 SYS-9 熔断联动、SYS-10 冲突判定、claimant 唯一等既有硬约束。

**规格 §五 最小版要点（实现边界，逐条可验收）**：
1. **角色并行上限（配置化）**：`de 2 / dev 2 / qa 2 / ar 1`；`pm / guardian（守门人）/ supervisor（监督者）` 不自动多开（制衡与单派单人原则）。上限值放配置文件（建议新增 `config/parallel_dispatch.yaml`），不得写死在代码里。
2. **投递判定**：每轮对每角色，`可投数 = min(上限 − 在手数, inbox 中与在手票不冲突的票数)`；冲突判定**调用 SYS-10 `scripts/conflict_check.py` 的 `pair_conflict`**（写∩(写∪读) 非空 / `external_source` 同且非空 / `workspace_paths` 前缀重叠 / 任一方 `parallel_ok: false` → 冲突；只读+只读不冲突）。
3. **熔断联动（SYS-9）**：角色熔断（`scripts/model_health.py` 状态 open）时该角色可投数 = **0**；`half_open` 只放行 1 条探活（沿用 `apply_circuit` 现有语义）。解除后自动恢复。
4. **冷却粒度**：现 1800s 冷却按角色计，多开后改按「角色+槽位」或只对同一票防重复投递；**已认领票不重复唤醒**的既有判据保留（713/361 合同：`poll_claimed_busy` 事件仍在，单票场景行为不变）。
5. **claimant 唯一不变**：每会话认领一张票、登记 claimant（现有 `scripts/queue_ticket.py` 机制，不改票格式）；同一票不得被两会话认领；会话死亡票回 inbox 路径不变，死亡计数喂 SYS-9 熔断。
6. **成本护栏**：并行即 token 按会话数翻倍——上限即成本闸；**inbox ≥2 且有不冲突票才开第二会话**，单票时行为与现在完全一致。
7. **灰度开关默认关**：配置 `enabled: false` 默认关（关=完全不改变现有串行投递行为）；回滚 = 关开关回串行。
   **按用户 2026-12-31 指令：先 `qa` 角色开灰度，观察 3 张真实单（认领→交付→seal 走完且无双执行/无撞锁/日志无异常）后才可扩围；扩围须用户或 PM 书面批准，开发不得自行改灰度角色白名单。**
8. **可观测**：日志新增 `poll_parallel` 事件（角色、在手数、上限、本轮新开数、跳过原因：`limit` / `conflict` / `circuit` / `gray_off`），监控看板直接可读。

## §二 取件指纹（施工件，实算）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `scripts/queue_monitor.py` | 80962 | 1798611005 | `f111f9845bc375b04e02bd09ee5e0d26` |
| `scripts/model_health.py` | 18179 | 1798624597 | `194b697a392608950cc4cd50da93aad1` |
| `config/model_health.yaml` | 1126 | 1798510296 | `0a78a61db6354a31808e9bf51607e29b` |
| `scripts/conflict_check.py` | 14680 | 1798543967 | `ff9e986d9ba8b7de41db805b70ddd145` |

> 上表 `queue_monitor.py` 为**待改**件；`model_health.py` / `config/model_health.yaml` / `conflict_check.py` 为 **SYS-9 / SYS-10 产物，只读引用（不修改）**。
> 基线 `master@ddbf10ac`。新增文件（`config/parallel_dispatch.yaml`、`orchestrator/v1/tests/test_sys11_parallel_dispatch.py`）不进本表，交付时在交付件里列实算指纹。

## §三 实现约束

- 只改：`scripts/queue_monitor.py`（plan_round / 投递判定 / 冷却 / 日志 / 灰度开关接线）；
  新增：`config/parallel_dispatch.yaml`（上限 + 灰度开关 + 灰度角色白名单 + inbox 多开阈值）；
  新增：`orchestrator/v1/tests/test_sys11_parallel_dispatch.py`（沙箱单测）。
- **禁改**：`scripts/model_health.py`、`config/model_health.yaml`、`scripts/conflict_check.py`（SYS-9/10 产物，只读调用）、`scripts/queue_ticket.py`（票格式/claimant 机制不变）、`orchestrator/v1/orchestrator.py`、`data/`、`纲领/`、台账/索引。
- 写库串行硬约束不变：写库单（`writes_tables` 非空）之间及其与读该表的单不得并行（由 `conflict_check.pair_conflict` 判）。
- 台账守门人记不变：开发不写台账、不写索引、不写流水。
- 手动 claimant 登记不变：不新增/不修改 claim 字段语义，不改票格式。
- 不得新增外部依赖；不得改 cron/定时器注册；不得改 `writes_tables` 约束的判定规则本身。

## §四 验收门槛（R11 逐条）

| 编号 | 判据 |
|---|---|
| C1 | 取件指纹 4/4 与 §二 逐行一致；改动面仅 §三 所列（新增件实算指纹列出）；patch 对基线 `git apply --check` rc=0 |
| C2 | 上限配置化：`config/parallel_dispatch.yaml` 给 `de 2 / dev 2 / qa 2 / ar 1`；`pm/guardian/supervisor` 上限=0（不自动多开）；改配置不改代码 |
| C3 | 冲突判定接入 SYS-10 `conflict_check.pair_conflict`；不冲突才开新会话；**冲突单不并行** |
| C4 | 熔断联动：角色熔断（open）时该角色可投数=0；half_open 只 1 条探活；解除后恢复 |
| C5 | 灰度默认关：`enabled: false` 时行为与基线完全一致（零行为变化，单票场景回归）；开启后仅启用角色（先 qa）生效；回滚=关开关 |
| C6 | 冷却粒度改「角色+槽位/票」后：已认领票不重复唤醒；`poll_claimed_busy` 事件保留；单票行为不变 |
| C7 | 可观测：`poll_parallel` 日志事件含角色/在手数/上限/本轮新开数/跳过原因（limit/conflict/circuit/gray_off） |
| C8 | claimant 唯一：并发认领同一票 → 仅一个 claimant 成功，无双执行（并发测试证据）；死亡回盘路径不变 |
| C9 | **实测证据（沙箱回放，不接受只读代码结论）**：① 同角色 2 张不冲突单**同时在跑**（并行认领两条不同票面的实测日志）；② 冲突单不并行（写库单等冲突解除后才投）；③ 上限=2 时第 3 张不投且日志记 `limit`；④ 熔断时该角色投递数=0 的实测；⑤ 灰度关时零变化对照 |

## §五 反例门槛（必填，≥3）

| 编号 | 反例 | 预期 |
|---|---|---|
| R1 | 灰度 `enabled: false` 下跑同角色 3 票 | 与基线一致：仅串行、只开 1 个会话、`poll_parallel` 记 `gray_off` |
| R2 | 上限=2 时 inbox 3 张不冲突票 | 第 3 张不投（日志 `limit`），不超上限开第 3 个会话 |
| R3 | 冲突单（写库 `writes_tables` 重叠 / 同 `external_source` / `workspace_paths` 重叠 / `parallel_ok: false`）在飞时再投 | 不并行（日志 `conflict`），等冲突解除自动投 |
| R4 | 角色熔断 open 后本轮投递 | 投递数=0（含并行槽位），票留 inbox 不丢不重 |
| R5 | 两会话并发认领同一票 | 仅一个 claimant 成功，另一失败；无票被双执行 |
| R6 | 改动触及禁改面（SYS-9/10 产物、`queue_ticket.py`、`data/`、`纲领/`、台账/索引、票格式） | 越界 → R11 打回，不得结案 |

## §六 交付物与取证

- 交付件 `交付-DS-DEV-741-SYS11自动多会话并行投递-开发.md`（首行 `# 交付：DS-DEV-741`、三必答、`## Evidence Matrix` 七列字面标题 E1–E5+）。
- 正向非空 patch（对基线 `ddbf10ac`）、`DONE_DS-DEV-741.md`（只由 `queue_ticket.py seal` 生成，禁预写）、outbox 证据目录（沙箱回放日志：并行两条 / 冲突串行 / 上限 / 熔断 / 灰度关对照）。
- 单测：`.venv/bin/python -m pytest orchestrator/v1/tests/test_sys11_parallel_dispatch.py -q` 实跑输出 + 全量回归 `.venv/bin/python -m pytest orchestrator/v1/tests/ -q`。

## §七 零越权边界

- 不派 QA、不判 gate、不签放行、不执行结案评审；开发只交付。
- 不代替 PM/用户批准扩围；不自行把灰度角色从 qa 改成 de/dev，不自行把 `enabled` 改 true。
- 不改票格式、不改 claimant 机制、不改写库串行约束、不改台账/索引/流水。

## §八 后续流程

受理（PM）→ 粗评（PM）→ R11 独立复核 DS-QA-380（沙箱回放证据必含）→ 结案评审（PM）→ 结案。灰度扩围另报。

## §九 依据

- 顾问规格 `虚拟团队/流转/顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §五（SYS-11 设计 + 验收判据）。
- 用户 2026-12-31 指令：角色上限 de 2/dev 2/qa 2/ar 1、pm/守门人/监督者不自动多开；conflict 不冲突才再开；SYS-9 熔断投递数 0；灰度默认关先 qa 观察 3 张真实单再扩；写库串行/台账守门人记/手动 claimant 登记不变。

## §十 Git 结案提交锁定

- 归属线：系统线（结案人=PM；预取结案编号 PM-1796 区间，以结案时水位为准）。
- 交付物文件边界：`scripts/queue_monitor.py`、`config/parallel_dispatch.yaml`、`orchestrator/v1/tests/test_sys11_parallel_dispatch.py` 及本单流转件（交付件/派单/粗评/复核报告/patch）。
- 开发只交付，不自行提交业务代码；PM 按双线结案流程逐文件点名提交（禁 `git add .`/`-A`）。

*PM 派单 · 2026-12-31 · PM-1795 · DS-DEV-741*
