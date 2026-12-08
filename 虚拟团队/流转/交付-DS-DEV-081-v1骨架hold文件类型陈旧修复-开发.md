# 交付：DS-DEV-081 · v1 骨架 hold 文件类型陈旧修复（write_hold 态变不刷新）

> **产出会话**：开发（真独立执行会话）
> **派单**：`虚拟团队/流转/派单-DS-DEV-081-v1骨架hold文件类型陈旧修复-开发.md`（索引 #597 · 台账 PM-1148 立单 · 2026-12-08）
> **状态**：**交付完成，待 PM 受理 + R11**（R11 预取 DS-QA-243）
> **优先级执行说明**：按 PM 交接序「079 返工先收敛」执行——079 返工已于本单开工前完成并重落 DONE，两单未并发同文件。
> **授权范围**：`orchestrator/v1/orchestrator.py`（write_hold + 必要辅助）+ `orchestrator/v1/tests/`（新增单测）；**未改** state_map.py / justified_exceptions.json / 台账 / 索引 / 流水 / advance HOLD 判定 / 退出码 / 三读前置门

---

## 首屏 · 结论先行

1. **修法**：`write_hold(idempotent=True)` 文件已存在时先读出现存件类型（新增 `_hold_kind` 辅助）——**同型** → 维持 `return None` 幂等（不逐轮刷档，mtime 安静）；**异型** → 落入既有 rename 留档路径（旧件入 `state/hold/_resolved/`）后写新件。幂等初衷保留，只修「类型变了不刷新」。
2. **非幂等/解除路径零改动**：`idempotent=False` 与 `resolve_hold` 行为原样（有单测锁）。
3. **J1 ☑**：drift → await_done 后头部类型 = `await_done`，旧 drift 件在 `_resolved/` 留档。
4. **J2 ☑**：同 kind 连写两次 mtime 不变、`_resolved/` 零新增；10 轮同型仍单文件零留档。
5. **J3 ☑**：沙箱全量 **102 测 OK**（081 新 7 + 既有 95）；沙箱 `advance` 判定与退出码不变（`EXIT=3`，`HOLD 5 张: DS-AR-071,DS-DEV-079,DS-DE-256,DS-DE-270,DS-DE-271`——当前实盘 HOLD 清单，判定逻辑零触碰）。
6. **J4 ☑（红→绿双向）**：HEAD（修复前）副本跑 J1 场景用例必翻红——`'drift' != 'await_done'`（陈旧类型残留复现，`Ran 7 … FAILED (failures=2, errors=1)`）；修复版 `Ran 7 … OK`。
7. **J5 ☑**：本单增量 diff 仅 `orchestrator.py`（`_hold_kind` + idempotent 分支，`+15/−1`）+ 新增 `tests/test_hold_refresh_081.py`；state_map/justified/权威三件零写入；未 commit/push。

---

## 【交付】

- **任务对应**：DS-DEV-081 v1 骨架 hold 文件类型陈旧修复（P2，索引 #597）
- **改了什么**（081 增量，与 081 开工前快照逐行 diff：`data/dsdev081/081_only_orchestrator.diff`）：
  - `orchestrator/v1/orchestrator.py`（081 增量 `+15 / −1`）
    - 新增 `_hold_kind(p)`：读 hold 件头部 `- 时间：…｜类型：{kind}` 的类型；读不出（缺行/损坏/不存在）返回 `None`（=视为类型不同，照样刷新留档）。
    - `write_hold` idempotent 分支：`return None` 前加 `if _hold_kind(p) == kind` 比对——同型才幂等跳过；异型落入既有 rename 留档 + 重写路径（留档命名 `{tid}_{ts()}.md` 沿用现状）。
  - `orchestrator/v1/tests/test_hold_refresh_081.py`（新增，7 测）
    - J1 3 测：异型刷新+旧件留档 / 无类型头旧件照样刷新 / `idempotent=False` 旧行为不变。
    - J2 2 测：同型两次 mtime 不变零留档 / 10 轮同型仍单文件。
    - J3 边界 2 测：`resolve_hold` 语义不变 / `_hold_kind` 辅助。
    - 全程 tempfile 沙箱 + mock.patch（`safeio.V1_ROOT`、`orchestrator.{V1_ROOT,HOLD}`），禁触实盘 `state/hold/`。
- **怎么验收**：
  - `/tmp` 沙箱内 `python3 -m unittest -v tests.test_hold_refresh_081`（7）+ 全量 `python3 -m unittest test_state_map test_sign_gate test_done_guard tests.test_080_isolation_guard tests.test_three_read_077 tests.test_three_read_078 tests.test_accept_routing_079 tests.test_hold_refresh_081`（102）
  - J4 红：`git show HEAD:orchestrator/v1/orchestrator.py` 覆盖进沙箱副本重跑 → J1 用例必红
  - 取证：`data/dsdev081/`（`j4_negative_head.log`、`tests_081.log`、`j3_advance.log`、`j3_advance_exit.log`、`j5_scope.log`、`081_only_orchestrator.diff`）
