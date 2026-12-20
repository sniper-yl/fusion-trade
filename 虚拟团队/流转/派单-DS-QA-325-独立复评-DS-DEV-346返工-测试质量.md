# 派单：DS-QA-325 · DS-DEV-346 返工（E4 白名单全量·动态归类）复评 · R11 独立复核

> **单号**：DS-QA-325　**复核对象**：DS-DEV-346 返工 v4（索引 #673，状态「执行中」→ 复评通过后 PM 写「待复核」→ 结案链）
> **派发角色**：PM（台账 PM-1489）　**承接角色**：测试/质量　**性质**：R11 复评（返工后必评）
> **独立性要求（R11）**：独立会话产出，不采信 dev/PM 自述；所有数字/结论独立重跑或构造探针，附可复跑证据。
> **背景链**：首版 DS-QA-324 裁定 PASS_WITH_CAVEAT（D-1 bridge 心跳漏网）→ PM-1487 采甲打回 + 返工单（7 类漏网、三路线、B1–B7）→ dev 交付 v4 动态归类 → PM 粗评 PM-1489。

---

## §一 复核对象与基线

| 项 | 值 |
|---|---|
| 代码 | `orchestrator/v1/drill/m6_e2e_drill.py` `_external_hb` 重写（四类动态归类：目录整树/适配器 host 树/crontab 文件名模式/待转发清单特例），106 行改动 |
| 测试 | `orchestrator/v1/tests/test_m6_346.py` 14 例 / 75 subtests（B3 7 类漏网 assertTrue + B4 十条真泄漏 assertFalse） |
| patch | `虚拟团队/流转/patch-DS-DEV-346-E4白名单全量-返工-开发.patch`（MD5 `fefbc36855e1ffa178b40aec3e936a6a`） |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-346-E4白名单全量-返工-开发.md`（含 §六 并行核验补记） |
| 粗评 | `虚拟团队/流转/粗评-DS-DEV-346-返工-E4白名单全量-PM.md`（PM-1489，残存 flaky 2/28 如实登记） |
| 基线 | 派单时水位 `71c4a18`（结案签批前 PM 重算）；**注意**：工作区另含 DS-DEV-347 在途改动（`orchestrator.py`/`test_hold_cleanup_347.py`/`scripts/hold_cleanup_347.py`），**不在本单复核范围**，复核时以 patch 为界 |
| 上游 | QA-324 D-1（bridge/heartbeat 漏网）+ PM-1487 补 6 类漏网 |
| **未动** | 13 门判定/`main()` rc 聚合/E8 口径/`--keep` 语义/`test_m6_e2e_drill.py`/`wakeup.py`/`safeio.py`/`writeback.py`/345 现场/纲领/索引/流水/data |

## §二 复评判据（逐项独立重跑）

1. **B1 跨 tick 全量连跑（核心）**：`env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` **≥10 轮、总时长 ≥15 分钟、跨 ≥3 个 cron tick**。QA 可自行加严（更多轮/更高频）。PM 实测 28 轮中 2 例撞 tick FAIL（rc=1/12-13，门名被断言窗口截断；单跑 93 次全绿）——**请重点独立裁定此残存 flaky 的性质与可接受度**。
2. **B2 演练跨 tick**：真实 root `--mode explode --keep --repeat 3` ≥5 次跨 ≥2 tick，全部 rc=0/13-13。
3. **B5 门表语义不变（repeat 口径沿用 PM-1486 修正）**：`--repeat 1/2` → rc=1 且唯一 FAIL=E8、E4 PASS；`--repeat 3` → rc=0 且 13/13。不得要求 repeat=1/2 rc=0。
4. **B3/B4 防放宽**：逐例跑 + 读断言——B3 的 7 类漏网路径全放行；B4 的十条真泄漏（原 T2 五条 + receipts/sessions/虚拟团队/hold-外新目录/流转件）全拦截。**确认白名单未扩成全放行**。
5. **B6 patch 一致性**：干净 HEAD 基线正向 check + 工作区反向 check 均 rc=0；工作区 drill diff 与 patch 段逐字一致；MD5 吻合。**以 patch 为界，忽略 347 在途文件**。
6. **B7 残留**：仓内 `m6drill_explode_*` 为 0；无 `.bak`。
7. **红线核**：R1–R12 + R11.1（04-红线唯一源）；`虚拟团队/`+`sessions/`+`state/receipts/**` 未被放宽；无 `git add .`/-A 痕迹。
8. **残存 flaky 裁定（本复评专属）**：PM 粗评 §二 已定性「tick 竞争、窗口相位相关、门名不可命名」——QA 独立判断：① 接受（登记为已知限制 + 另立断言窗口修复单）；② 不接受（判 FAIL 回边再返工）。**两个结论都合法，R11 裁定为准**；若选①，须在报告给出「接受条件」（如要求后续单修 `out[-800:]` 窗口）。

## §三 产出与落点

1. 复核报告：`虚拟团队/流转/复核报告-DS-QA-325-独立复评-DS-DEV-346返工-测试质量.md`（Evidence Matrix + 总裁定 PASS / FAIL / PASS_WITH_CAVEAT）。
2. 报告落盘即交付；PM 据裁定走结案链（PASS/PWC → 结案评审；FAIL → 回边执行中）。
3. 不代判、不写索引状态、不写台账 PM 回合、不清理任何残留。

## §四 执行约束

- 只读复核；不改代码/纲领/索引/流水/台账；不碰 347 在途工作区文件（`orchestrator.py`/`test_hold_cleanup_347.py`/`scripts/hold_cleanup_347.py`）。
- 编号水位：DS-QA-325 为预取号（写在 #673 行备注）；若已被占用立即停手报 PM。
- tick 竞争复现若需长跑，可用后台轮询；证据落 `data/dsqa325/`（`data/` 不进 git）。

## §五 五要素提示词（05 §一 场景 B）

```
📌 提示词（给 测试/质量，DS-QA-325）：
① 身份：你是 FusionTrader 的测试/质量
② 背景：DS-DEV-346 返工 v4（E4 白名单动态归类）已粗评成立（PM-1489）；PM 实测 28 轮全量中 2 例撞 cron tick 失败（rc=1/12-13、门名被 out[-800:] 截断、单跑 93 次全绿）——本单为 R11 复评，独立裁定残存 flaky 性质
③ 任务：按派单 §二 判据 1–8 独立重跑（重点：判据 1 跨 tick 长跑可自行加严、判据 4 防放宽、判据 8 残存 flaky 裁定），产出 `复核报告-DS-QA-325-独立复评-DS-DEV-346返工-测试质量.md`
④ 边界：只读复核；以 patch MD5 fefbc368… 为界（忽略工作区 DS-DEV-347 在途文件）；不改代码/纲领/索引/台账；不清理残留；判据 3 沿用 PM-1486 修正 repeat 口径
⑤ 产出：复核报告落 虚拟团队/流转/；报告落盘即交付，不写索引状态/台账 PM 回合
```

---
**派单状态**：DS-QA-325 · 承接角色=测试/质量 · 提示词已附 · 索引 #673 保持「执行中」（复评通过后 PM 写「待复核」）。
