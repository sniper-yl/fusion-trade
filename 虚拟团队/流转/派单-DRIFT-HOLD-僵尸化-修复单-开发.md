# 派单：DRIFT-HOLD-僵尸化-修复单 · drift hold 僵尸化根因修复

> **单号**：DRIFT-HOLD-僵尸化-修复单（已分配 **DS-DEV-331**，待开发交付后 PM 派发 R11 复核单给测试质量角色）
> **索引**：#656（↑ 索引已新增）
> **台账回合**：DM-001（↑ 台账已追加）
> **派发角色**：开发
> **承接角色**：开发
> **任务性质**：开发单（R11 复核需测试质量角色独立复核，PM 派单）
> **立单时间**：2026-12-15

---

## §零 前置状态核实表（派单前必填，不填不准派单）

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|--------|----------|----------|-------------|
| 白名单检查 | `grep "DRIFT-HOLD\|drift.*hold.*僵尸\|resolve_hold.*done" 白名单.md` | 因 R11 适用，需测试质量角色独立复核 |
| 读索引实行 | `grep -n "drift.*hold\|resolve_hold" 虚拟团队/流转/00-任务闭环索引.md` | 状态：未发现（等待新增 #656） | |
| 读台账最新回合 | `tail -5 虚拟团队/05-台账.md \| grep -E "DM-|DA-SYS" | 状态：未发现（等待新增 DM-001） | |
| 交付件/报告 mtime | `stat 虚拟团队/流转/派单-DM-001*.md 虚拟团队/流转/流转/*.md 2>/dev/null \| grep -i "modify"` | mtime：待新增 | |
| drift hold 根因确认 | `ls orchestrator/v1/state/hold/*.md 2>/dev/null \| grep -E "DS-DE-272|DS-DEV-318" \| wc -l` | 结果：2（存在僵尸 hold） |

---

## §一 任务目标

**修复内容**：解决 `orchestrator.py` 中 drift hold 僵尸化问题。

**问题根因（已确认）**：
- `resolve_hold(task_id)` 只在 `move_task` 成功时调用（`orchestrator.py:128`）
- done 状态卡片永远不会再次触发 `move_task`（已是最终状态）
- drift hold 在 `three_check` 不一致时被写入（`cmd_advance:305-325`），之后即使三读一致会导致 hold 成为僵尸（`resolve_hold` 永不调用）

**现象**（两例已确认）：
1. `DS-DE-272.md`（index #557，drift hold @12-12 13:20:05）
2. `DS-DEV-318.md`（index #646，drift hold @12-13 22:45:19）
- 现态 `three_check` 返回 `ok=True`，但 hold 文件仍在 `state/hold/`
- `state/hold/_resolved/` 中为旧实例，无最新清理证据

---

## §二 前两次漏洞 → 本单针对性硬化

**第 1 次漏洞**：`resolve_hold()` bug（已修复）
- 时间：2026-12-10 修复点
- 问题：pm-review→test（R11 派发）等路径漏调 `resolve_hold`
- 影响：残留僵尸 hold 被唤醒器反复催
- 修复：`cmd_advance:128` 增加调用

**本单漏洞**：done 状态卡片不触发 `resolve_hold`
- 问题：`move_task` 只在 cur≠tgt 时调用 `resolve_hold`；done 卡片 cur==tgt，永不推进
- 影响：后续三读一致后 hold 成为僵尸，永久驻留 `state/hold/`
- 修复：`cmd_advance:319-320` 增加对 `res['ok']=True` 的 `resolve_hold(tid)` 调用，无论卡片是否推进

**加固方案**：
1. 在 `cmd_advance` 三读后增加：
   ```python
   if res["ok"]:
       # 确保 drift hold 等僵尸积压最终被清理（不论卡片是否推进）
       resolve_hold(tid)
       # 原有 move_task 逻辑保持不变（已调用 resolve_hold，幂等）
   ```
2. 增加回归测试：写一个 done 状态卡片触发三读不一致 → hold → 三读一致 → resolve_hold 清理

---

## §三 验收门槛

### §三-A 正向门槛（必填）
- [ ] `orchestrator.py` 增加 `if res["ok"]: resolve_hold(tid)` 调用（319 行后）
- [ ] 触发测试：手动写一个 done 状态 hold（如 `DS-XXX.md`，three_check=ok=False），做一次 `advance` → hold→ done → 再 `advance` → hold 被清到 `_resolved`
- [ ] 现存僵尸 hold（DS-DE-272、DS-DEV-318）下次 `advance` 后被清 📝（暂不清理待确认，先验证修复生效）

### §三-B 反例门槛（**必填，不得留空，不得少于 3**）
- [ ] N1：修复后不破坏现有推进链（advance 空轮持续不报错）🛡️
- [ ] N2：drift hold 在三读一致时被清理（verify `state/hold/DS-XXX.md` 不再存在）🛡️
- [ ] N3：`_resolved/` 中仅包含本次 `resolve_hold` 生成的实例（无重复旧实例）🛡️

### §三-C 无红线违规
- [ ] R1-R12（红线为唯一权威）

### §三-D E2 测试
- [ ] 描述：手动验证 cycle：`write_hold → hold 存储` → `cmd_advance（three_check=ok=False）` → `cmd_advance（three_check=ok=True）` → `resolve_hold` 清理
- [ ] 预期：hold 文件此时从 `state/hold/` 移动到 `state/hold/_resolved/`

---

## §四 开发执行指引

**基准线**：当前 `orchestrator/v1/orchestrator.py`（基线 `125f7e3`）

**修改位置**：
- `cmd_advance()` 函数（约 305-400 行）
- 三读检查后增加 `if res["ok"]: resolve_hold(tid)` 调用（在 move_task 调用前后均可 —— resolve_hold 为幂等检查 `if p.exists()`）

**不涉及文件**：
- `state/hold/*.md` 现存僵尸 hold 保持原位（验证阶段可用）
- 其他核心文件（`wakeup.py`、`advance_cron.sh`等）不在本次范围

**交付物**：
1. 交付文档：`虚拟团队/流转/交付-DRIFT-HOLD-僵尸化-修复单-开发.md`
2. patch：`虚拟团队/流转/DRIFT-HOLD-僵尸化-修复单.patch`

**提交规范**（§十）：
- commit message 包含四字段（归属线/预取编号/判据/文件边界）
- `git add orchestrator/v1/orchestrator.py`；`git commit -m "..."`
- `git push` 落盘

---

## §五 设计对应

- **DRFT-HOLD-01**：drift hold 在 done 状态永不清理
- **DRFT-HOLD-02**：wakeup.py 不推送 drift hold（§4.6 6）——本单修复 cmd_advance 清理逻辑
- **DRFT-HOLD-03**：resolve_hold 幂等性（`if p.exists()` 检查）

---

**开发（本会话） · 2026-12-15 · DM-001 · drift hold 僵尸化根因修复**

**PM 取号 DM-001 后注明**：R11 适用，需测试/质量角色独立复核（R11：角色不得越权代写复核报告，PM/守门人/开发不得代写复核报告）。
