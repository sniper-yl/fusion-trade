# 派单：DS-DEV-341 · wakeup QA 阶段投递指针按 stage 选择（pointer_for stage-aware）

> **单号**：DS-DEV-341
> **索引**：#667
> **台账回合**：PM-1438
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-17　**优先级**：P1（QA 独立复核自动投递断点；不修则「派单→结案全自动闭环」无法证明）
> **来源**：DS-DEV-340 结案复盘——QA 阶段唯一一次 wakeup 投递把开发派单给了 QA 会话，QA 拒绝执行（`pointer_for()` stage-blind）
> **R11 适用**：是（wakeup 投递路由代码 + 回归测试）→ **R11 预取 DS-QA-318**
> **📌 提示词见会话正文**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-17 |
| 读索引实行 | 系统线最高 #666 DS-DEV-340 已结案；#667 为新建行，无同主题在办单 | PM / 2026-12-17 |
| 读台账最新回合 | PM-1437（DS-DEV-340 结案）为最新；本单起 PM-1438 | PM / 2026-12-17 |
| 读交付件 mtime | 新单无交付件；病灶 `orchestrator/v1/wakeup.py` 实测 `pointer_for()` 无 stage 参数 | PM / 2026-12-17 |
| 同主题在办单排查 | 系统线/策略线均无同主题在办单 | PM / 2026-12-17 |
| 派单前置核查 | `printf 'y\n' \| ./scripts/pre_dispatch_check.sh DS-DEV-341` 退出 0（13:59:17 CST） | PM / 2026-12-17 |

---

## §一 故障定位（PM 实测证据）

1. `orchestrator/v1/wakeup.py:192` `pointer_for(task_id)` 只按 `派单-{task_id}-*.md` glob 取排序末项，**完全不接收 stage**；调用点 `:579` 已把 `stage` 传给 adapter，却没有传给 `pointer_for`。
2. DS-DEV-340 实证：`wakeup.jsonl` `2026-12-17T05:37:20Z` 记录 `stage=test, role=qa, event=delivered`，但 `state/zcode_app/qa/req.jsonl` 的 pointer 是 `虚拟团队/流转/派单-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`；QA 会话拒绝承接（「承接角色为开发，我当前是 QA 角色」），其后无任何 QA 产出。
3. 结果：`test` 阶段永远拿不到 QA 复核单指针 → QA 自动会话无法启动 → 「从派单到结案完整闭环的自动流转」至今零案例（用户 2026-12-17 点名）。

## §二 交付范围（仅此两项，越界即返工）

- `orchestrator/v1/wakeup.py`：`pointer_for(task_id, stage=None)` 增加 stage 形参；`stage == "test"` 时优先匹配 QA 复核单命名 `派单-{task_id}-R11-*.md`（取其排序末项），无命中再回退现有通用 glob；非 test 阶段行为完全不变。调用点把 `stage` 传入。**禁改 `STATE_ROLE`、`resolve_role`、`HOLD_TYPES`、`PUSH_TYPES`、backoff 参数**（DS-DEV-340 已验收边界）。
- `orchestrator/v1/tests/test_wakeup_pointer_stage.py`（新建）：至少覆盖 ①test 阶段存在 R11 派单件 → 返回 R11 件；②test 阶段无 R11 件 → 回退通用件；③dev 阶段即使存在 R11 件也返回通用件；④glob 无命中仍返回可读模式串（不拼绝对路径）。

## §三 交付物（全部落 `虚拟团队/流转/`）

1. `patch-DS-DEV-341-QA阶段投递指针按stage选择-开发.patch`（`git diff` 可应用，附 MD5 + SHA256）
2. `交付-DS-DEV-341-QA阶段投递指针按stage选择-开发.md`，内含 **## Evidence Matrix** 七列表（`E 项 / 命令 / 输出摘要 / 产物路径 / mtime / size / MD5`，E1–E5 齐全，数值实测）
3. 会话落 `orchestrator/v1/sessions/dev/DONE_DS-DEV-341.md`：front-matter 含 `task_id: DS-DEV-341`、`role: dev`、`pending_epoch` 对齐 `pending_at[dev]`；派单文件/交付件/patch 三者 SHA256 一致（算错对象按 PM-1418 先例打回）

## §四 验收判据（逐条实测，禁推断）

- `python3 -m pytest orchestrator/v1/tests/test_wakeup_pointer_stage.py -q` 全绿；`python3 -m pytest orchestrator/v1/tests -q` 零新增红（与基线同因的 ambient 红需注明归因）。
- 干净基线 worktree `git apply --check` patch rc=0；apply 后复跑上述测试。
- `pointer_for("DS-DEV-341", "test")` 选 QA 件、`pointer_for("DS-DEV-341", "dev")` 选通用件（命令与实际 stdout 写入 Evidence Matrix）。
- 本单 QA 阶段验证：PM 在 `sign r11` 后创建 `派单-DS-DEV-341-R11-独立复核-测试质量.md`，wakeup 自动投递该文件给 QA 会话；QA 会话须能自行完成 R11 复核并落 DONE——这是本单要证成的**真自动闭环核心证据**（PM 不得代写 QA 报告或 DONE）。

## §五 约束（继承 DS-DEV-340 验收边界）

- 仅改 §二 两文件；禁改 §二明禁项；禁 `git add .` / `git add -A`（已跟踪 `git add -u`，未跟踪逐个点名）；`data/` 永不进 git。
- 不得直接编辑 `虚拟团队/agents/*` 或平台角色副本；不得在 PM 主仓 `npm run build`。
- 交付前跑 R11 自检；证据矩阵缺列/缺 E 项 → close 闸门打回（DS-DEV-340 PM-1437 前车之鉴）。

## §十 Git 结案提交锁定四字段

| 字段 | 值 |
|---|---|
| 提交人 | 开发（DS-DEV-341 交付）/ PM（结案入库） |
| 提交范围 | 仅 §二 两文件 + §三 交付件；逐路径点名 add，禁 -A |
| commit message | `DS-DEV-341 QA阶段投递指针按stage选择（pointer_for stage-aware + 回归测试）：...` |
| 分支/远端 | master → gitee，结案评审通过后由 PM 执行 |
