# 派单：DS-QA-322 · DS-DEV-344 三读回退棘轮主语排除修复 · R11 独立复核

> **单号**：DS-QA-322　**复核对象**：DS-DEV-344（索引 #671，状态「执行中」→ 本单派发后写回「待复核」）
> **派发角色**：PM（台账 PM-1476）　**承接角色**：测试/质量　**性质**：R11 独立复核（必派，粗评成立已签）
> **骨架卡**：`DS-DEV-344` 已转 `test`（`sign --step r11` 已执行，state/todo/R11_DS-DEV-344.md 已登记）；等 QA 报告 + test 段 DONE。
> **独立性要求（R11）**：本报告须由**独立会话**产出，不采信开发/PM 自述；所有数字/结论均须复核方**独立重跑或构造探针**，附可复跑证据。

---

## §一 复核对象与基线

| 项 | 值 |
|---|---|
| 代码 | `orchestrator/v1/three_read.py`（工作区 md5 `bc256f56202e697ec4482582a53ecc1b`，+121/−5 vs HEAD） |
| 测试 | `orchestrator/v1/tests/test_three_read_344.py`（15 例，工作区） |
| patch | `虚拟团队/流转/patch-DS-DEV-344-三读回退棘轮主语排除修复.patch`（md5 `52979480…`） |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-344-三读回退棘轮主语排除修复-开发.md`（12387B，md5 `0ad380ad70e12313c8774420d3909275`） |
| 证据件 | `data/dsdev344/unit_after.txt`（f22e73ca…）、`pytest_after.txt`（99d416d5…）、`full_suite_after.txt`（63a4362f…） |
| 派单基线 | `f9ba9b8`（patch 正向 `--check` 基线）；返工依据 PM-1470/1471/1473 |

## §二 复核判据（逐项独立重跑，给 Evidence Matrix）

1. **patch==工作区**：`git apply --reverse --check` 在工作区 rc=0；在 `f9ba9b8` 副本正向 `--check` rc=0。
2. **标准 pytest 全量**：`PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → 收集零 error、全量 passed、0 失败（PM 实测 360 passed / 14 subtests，须独立复跑）。
3. **真实台账三形态**（禁只跑合成夹具）：
   - A2：`DS-DEV-086` 回合 PM-1183（「R11 独立复核收取后**回退执行中**返工」）→ `rollback=True`（本单真回退重置，复合词误判不得吞）；
   - B6：`DS-DEV-344` 标题括号「派单：**不是回退**，是新建」及 PM-1470/1471 打回注记「PM打回-回到执行中」→ 派单回合 `rollback=False`、打回注记 `rollback=True`；
   - A1：`SL-AR-031` 证据级=5 且 SL-330 回合 `rollback=False`（他单回退不重置）。
4. **回归四项**：test_three_read_344.py 15 例全过；棘轮不倒退（峰值保留、末判取序）。
5. **交付件 MD5 核**：登记值 vs 实件实测（三方：交付件/台账 DEV-093/工作区文件）。
6. **越界核**：本单 diff 只触及 `three_read.py` + 新测试文件，未动 `writeback.py`/`orchestrator.py`/`render_state_views.py`（345 现场）/索引/流水/纲领/data。
7. **红线核（R1–R12 + R11.1，04-红线唯一源）**：无 `git add .`、无生产库复制、无分钟库全表扫痕迹；本单为纯代码+测试。

## §三 产出与落点

- 复核报告：`虚拟团队/流转/复核报告-DS-QA-322-独立复核-DS-DEV-344-测试质量.md`（开头独立性声明 + Evidence Matrix + 结论 PASS / FAIL / PASS_WITH_CAVEAT）。
- 台账回合：顺延 QA 编号（当前水位查台账尾部，预计 QA-259+，以实际为准）。
- 骨架回执：`orchestrator/v1/sessions/test/DONE_DS-DEV-344.md`（mtime 晚于 test 段 PENDING 登记）。
- FAIL → 回边表「QA打回-回到执行中」；PASS → PM 结案评审。

## §四 执行约束

不修代码（发现缺陷写进报告 FAIL/附注）；不改索引/流水/纲领；不碰 DS-DEV-345 现场与 `state/history.jsonl`（只读）；禁 `git add .`/`-A`；工作区=仓库根。

---

## §五 五要素提示词

```
📌 提示词（给 测试质量，DS-QA-322）：
① 身份：你是 FusionTrader 的 测试/质量
② 文件：虚拟团队/流转/派单-DS-QA-322-DS-DEV-344-三读回退棘轮修复-R11独立复核-测试质量.md
③ 性质：独立复核（R11）
④ 必读：AGENTS.md、纲领/00-术语表.md、纲领/01-状态与流程定义.md、纲领/04-红线与约束.md、纲领/05-公共条款.md §一/§四、纲领/06-协议格式.md §5、虚拟团队/agents/测试质量.md、索引 #671 行、台账 PM-1470/1473/1476 + DEV-093、交付件+patch+返工单-344
⑤ 交付：
   ⑤-1 工作区/分支/commit（基线）：PM 主仓工作区就地只读复核 · branch=master · 当前 HEAD（签批前重算）；工作区含 344 待复核代码与 345 返工现场，均只读
   ⑤-2 PM 主仓落点：虚拟团队/流转/复核报告-DS-QA-322-独立复核-DS-DEV-344-测试质量.md + 台账 QA 回合（顺延取号）
   ⑤-3 patch 路径 + MD5：不产 patch（纯复核）；须核 §二.1 patch==工作区 实测
   ⑤-4 「未导出到 PM 可读落点 = 未交付给 PM」
   ⑤-5 报告开头独立性声明；§二 判据 1–7 逐项独立重跑，Evidence Matrix 给命令+实测输出；结论 PASS/FAIL/PASS_WITH_CAVEAT 三选一
   ⑤-6 test 段 DONE 回执 sessions/test/DONE_DS-DEV-344.md，mtime 晚于 test 段 PENDING 登记时刻
   ⑤-7 不改代码、不改索引/流水/纲领/data/、不动 history.jsonl（只读 URI 口径）、禁 git add . / -A
注：执行范围以派单文件为限。FAIL 即停手报告，不代修。
```

---

**派单状态**：DS-QA-322 · 承接角色=测试质量 · 提示词已附 · 索引 #671 写回「待复核」（A 表 #6）· 骨架卡 `test` 等 QA 报告。