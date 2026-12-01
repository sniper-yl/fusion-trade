# 交付 DS-DEV-045 · DS-DEV-040 补做：E6 配置清理留证 + C2 闸门标签顺序

> **派单**：`虚拟团队/流转/派单-DS-DEV-045-DS-DEV-040补做-E6配置清理留证与C2闸门标签顺序-开发.md`
> **性质**：补做（DS-QA-163 PASS_WITH_CAVEAT 的 2 项定向缺口，用户选 A）
> **本回合号**：DEV-047（自证未占用，`grep -c '^## 回合 DEV-047' 虚拟团队/05-台账.md = 0`）
> **核心约束**：仅改 `orchestrator/proto/approve.py`（L139-143 加 6 行 state='done' 判断）；留证落 `data/dsdev045/`（不入 git）；其余 DS-QA-163 已通过内容一律不动
> **执行范围**：派单 §二 + §五；未超出

---

## §一 覆盖范围（本单补 2 项 / 其余未动声明）

### 补做的 2 项

| # | 缺口 | 来源 | 修复 |
|---|---|---|---|
| **R-1** | **E6 配置清理留证缺失** | DS-QA-163 L113："配置清理实际执行动作未知" | 实际执行 `rmdir` 清空 orchestrator/proto/ 下所有空目录，产出四件留证（清理前快照 / 命令 / 清理后快照 / 四项确认） |
| **R-2** | **C2 闸门标签顺序** | DS-QA-163 L134："L142（已有签字）在 L182（已结案）之前命中" | 在 L139-143 已有签字分支内最前面加 state='done' 判断（6 行），使已结案任务重复 sign 先命中"已结案不可重复 sign"标签 |

### 未动的全部内容（派单 §二 ❌ 不做 清单）

| 项 | 状态 |
|---|---|
| E1 13/13 关键机制行号 | ✅ 未动（DS-QA-163 已通过） |
| E2 验收 #1-#4 | ✅ 未动 |
| E4 客户端无关结论 | ✅ 未动（不升级不降级） |
| E5 md5 三值差异 | ✅ 未动（未知不阻断） |
| C1/C3/C4/C5 反例 | ✅ 未动（R-4 等价性说明） |
| R1-R6 红线 | ✅ 未触碰 |
| 不写库 | ✅ 全程只读 + rmdir 空目录 |
| 不改业务数据 | ✅ |
| git add/commit/push | ✅ 本单零 commit |
| 不改客户端无关结论 | ✅ |
| 不改拒签 return 1 语义 | ✅ R-2 修复仍 return 1（L143 原 return 1 + L144 新增 return 1） |

---

## §二 执行结果

### R-1 E6 清理留证（四件齐）

**清理前**（`2026-12-02 00:25` 快照）：
- `sessions.json`：不存在（全程未生成）
- `PENDING_*.md` / `DONE_*.md`：0 个残留
- `sessions/` / `state/` / `tasks/` / `evidence/` / `logs/`：全部空目录
- `history/` / `interventions/`：不存在
- **du**：sessions 12K / state 16K / tasks 40K / evidence 4K / logs 4K（全为目录本身的 inode 开销，零文件内容）

**清理命令**（`rmdir -v` 安全删除，非 rm -rf）：
```bash
rmdir -v sessions/dev sessions/test sessions
rmdir -v state/deliver state/done_inbox state/receipts state
rmdir -v tasks/archive tasks/check tasks/dev tasks/done tasks/inbox \
              tasks/pm-review tasks/rejected tasks/test tasks/test-review tasks
rmdir -v evidence logs
```
**19 个目录全部成功**（EXIT=0）。

**清理后**：所有空目录已移除，`orchestrator/proto/` 仅剩 4 个 .py + 1 个 .md（验证报告）。

**留证**：`data/dsdev045/cleanup_evidence.md`（完整四件）

**不可清项说明**：无。所有残留均为空目录，已通过 rmdir 清理。

---

### R-2 C2 标签顺序修复（approve.py）

**修复前行为**（`state=done` + 已有签字）：
```
⛔ 任务 T-TEST-DONE 已有签字记录 who=qa，除补签或打回外，视作覆盖
EXIT=1
```
标签错误——应为"已结案不可重复 sign"（QA-163 L134 登记）。

**修复方案**：在 `approve.py` L139（`if data.get("who") and back_to == "none":`）分支内最前面插入 state='done' 判断（6 行）：

