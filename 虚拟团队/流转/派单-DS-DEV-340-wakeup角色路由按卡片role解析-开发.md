# 派单：DS-DEV-340 · wakeup 角色路由修复（按卡片 role 解析，对齐 v1bridge）

> **单号**：DS-DEV-340
> **索引**：#666
> **台账回合**：PM-1432
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-17　**优先级**：P1（自流转投递路由断点，结构性阻塞 DE/AR/QA 线单进入真会话）
> **来源**：用户 2026-12-17 点名「我现在没有看到一例从派单到结案完整闭环的自动流转」；PM 实测定位（见 §零）
> **R11 适用**：是（适配器路由代码改动 + 回归测试）→ **R11 预取 DS-QA-317**
> **📌 提示词见会话正文**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-17 |
| 读索引实行 | 无同主题在办单；#666 为新建行（系统线最高 #665 DS-DEV-339 结案之后顺延） | PM / 2026-12-17 |
| 读台账最新回合 | `## 回合 PM-1430`（DS-DEV-339 复核通过）为最新；DS-DEV-340 无历史回合；PM-1431 为 339 结案预取，不占用 | PM / 2026-12-17 |
| 读交付件/报告 mtime | 无（新单）；病灶文件实测见下方故障定位 | PM / 2026-12-17 |
| 同主题在办单排查 | 系统线 #664 DS-DE-296（已派发，但已 escalated max_wakes=3，await_done hold，非在办执行态）；策略线无相关单 | PM / 2026-12-17 |

## §一 故障定位（PM 实测，已定位第二根因）

**背景**：DS-DEV-339（ENV_RE NameError）已结案，全角色 probe 恢复 `alive/idle`，投递链不再静默降级 fs_queue。但用户仍点名「没见到一例从派单到结案完整闭环的自动流转」。PM 进一步实测定位第二根因：

**根因**：`orchestrator/v1/wakeup.py` `resolve_role(hold, card_state, warnings)` 仅按卡片**状态目录** `STATE_ROLE` 映射角色：

```python
STATE_ROLE = {"check":"dev", "dev":"dev", "test":"qa", "pm-review":"pm", "test-review":"pm"}
```

即 `check→dev`、`dev→dev`，**完全忽略卡片 `task["role"]` 字段**。而 `advance` 侧写指针用的是 `v1bridge.expected_role`：

```python
def expected_role(task, stage): return "qa" if stage == "test" else task["role"].lower()
```

两者**分歧**：DE 线单（role=DE）在 `check` 阶段，`advance` 正确把 PENDING 写到 `sessions/de/PENDING_*.md`，但 `wakeup` 却把投递指针投给 **dev** 会话。DE/AR/QA 线单的投递指针全部被误投到 dev 会话，DE/AR 线单**永远没有自动流转案例**。

**实证**：DS-DE-296（卡片 `role=DE`，状态 `check`）：
- `orchestrator/v1/sessions/de/PENDING_DS-DE-296.md` 存在（advance 写对了 de 目录）
- `orchestrator/v1/state/wakeup.jsonl` 中 22 条 DS-DE-296 投递**全部 `role:"dev"`，零 `role:"de"`**
- DS-DE-296 已 escalated `max_wakes=3`（episode `DS-DE-296|check`，`reason=backoff`）——DE 会话从未被真实唤醒，delivered 全是误投到 dev 的假投递。

## §二 修复要求（开发承接）

### 2.1 代码改动（`orchestrator/v1/wakeup.py`）

`resolve_role` 增 `card: dict | None` 形参，`check/dev` 阶段取卡片 `role` 字段小写，对齐 `v1bridge.expected_role`：

- `check` / `dev` 阶段：`return str(card["role"]).lower(), stage`（DE→de、AR→ar、QA→qa、DEV→dev）
- `test` 阶段：恒定 `qa`（不变，测试归 QA）
- `pm-review` / `test-review` 阶段：恒定 `pm`（不变，复核归 PM，不随任务线变）
- 卡片缺 `role` 字段：退回 `STATE_ROLE[stage]` 目录映射（防御分支，不应发生）
- 卡片缺失（`card_state is None`）：保留原 `HOLD_FALLBACK_ROLE` + `WORD_ROLE` 兜底逻辑不变

