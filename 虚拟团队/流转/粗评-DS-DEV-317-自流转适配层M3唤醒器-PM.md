# 粗评：DS-DEV-317 · 自流转适配层 M3：wakeup.py 唤醒器

> **产出会话**：项目经理（PM）· 本会话
> **粗评对象**：`流转/交付-DS-DEV-317-自流转适配层M3唤醒器-开发.md` + `流转/DS-DEV-317.patch`（MD5 `cd2e67f3bdeeb66619da95958b8888ea`，37337 B）
> **PM 粗评环境**：独立 worktree `/tmp/pm317check`（`git worktree add --detach … c0b5b8d`）+ 基线对照 worktree `/tmp/pm317base`（同 commit，无 patch）
> **结论：PASS_WITH_CAVEAT**（功能门槛全过；E7 字面「显式套件全绿」受基线既有失败 + 1 项偶发干扰影响，非本单引入；C1–C3 非阻断，已登记）

---

## 一、受理检查（PM 亲跑，不采信自述）

```
$ git worktree add --detach /tmp/pm317check c0b5b8d
$ git apply --check …/DS-DEV-317.patch   → rc=0
$ git apply …/DS-DEV-317.patch           → rc=0
$ git apply --stat …/DS-DEV-317.patch
     orchestrator/v1/orchestrator.py      |  11 +-
     orchestrator/v1/tests/test_wakeup.py | 436 ++++
     orchestrator/v1/wakeup.py            | 389 ++++
     3 files changed, 835 insertions(+), 1 deletion(-)
```

patch 落地 3 文件 / +835 / -1，与交付件 §一 影响面声明**完全一致**，无第 4 个文件。

## 二、测试亲跑

```
$ cd /tmp/pm317check/orchestrator/v1
$ python3 -m unittest -v tests.test_wakeup        → Ran 21 … OK（21/21）
$ python3 -m unittest tests.test_adapters          → Ran 41 … OK（41/41，DS-DEV-316 回归）
```

**显式套件**（206 项，含本单 21 项）连跑 10 次：

```
$ for i in $(seq 1 10); do python3 -m unittest <15 模块显式套件>; done
10/10 次稳定复现唯一失败：test_state_map.TestSafeWriteGuard.test_authority_files_forbidden
```

- **基线对照**：`/tmp/pm317base`（无 patch）同套件 185 项连跑 3 次，**同一条同因失败** → **基线既有（L1），非本单引入**。
- **C1（偶发干扰）**：前 3 次全套件跑中，有 1 次额外出现 `test_min_loop_contract.TestMinLoop.test_k5_dispatched_must_move` FAIL（2/1/1），后续 10 次连跑**未再复现**；该用例**单跑 5/5 通过**、与 `test_wakeup` 组合跑 3/3 通过。判定为**测试间顺序/状态偶发干扰**，非本单功能缺陷，登记为 C1 非阻断，建议 R11 关注是否需加测试隔离。

## 三、CLI 与平台中性

```
$ python3 orchestrator.py selfcheck  → 受控六词一致；rc=0
$ python3 orchestrator.py board      → rc=0
$ grep -niE "orca|zcode|trae|workbuddy|mira|dsh|/home/|/tmp/" wakeup.py
   → rc=1（零命中，平台中性）
```

**E5 board `esc=N` 独立验证**（本会话亲测）：seed 一条 `escalations.jsonl` 记录后跑 board，目标卡片显示 `esc=1`；无升级记录的卡片不显示 `esc=` 字段 → 升级显示逻辑在真实 CLI 成立。

## 四、零越权核验

```
$ git diff c0b5b8d -- orchestrator/v1/adapters orchestrator/proto \
    orchestrator/v1/state_map.py v1bridge.py three_read.py heartbeat.py sign_gate.py safeio.py
   → 0 字节（核心六文件 + adapters + proto 零改动）
$ git diff c0b5b8d -- orchestrator/v1/orchestrator.py
   → 仅 cmd_board 内 +10/-1（只读读 escalations.jsonl、追加 esc=N 显示），在派单 ≤10 行上限内
```