- **自查结果**：§三 J1~J5 全 ☑。
- **数据口径声明**：本轮**未动任何数据口径/写库/清洗/填充**；仅骨架 hold 显示层刷新逻辑。
- **指标来源声明**：本轮**未动指标计算**；无 `indicators/` 双写。
- **未成交/未执行记录**：N/A（骨架显示层，无回测/信号）。
- **遗留/风险**：`orchestrator.py` 工作区 diff 仍含 DS-DEV-077/079 在途未提交改动（PM 未提交）；本单增量已用开工前快照逐行 diff 分离（`081_only_orchestrator.diff`）。实盘 `state/hold/` 现存陈旧件（如 DS-DE-256 等标 `drift` 而实为其他等待原因）由修复后首次 advance 自然刷新，无需批量处理。

---

## 一、改法（为什么这样切）

- **只动幂等分支的「跳过条件」**：原缺陷是 `idempotent and p.exists()` 即跳过、不看类型。修法不是废除幂等（那会制造派单 §零 明令保留的 mtime 噪声），而是把跳过条件收紧为「存在**且同型**」。
- **类型来源 = 现存件自身头部**：类型就写在 `- 时间：…｜类型：{kind}` 行，读它比对即可，不引入新状态存储。读不出（历史件/损坏件）→ 返回 `None` → 保守判为「类型不同」刷新一次并留档——宁刷新不误陈旧。
- **异型走既有留档路径**：rename 入 `_resolved/` 的机制原样复用（DS-DEV-052 留档约定），不新增归档格式。
- **advance/HOLD 判定/退出码/三读前置门零触碰**：diff 仅 write_hold 及其辅助，`git diff` 面即证（J5）。

---

## 二、§三-A 实测（原样输出）

### J4 红——HEAD（修复前）必翻红（`data/dsdev081/j4_negative_head.log`）

```
FAIL: test_type_change_refreshes_and_archives_old
AssertionError: 'drift' != 'await_done'      ← 陈旧类型残留复现（PM 立单实证同款）
FAIL: test_type_change_from_unparseable_old_file_refreshes
AttributeError: module 'orchestrator' has no attribute '_hold_kind'
Ran 7 tests ... FAILED (failures=2, errors=1)
```

### J4 绿 + J3——修复版（`data/dsdev081/tests_081.log`，/tmp 沙箱）

```
$ python3 -m unittest -v tests.test_hold_refresh_081
Ran 7 tests  OK
$ 全量回归（080/077/078/079/081 + sign_gate/state_map/done_guard/隔离护栏）
Ran 102 tests  OK
```

### J3——advance 判定与退出码不变（`data/dsdev081/j3_advance_exit.log`，/tmp 沙箱副本）

```
$ python3 orchestrator.py advance
EXIT=3
HOLD 5 张: DS-AR-071,DS-DEV-079,DS-DE-256,DS-DE-270,DS-DE-271
```

> 与修复前 advance 输出一致（本单零触碰 advance 路径）；沙箱副本执行，实盘 `tasks/`、`state/hold/` 零改动（实盘 hold 目录的 M 为 PM 并发回合产物，见 `j5_scope.log` 说明）。

---

## 三、§三-B 反例自证

| # | 反例 | 实测 | 结果 |
|---|---|---|---|
| 1 | 废除幂等（每次重写） | J2 两测锁死：同型两次 mtime 不变、10 轮零留档 | ☑ 不通过 |
| 2 | 类型比对改用文件名/mtime 之类代理 | 类型只认现存件头部 `｜类型：` 行（唯一权威书写点）；`_hold_kind` 单测锁行为 | ☑ 不通过 |
| 3 | 顺手改 advance HOLD 判定/退出码 | `081_only_orchestrator.diff` 仅 `_hold_kind`+write_hold 两处；advance 未动（J3 实测输出与退出码不变） | ☑ 不通过 |
| 4 | 批量刷新实盘存量 hold 凑观感 | 未动实盘 `state/hold/` 任何文件；存量陈旧件由修复后 advance 自然刷新 | ☑ 不通过 |
| 5 | 修复前不可抓红（单向验证） | J4：HEAD 副本 J1 场景必红（`'drift' != 'await_done'`），红→绿双向闭环 | ☑ 不通过 |

---

## 四、边界与留痕

- **白名单改动**：`orchestrator/v1/orchestrator.py`（081 增量 `+15/−1`）、`orchestrator/v1/tests/test_hold_refresh_081.py`（新增）。
- **禁碰件零改动**：`state_map.py`、`config/justified_exceptions.json` 零输出；`05-台账.md`/`00-任务闭环索引.md`/`01-任务变更流水.md` 本单零写入（其工作区 M 为 PM 并发回合产物）。
- **实盘零触碰**：全部测试与 advance 实测在 `/tmp/dsdev081_sb` 沙箱（副本 + `虚拟团队/` 软链）执行；遵守「DS-DEV-080 未过 R11 前不在仓库内跑 v1 单测」红线。
- **未 commit/push**：提交权归 PM 结案。

---

*开发 · 2026-12-08 · DS-DEV-081 · hold 文件类型陈旧修复*