**run 持有循环调用点**（约 L519）：`card_state, _card, card_warn = read_card(...)` 改为 `card_state, card, card_warn = read_card(...)`，并把 `card` 传入 `resolve_role(hold, card_state, card, warnings)`。

**禁止**：不要放宽 gate、不要伪造 DONE、不要改 `STATE_ROLE` 常量表结构（保留 test/pm-review/test-review 映射不变，仅 check/dev 行为改为读卡片 role）。

### 2.2 回归测试（`orchestrator/v1/tests/test_wakeup.py`）

新增 `test_role_routed_from_card_role_not_state_dir`（置于 `TestE1ScanAndRole`）：
- 构造 4 张卡片：DE@check、AR@dev、QA@test、DEV@check，各配 `add_hold(await_done)`
- `add_card` 需支持 `role` 形参（默认 `"DEV"`，向后兼容，不要破坏既有用例）
- `run_wakeup` 后断言投递角色序列为 `["de","ar","qa","dev"]`、阶段序列为 `["check","dev","test","check"]`
- 断言：DE/AR/QA/DEV 四线各自的投递落**自己角色**的会话，而非全投 dev

### 2.3 验收判据

1. `resolve_role` 单元行为：DE@check→(de,check)、AR@dev→(ar,dev)、QA@test→(qa,test)、DEV@check→(dev,check)；卡片缺 role→退回目录映射；卡片缺失→兜底（均不抛异常）
2. 回归测试通过；`test_wakeup` 全量**零新增红**（注：`test_board_shows_esc_only_for_escalated` 基线既有报错 `orchestrator.TASKS` 命名空间问题，stash 基线复现同报错，非本次引入，不要在本次修复中顺带改）
3. 与 `v1bridge.expected_role` 口径一致：`check/dev` 取 `task["role"].lower()`、`test` 恒 `qa`

## §三 约束

- 红线 R1–R12 + R11.1（唯一源 `虚拟团队/纲领/04-红线与约束.md`）：本次改动不涉数据、不涉复权、不涉库写，合规。
- 改 `wakeup.py` / `test_wakeup.py` 前先 `git diff` 确认无在办会话并发改动（双会话协作约定，见 AGENTS.md §八）。
- 提交单位：开发交付件 + patch，由 PM 受理（R11 适用，需 QA 独立复核）。
- 不要"顺手修"边界外的东西。

## §四 交付物（开发产出）

1. **交付件**：`虚拟团队/流转/交付-DS-DEV-340-wakeup角色路由修复-开发.md`（含 ## Evidence Matrix）
2. **patch**：`orchestrator/v1/wakeup.py` + `orchestrator/v1/tests/test_wakeup.py` 改动
3. **DONE 回执**：`orchestrator/v1/sessions/dev/DONE_DS-DEV-340.md`（开发签收后落盘）

## §五 流程

开发交付 → PM 受理（sign accept）→ QA-317 独立复核（R11）→ PM 结案评审（sign close）→ 结案。

## §十 Git 结案提交锁定四字段（PM 结案时填，开发不填）

| 字段 | 值（开发可见，结案时由 PM 锁定） |
|------|------|
| **单号** | DS-DEV-340 |
| **索引行** | #666 |
| **台账回合** | PM-1432（派单）→ PM-143X（结案，PM 结案时填） |
| **交付件路径** | `虚拟团队/流转/交付-DS-DEV-340-wakeup角色路由修复-开发.md` |

---

*PM（本会话） · 2026-12-17 · PM-1432 · DS-DEV-340 派单：wakeup.resolve_role 角色路由修复（check/dev 取卡片 role，对齐 v1bridge.expected_role），R11 预取 DS-QA-317。*