- 未改 `config/agents.yaml`、`adapters/*`、纲领、台账、真实索引/流水、策略线表、`proto/`。
- 交付件三必答齐全；数据口径声明（不碰行情/因子/复权、不写库）与本会话核验一致（patch 无数据库连接、无 `data/` 访问）。

## 五、门槛逐条判定（E1–E7 / R1–R5）

| 项 | PM 亲跑核验 | 判定 |
|---|---|---|
| E1 | 21 项单测含 4 类 hold 角色解析 + 损坏跳过，全过；dev 沙箱取证 `e1_calls.json` 一致 | ✅ |
| E2 | A 一次、B 零次；`wakeup.jsonl` 字段齐全（task_id/stage/role/channel/at） | ✅ |
| E3 | `retryable=False` 换下一适配器、全失败落 `failed` 且 rc=0（单测 + 沙箱） | ✅ |
| E4 | 退避窗口（注入时钟）单测 + 沙箱：窗口内零投递、跨窗重投 | ✅ |
| E5 | board `esc=N` 本会话独立亲测成立；`escalations.jsonl` 升级记录字段齐全 | ✅ |
| E6 | drift 零投递零升级，仅 `skipped/drift` 审计（单测 + 沙箱） | ✅ |
| E7 | **功能回归全过**（21/41/41、selfcheck/board=0、核心 diff=0、平台 grep 零命中）；唯一稳定失败为基线既有，另见 C1 偶发 | ✅（带 CAVEAT） |
| R1 | 损坏/空 hold 跳过留痕、其他照常、rc=0（单测 + 沙箱） | ✅ |
| R2 | 链全失败无异常上抛、rc=0、failure 落盘 | ✅ |
| R3 | 无 tasks//hold//DONE 写路径；`test_done_guard` 12/12 复跑通过 | ✅ |
| R4 | 同窗口重复运行幂等，仅 1 次投递（单测） | ✅ |
| R5 | yaml 缺失/损坏/env 未注入均落 `fs_queue`、rc=0（单测 + 沙箱） | ✅ |

## 六、非阻断观察（登记，不阻断，建议 R11 / 后续小单跟踪）

| # | 观察 | 说明 |
|---|---|---|
| C1 | `test_k5_dispatched_must_move` 在显式套件中偶发失败（1/3 次），单跑与组合跑均过 | 测试间顺序/状态偶发干扰；10 次连跑未复现。建议 R11 评估是否需测试隔离（如 setUp/tearDown 清理 `state/`），非功能缺陷 |
| C2 | `upgrade_after_min` / `digest_sec` 已加载未消费 | 派单 §一 S5 升级原因仅 `max_wakes\|needs_attention`；两参数属设计 §4.6 汇总上报，按 PM-1351 范围裁定留待 M6 digest 单，非本单遗漏 |
| C3 | yaml 缺失时 `load_wakeup` 与 `load_chain` 各告警一次，同文重复 | 仅文案重复，不影响行为；可在后续小单去重 |

**L1 基线既有失败**：`test_authority_files_forbidden` 在无 patch 基线同败（DS-DEV-312 白名单扩展后口径脱节），本单未修、未恶化；仍挂账。

## 七、结论

**PASS_WITH_CAVEAT** —— E1–E6 + R1–R5 功能门槛全过，PM 亲跑核验通过；E7 受基线既有失败（L1）+ 1 项偶发干扰（C1）影响，非本单引入，不阻断。红线 0、约束 0、零越权。C1–C3 如实登记。

**下一步**：派 R11 独立复核（DS-QA-296，新建 QA 会话），重点独立复核 C1 偶发干扰与 E5 升级链路。**PM 粗评 ≠ R11 PASS ≠ 入库签字**。

---

*PM（本会话） · 2026-12-14 · DS-DEV-317 粗评 · PASS_WITH_CAVEAT · 基线 c0b5b8d · 独立 worktree 亲跑*
