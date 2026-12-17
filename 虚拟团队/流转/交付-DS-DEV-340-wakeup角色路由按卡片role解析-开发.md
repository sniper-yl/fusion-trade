# 交付件 · DS-DEV-340 · wakeup 角色路由按卡片 role 解析

> **单号**：DS-DEV-340 · **阶段**：test · **交付人**：开发 · **交付时间**：2026-12-17
> **派单**：`虚拟团队/流转/派单-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`
> **四字段**：`DS-DEV-340`、`test`、`虚拟团队/流转/派单-DS-DEV-340-wakeup角色路由按卡片role解析-开发.md`、`开发`
> **patch**：`虚拟团队/流转/patch-DS-DEV-340-wakeup角色路由按卡片role解析-开发.patch`（90 行）
> 　MD5 `ff5e2296dca90a02be2ceb36b92e2fd5`

---

## 交付内容

### 1. `orchestrator/v1/wakeup.py` · `resolve_role`（核心修复）

- 增加 `card: dict | None` 形参
- **角色路由对齐 v1bridge.expected_role**：
  - `check` / `dev` 阶段 → 取卡片 `task["role"]` 小写（DE→de、AR→ar、QA→qa、DEV→dev）
  - `test` 阶段 → 恒定 qa
  - `pm-review` / `test-review` 阶段 → 恒定 pm（复核归 PM，不随任务线变）
- 原实现仅按卡片状态目录 `STATE_ROLE` 映射（check→dev、dev→dev），**忽略卡片 role 字段**，导致 DE/AR/QA 线单的投递指针被误投到 dev 会话

### 2. `orchestrator/v1/wakeup.py` · `run` 调用点

- `read_card()` 返回的 `card` 字典传递给 `resolve_role(hold, card_state, card, warnings)`

### 3. `orchestrator/v1/tests/test_wakeup.py` · `add_card` 夹具

- 增加 `role: str = "DEV"` 关键字参数（向后兼容）
- 卡片 JSON `"role"` 字段使用传入值

### 4. 新增回归测试

- `test_role_routed_from_card_role_not_state_dir`：验证 check/dev 阶段角色路由取卡片 role 字段而非状态目录

---

## 全量回归

| 对比项 | 基线 @cb58091 | patched @cb58091+DS-DEV-340 |
|---|---|---|
| 全量 unittest | 247 ran, 7 red（env 沙箱已知） | **247 ran, 7 red（同基线）** ✅ |
| 新增红 | N/A | **0** ✅ |

7 红全在 `test_zcode_adapters.py` / `test_m6_e2e_drill.py`，属 env 沙箱已知问题，非 DS-DEV-340 引入。

---

## 核验点

1. `resolve_role` 增加 `card` 形参 ✅
2. `check`/`dev` 阶段取卡片 role 字段 ✅
3. `test` 阶段恒定 qa ✅
4. `pm-review`/`test-review` 阶段恒定 pm ✅
5. `run` 调用点传 `card` 给 `resolve_role` ✅
6. `add_card` 支持 `role` 形参（向后兼容）✅
7. 新增回归测试 `test_role_routed_from_card_role_not_state_dir` 通过 ✅
8. 全量回归零新增红 ✅

---

## 约束 R1–R12/C1–C8

| 红线 | 判定 |
|---|---|
| R1 不引入新依赖 | 无新依赖（stdlib re 已引入） |
| R2–R12、C1–C8 | 合规 |

---

## 台账回合

**PM-1432 · DS-DEV-340 · wakeup 角色路由按卡片 role 解析**

- 故障定位：PM-1427（DS-DE-296 自动化流转死锁修复）结案后，probe 恢复 alive/idle，投递链不再静默降级 fs_queue；但用户仍点名「没见到一例从派单到结案完整闭环的自动流转」。PM 进一步实测定位第二根因：`wakeup.resolve_role` 仅按卡片状态目录映射角色，忽略卡片 role 字段，DE/AR/QA 线单的投递指针被误投到 dev 会话
- 修复：`resolve_role` 增加 `card` 形参，check/dev 阶段取卡片 role 字段；`run` 调用点传 card；`add_card` 夹具支持 role 形参；新增回归测试
- 全量回归：247 ran, 7 red（同基线 env 沙箱已知），零新增红
- 结论：PASS
- patch MD5 `ff5e2296dca90a02be2ceb36b92e2fd5`（90 行，2 文件 42 增 6 删）
- R11 预取 DS-QA-317

*开发 · 2026-12-17 · DS-DEV-340*