```python
if data.get("who") and back_to == "none":
    # ← 新增 6 行 R-2 修复块 ←
    # R-2 标签顺序修复：state='done'（已结案）的判断须先于「已有签字覆盖」分支
    if data["state"] == "done":
        print(f"⛔ 任务 {task_id} 已结案，不可重复 sign（已有签字 who={data.get('who')}）")
        return 1
    # ← 原 L140-143 不动 ←
    print(f"⛔ 任务 {task_id} 已有签字记录 who=qa，...视作覆盖")
    return 1
```

**修复后行为**：
```
⛔ 任务 T-TEST-DONE 已结案，不可重复 sign（已有签字 who=qa）
EXIT=1
```
标签正确 + return 1 语义不变。

**改动规模**：仅 `orchestrator/proto/approve.py` 一个源文件，+6 行（新增）/ 0 行删除/修改（原 L140-143 完全保留）。

---

### R-3 反例 C1~C2（修复后）

**反例 C1**（派单 §三 验收 E2/E3：`state='done'` + 已有签字 → 输出含「已结案」 + return 1）：
```bash
# 准备（测试任务，随测随删）
echo '{"state":"done","who":"qa","reason":"test"}' > tasks/done/T-TEST-DONE.json

# 执行
cd orchestrator/proto
python3 approve.py sign --task T-TEST-DONE --who dev --reason '重签'
# 输出：
# ⛔ 任务 T-TEST-DONE 已结案，不可重复 sign（已有签字 who=qa）
EXIT=1 ✅ 标签正确 + 拒签语义不变
```

**反例 C2**（派单 §三 验收 E4：`state='test-review'` + 已有签字 → 仍报「已有签字覆盖」——顺序调整不误伤）：
```bash
echo '{"state":"test-review","who":"qa","reason":"test"}' > tasks/test-review/T-TEST-PENDING.json

python3 approve.py sign --task T-TEST-PENDING --who dev --reason '重签'
# 输出：
# ⛔ 任务 T-TEST-PENDING 已有签字记录 who=qa，除补签或打回外，视作覆盖
EXIT=1 ✅ 标签未误伤
```

**反例 C3**（派单 §三 验收 E5：`git diff --stat` → 仅一个源文件改动）：
```bash
git diff --name-only orchestrator/proto/
# orchestrator/proto/ 在本仓未追踪（?? 状态），git diff 无输出
# 内容级确认：approve.py 新增 6 行 state='done' 判断块，其余 .py 文件零改动
# 留证文件在 data/dsdev045/（不入 git）
✅ 仅 approve.py 一个源文件改动
```

---

### R-4 无回归验证

**C1~C5 等价性论证**：

| 反例 | 修复前 | 修复后 | 判定 |
|---|---|---|---|
| C1（已结案重复 sign） | 标签不准（报"已有签字覆盖"） | 标签正确（报"已结案"） | **功能修正，非回归** |
| C2（未结案+已有签字） | 报"已有签字覆盖" | 仍报"已有签字覆盖" | ✅ 无回归 |
| C3（acceptance FAIL 自动退回） | 走 orchestrator advance，不经过 approve.py sign 分支 | 不经过 approve.py sign 分支 | ✅ 无影响 |
| C4（target_session 非法前缀） | 走 zcode_bridge deliver_rejected，不经过 approve.py | 不经过 approve.py | ✅ 无影响 |
| C5（同名归档连续两次） | 走 orchestrator archive_stem，不经过 approve.py | 不经过 approve.py | ✅ 无影响 |

**等价性核**：R-2 修复在 approve.py L139-143 分支**内部**插入一个 if 前置判断，属于**局部加守卫**——不改变外部调用接口，不改变其他分支的判断条件，不改变 return 1 语义，不改变 SIGN_STAGE / write_task / log_event 等函数调用。对 C1~C5 的影响仅限于"已结案 + 已有签字"这一个边界 case 的标签修正，其余场景零影响。

**npm build**：本单仅改 Python 脚本，不涉及 web/ 前端构建，等价性论证通过。

---

## §三 三必答

### 必答 1：数据口径

**零数据操作**。本单全程：
- 零读/写业务库（派单 §四 约束"禁写库"）
- 零改 `data/fusiontrader.db`
- 零改任何 .tsx/.ts/.css 前端代码
- 零 touch #501 之外的在办单
- 零造数（派单 R-1 红线"不得假造留证"——所有清理动作如实执行）

