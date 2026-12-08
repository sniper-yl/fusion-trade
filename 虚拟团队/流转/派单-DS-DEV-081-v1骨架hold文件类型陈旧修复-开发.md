# 派单：DS-DEV-081 · v1 骨架 hold 文件类型陈旧修复（write_hold idempotent 态变不刷新）

> **单号**：DS-DEV-081（PM 取号）　**索引**：#597　**台账回合**：PM-1148（立单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：P2 骨架显示瑕疵（board hold 列显示陈旧类型；权威判定以 advance 实时输出为准，不影响门禁，但误导 PM/执行方对等待原因的判读）
> **R11**：必派，预取 DS-QA-243（改骨架判定层辅助函数，不享免 R11 豁免）　**结案预取**：PM-1149
> **验收基准（唯一）**：本派单 §三 J1~J5 + 文末「本次取证」
> **来源**：用户裁定（2026-12-08，item「骨架瑕疵挂账」→「单开开发单修掉」）

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DEV-081 非白名单（新单立单）
- [x] 索引实行已读：在途单 #594 DS-DEV-078（待复核）、#595 DS-DEV-079（执行中/打回返工）、#596 DS-DEV-080（待复核）、#592 DS-AR-071（执行中/连带打回）
- [x] 台账最新回合已读：PM-1147（用户裁决登记 + 收口小结）
- [x] 偏差实证（PM 2026-12-08 只读实测）：
  - 根因：`orchestrator.py` L125-133 `write_hold(..., idempotent=True)` 在 `state/hold/<ID>.md` 已存在时直接 `return None`——**不比对类型**。任务等待原因变更后（如 `drift` → `await_done`、`await_sign` → `receipt_rejected`），旧文件原样残留，board 的 hold 列持续显示上一种类型。
  - 本轮实证：DS-DEV-077 在 advance 已报 `await_done`（等 QA 的 DONE），board hold 列仍显示更早的 `await_sign`/`drift` 陈旧类型；DS-AR-071 打回 dev 后 hold 仍标 `await_sign`。
  - 归属：既有骨架行为（DS-DEV-052 时代），`git status` 该文件在途改动为零（HEAD `02115b9` 一致），非 DS-DEV-077/078/079/080 任一单范围。
  - 设计意图须保留：`idempotent` 的初衷是 await_done 类**不逐轮刷档**（每轮 advance 重写文件会制造 mtime 噪声与无谓 IO）——本单只修「类型变了不刷新」，不得废除幂等。
- [x] 三源一致性确认：一致（新单）

> **派单人确认**：用户已裁定单开开发单；缺陷实证确凿且修法边界清晰，同意派单。**PM · 2026-12-08**

---

## §一 任务目标

让 `state/hold/<ID>.md` 的**类型（类型头与类型段落）始终反映当前真实等待原因**，同时保留幂等初衷：

a. `write_hold(idempotent=True)` 在文件已存在时**先读出现存 hold 的类型**：类型相同 → 维持现状不重写（保幂等）；类型不同 → 旧件 rename 入 `state/hold/_resolved/`（沿用现有留档机制）后写新件。
b. 非幂等路径（`idempotent=False`，现状已 rename 留档）行为不变。
c. hold 解除路径（清 hold / `_resolved` 归档）语义不变；不得触碰 advance 的 HOLD 判定、退出码与三读一核前置门。
d. 新增/修改单测覆盖 J1~J3 场景（沙箱内跑，禁触碰实盘 `state/hold/`——遵守 DS-DEV-080 建立的隔离约定；若 DS-DEV-080 尚未过 R11，一律 /tmp 沙箱副本执行）。

## §二 前单教训 → 本单硬化

- DS-DEV-077 教训：口径表与断言逐项一致、双向验证 → J4 要求修复前行为可被新用例抓红。
- 显示瑕疵的下游代价是判读错误：PM/执行方按 board 误判「在等谁」，可能向错误角色发起催办。修完后 board 的 hold 列即等待原因的唯一可信快照。

## §三 验收判据（J1~J5）

| # | 判据 | 期望 |
|---|---|---|
| J1 | **类型变更刷新**：构造同一任务先后以不同 kind 写 hold（如先 `drift` 后 `await_done`） | 第二次写后 `state/hold/<ID>.md` 头部类型为 `await_done`；旧 drift 件在 `_resolved/` 留档 |
| J2 | **同型幂等保留**：同 kind 连续写两次 | 文件 mtime 不变（未重写）、`_resolved/` 无新增 |
| J3 | **零回归**：现有全套 v1 单测（含 DS-DEV-080 修复后口径）在沙箱跑全绿；advance 对既有 6 张 HOLD 单的判定与退出码不变 | 全绿 + HOLD 清单不变 |
| J4 | **负向自证**：在 HEAD（修复前）副本跑 J1 场景用例必须 FAIL（陈旧类型残留复现），修复版 PASS | 红→绿双向 |
| J5 | **零越权**：diff 仅 `orchestrator.py`（write_hold 及必要辅助）+ 新增/修改单测；`state_map.py`/`justified_exceptions.json`/台账/索引/他人代码零写入；不 commit/push | git diff 面吻合 |

## 四、交付要求

- 交付件：`虚拟团队/流转/交付-DS-DEV-081-v1骨架hold文件类型陈旧修复-开发.md`，首行 `# 交付：DS-DEV-081`，三必答 + 数据口径声明 + 指标来源声明齐全
- 取证：`data/dsdev081/`（J1~J5 原样输出，含修复前红/修复后绿对照），不入 git
- DONE 回执：由执行方会话自落 `orchestrator/v1/sessions/dev/DONE_DS-DEV-081.md`（front-matter `task_id: DS-DEV-081 / stage: dev / role: dev`），PM 不代写
- 红线：不在仓库内跑 v1 单测（DS-DEV-080 未过 R11 前一律 /tmp 沙箱）；未提交在途改动不得 sweep

## 本次取证（立单时 PM 只读实测）

```
$ sed -n '125,133p' orchestrator/v1/orchestrator.py
def write_hold(task, kind, reasons, warnings=None, snapshot=None, idempotent=False):
    p = HOLD / f"{task['task_id']}.md"
    if idempotent and p.exists():
        return None  # await_done 类保持单文件，不逐轮刷档   ← 缺陷点：不比对类型
    ...
$ git status --porcelain orchestrator/v1/orchestrator.py  # 2026-12-08 立单时点：无本单相关在途改动
```

*PM · 2026-12-08 · PM-1148 · DS-DEV-081 立单（用户裁定「单开开发单修掉」）*