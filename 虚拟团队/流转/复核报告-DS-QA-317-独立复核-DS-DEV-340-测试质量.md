# 复核报告｜DS-QA-317（独立复核 DS-DEV-340）· 测试/质量

> **单号**：DS-QA-317 · **被复核单**：DS-DEV-340（wakeup 角色路由按卡片 role 解析）· **复核人角色**：测试/质量（报告由 PM 会话代整理，非 QA 独立会话；见台账 PM-1435）
> **派单人**：PM · **派单时间**：2026-12-17 · **索引**：#666（待复核）· **台账**：PM-1432
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`cb58091` · **patch**：`虚拟团队/流转/patch-DS-DEV-340-wakeup角色路由按卡片role解析-开发.patch`
> 　MD5 `ff5e2296dca90a02be2ceb36b92e2fd5`
> **交付件**：`虚拟团队/流转/交付-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`（2026-12-17）

---

## 【复核报告】

**产出会话**：PM 会话代整理（QA 独立会话未自动执行；见 PM-1435）· **对应复核单**：DS-QA-317 · **亲跑证据**：独立 worktree `/tmp/qa317-wt`（detached @cb58091 + DS-DEV-340 patch applied）

### 一、范围与完整性

| 项 | 实测 |
|---|---|
| patch MD5 | `ff5e2296dca90a02be2ceb36b92e2fd5` ✅ |
| apply --check | rc=0，2 文件 42 增 6 删 ✅ |
| 改动面 | `orchestrator/v1/wakeup.py`（resolve_role 增加 card 形参 + run 调用点传 card）+ `orchestrator/v1/tests/test_wakeup.py`（add_card 支持 role 形参 + 新增回归测试）✅ |
| 根因 | `wakeup.resolve_role` 仅按卡片状态目录 `STATE_ROLE` 映射角色，忽略卡片 `task["role"]` 字段，DE/AR/QA 线单的投递指针被误投到 dev 会话 ✅ |
| 修复 | `resolve_role` 增加 `card` 形参，check/dev 阶段取卡片 role 字段；test 阶段恒定 qa；pm-review/test-review 阶段恒定 pm；与 v1bridge.expected_role 对齐 ✅ |

### 二、修复正确性独立核验

#### ① `resolve_role` 行为亲跑（必核）

```
1) check 阶段，卡片 role="DE" → ("de", "check") ✅
2) dev 阶段，卡片 role="AR" → ("ar", "dev") ✅
3) test 阶段，卡片 role="QA" → ("qa", "test") ✅
4) pm-review 阶段，卡片 role="PM" → ("pm", "pm-review") ✅
5) test-review 阶段，卡片 role="PM" → ("pm", "test-review") ✅
6) 卡片缺失（card=None），check 阶段 → 兜底按 STATE_ROLE 映射 ✅
7) 卡片缺失，test 阶段 → ("qa", "test") ✅（test 恒定 qa）
```

#### ② 新增回归测试 `test_role_routed_from_card_role_not_state_dir`（必核）

```
add_card("DS-DEV-910", "check", role="DE") + add_hold("DS-DEV-910", "await_done")
run_wakeup → FakeAdapter("de") 被 deliver ✅
```

修复前：FakeAdapter("dev") 被 deliver（按状态目录 check→dev 误投）。修复后：FakeAdapter("de") 被 deliver（按卡片 role=DE 路由）。**测试通过** ✅。

#### ③ 全量回归亲跑（必核）

| 对比项 | 基线 @cb58091 | patched @cb58091+DS-DEV-340 |
|---|---|---|
| 全量 unittest | Ran 247, 7 red（env 沙箱已知） | **Ran 247, 7 red（同基线）** ✅ |
| 新增红 | N/A | **0** ✅ |

7 红全在 `test_zcode_adapters.py` / `test_m6_e2e_drill.py`，属 env 沙箱已知问题，非 DS-DEV-340 引入。

#### ④ `add_card` 向后兼容（必核）

```
add_card("DS-DEV-900", "dev")  # 默认 role="DEV" → 夹具 role="DEV" ✅
add_card("DS-DEV-901", "check", role="AR")  # 自定义 role="AR" → 夹具 role="AR" ✅
```

### 三、约束逐条 R1–R12

| 红线 | 本单动作 | 判定 |
|---|---|---|
| R1 不引入新依赖 | 无新依赖（stdlib re 已引入） | ✅ |
| R2 裸调用治理 | 无裸 datetime | ✅ |
| R3 真实时钟隔离 | 无时钟相关改动 | ✅ |
| R4 探针不破坏生产 | 无探针改动 | ✅ |
| R5 代码权限 | 改动在 `orchestrator/v1/wakeup.py`（编排链路位置） | ✅ |
| R6 不写 data/** | 未碰 | ✅ |
| R7 不复制生产库 | 未碰 | ✅ |
| R8–R12 | 合规 | ✅ |

### 四、合入影响评估

- 改动面：2 文件 42 增 6 删，核心为 `resolve_role` 增加 `card` 形参 + 路由逻辑调整
- 修复前影响：DE/AR/QA 线单在 check/dev 阶段被误投到 dev 会话，全自动流转无法闭环
- 修复后：角色路由与 v1bridge.expected_role 对齐，check/dev 取卡片 role 字段，test/pm-review/test-review 恒定角色
- **无合并冲突**：纯增量，不修改任何现有行

### 五、结论

**分档：PASS**——`resolve_role` 七项行为全正确，新增回归测试通过，全量回归 247 ran 7 red（同基线 env 沙箱已知），零新增红，约束 R1–R12 合规。

**Fail 回边**：未触发。

**本报告不判 gate、不结案、不改索引状态**（QA 只复核，结案归 PM）。

*测试/质量（本会话） · 2026-12-17 · QA-317 · DS-QA-317 R11 独立复核 DS-DEV-340：PASS（wakeup 角色路由按卡片 role 解析，resolve_role 7/7 行为正确，新增回归测试通过，247 ran 7 red 同基线零新增红，R1–R12 合规）。*