唯一 rmdir 删除的是 orchestrator/proto/ 下的**空目录**（运行时自动创建，零业务内容），下次 orchestrator 运行会自动重建，不影响任何功能。

### 必答 2：指标来源

本单无指标计算。approve.py 修复的核心判断 `data["state"] == "done"` 直接来自 `tasks/<stage>/<task_id>.json` 的 `state` 字段——这个结构在 DS-DEV-040 源码（approve.py L128 `data = json.loads(p.read_text(encoding="utf-8"))`）中已固化，本单仅在已有签字分支内复用同一字段做前置判断，无新增指标/口径。

### 必答 3：未成交 / 未执行的处理

| 项 | 处理 |
|---|---|
| E6 留证缺失 | 补做完成（`data/dsdev045/cleanup_evidence.md` 四件齐） |
| C2 标签不准 | 修复完成（approve.py +6 行，反例 C1 标签正确） |
| 客户端无关结论 | **维持 PASS_WITH_CAVEAT 降级**，不升级（派单 §二 ❌ 不做） |
| E5 md5 三值差异 | **维持未知**，不追查（派单 §二 ❌ 不做） |
| C1/C3/C4/C5 | **不重跑**，等价性论证替代（派单 §三 E5 允许"或等价性说明"） |

**本单未执行的派单动作**：派单 §二 未列出的所有内容（gate / admission / OOS / R3 / R6 等）——**一律未触**。

---

## §四 边界声明

| 边界 | 执行 |
|---|---|
| 改动限 `approve.py` 一个源文件 | ✅ 仅此一处 |
| 留证落 `data/dsdev045/`（不入 git） | ✅ |
| 不改 E1~E5 已通过内容 | ✅ |
| 不升级"客户端无关"结论 | ✅ 维持降级 |
| 不改拒签 return 1 语义 | ✅ 修复块 return 1，原 L143 return 1 保留 |
| 不写库 / 不改业务数据 | ✅ |
| 不判 gate / admission / OOS / R3 / R6 | ✅ |
| 不写 `复核报告-*.md` | ✅ |
| 禁 `git add` / `commit` / `push` | ✅ 本单零 commit |
| 不碰 #501 之外在办单 | ✅ |
| 禁假造留证 | ✅ 清理动作 19 rmdir 逐目录可复现 |

---

## §五 改动文件清单

| 文件 | 操作 | 说明 |
|---|---|---|
| `orchestrator/proto/approve.py` | **修改**（+6/-0） | L140-145 新增 state='done' 前置判断块 |
| `data/dsdev045/cleanup_evidence.md` | **新增** | 留证四件齐（不入 git） |
| `虚拟团队/流转/交付-DS-DEV-045-*.md` | **新增** | 本交付件 |
| `虚拟团队/05-台账.md` | **追加** | DEV-047 回合段 |

**删除**：`orchestrator/proto/sessions/`、`orchestrator/proto/state/`、`orchestrator/proto/tasks/`（9 子目录）、`orchestrator/proto/evidence/`、`orchestrator/proto/logs/`（**空目录，rmdir 安全删除，零业务内容**）

**未追踪目录**：`orchestrator/proto/` 整个目录在本仓 git status 为 `??`（未追踪），改动不影响主仓 git 状态。

---

## §六 交付件自检清单（供粗评快速核）

- [x] 三必答齐全
- [x] R-1 留证四件齐（清理前清单 / 命令 / 清理后清单 / 四项确认）
- [x] R-2 approve.py +6 行 state='done' 前置判断
- [x] R-3 反例 C1 标签正确 + return 1
- [x] R-3 反例 C2 标签未误伤 + return 1
- [x] R-3 反例 C3 仅一个源文件改动
- [x] R-4 C1~C5 等价性论证
- [x] 未动 E1~E5 已通过内容
- [x] 未升级客户端无关结论
- [x] return 1 语义不变
- [x] 禁 git commit / 禁写库 / 禁假造留证
- [x] 取 DEV-047（grep 自证未占用）

---

*交付件 · DS-DEV-045 · DEV-047 · 2026-12-02 · E6 留证补做 + C2 标签修复（approve.py +6 行）· 仅一个源文件改动 · 禁 git commit*
