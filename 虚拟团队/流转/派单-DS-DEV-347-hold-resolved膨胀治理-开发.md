# 派单：DS-DEV-347 · hold/_resolved 膨胀治理（drift 不可解重复归档 + 存量清理）· 开发

> **单号**：DS-DEV-347　**索引**：#674（新建）　**优先级**：P1（当前持续产生脏数据）
> **派发角色**：PM　**承接角色**：开发　**性质**：新派单（代码，**R11 适用**，必派独立复核）
> **R11 预取**：DS-QA-325（当前 346 复评已预占 325；347 复评预取 **DS-QA-326**）
> **上游依据**：PM-1487 治理登记 + 用户 2026-12-20 授权

---

## §一 问题定性（三源实测，非自述）

**事实 1 · 存量**：`orchestrator/v1/state/hold/_resolved/` 共 **2169** 个归档文件（13:15 至今 ~24 小时内新增约 700+），Top 4：DS-DE-296 458、DS-DEV-345 203、DS-DEV-344 174、DS-DEV-336 127。

**事实 2 · 345 活跃循环**：`state/hold/DS-DEV-345.md` 每 5 分钟被重写（`history.jsonl` 实测 11:35–12:20 连续 9 轮 `hold(index_regress)` + `hold_resolved` 成对出现）。根因链：
- 卡片 `tasks/done/DS-DEV-345.json` 状态 = `done`（`sync_from_index[结案]` 不可逆，gate 3 拒 `--back-to`）；
- 索引 #672 = **待复核**（PM-1481 R11 FAIL 更正后）；
- advance 每 tick 检测到 `done` > 待复核 = 倒退 → `write_hold`（134 行）→ 下一行 `resolve_hold`（179 行，无条件归档）→ **每轮产生 1 个新归档文件 + 1 条 `hold` + 1 条 `hold_resolved`** → 无限循环。

**事实 3 · E4 耦合**：本循环每 5 分钟写 `state/hold/DS-DEV-345.md`（重写）+ `state/hold/_resolved/DS-DEV-345_resolved_*.md`（新增）→ 正是 DS-DEV-346 返工单 §二 漏网第 4/5 项（E4 白名单必须排除 `state/hold/**` 或本循环必须停止，二者取一）。**本单与 346 返工互为前置条件**：346 修复 E4 白名单时须同步覆盖 `state/hold/**`，本单停掉循环后可解除该约束。

**事实 4 · 修复目标**（两条腿）：
1. **存量清理**：`_resolved/` 2169 文件 → 按单号合并（只保留每单号最新 1 份 + 写一份汇总清单）；`state/hold/` 当前活跃 hold 保留（不删在办单 hold）；`D:/` 空壳（0B+12K，345 测试副作用）一并清理。
2. **防复发**：`resolve_hold` 归档前检查：若同任务号在 **N 秒（建议 N=300）内**已归档过一份，则本轮**跳过归档**（只打 `hold` 事件、不再写文件）；或改为**同名文件原地覆盖 + mtime 更新**（不新建时间戳文件）。两条路线任一可，dev 选并在交付件说明。

## §二 修复内容（范围边界）

改动限于 `orchestrator/v1/orchestrator.py`（`resolve_hold` / `write_hold` 函数 + `advance()` 调用点），**不改**：
- 三读机制（`three_read.py`）；
- advance 状态机流转逻辑（`STAGE_ROLES` / `NEXT_AFTER_DONE_RECEIPT` / `STATE_ORDER`）；
- E4 白名单（那是 346 返工范围）；
- `wakeup.py` / `safeio.py` / `writeback.py` / 345/346 现场 / 纲领 / 索引 / 流水 / 台账正文 / `data/`。

**硬约束**：
- 归档去重不得掩盖 hold 事件本身（`log_event("hold")` 仍须每 tick 记录，只是不产生新文件）；
- 存量清理脚本须**幂等**（重跑不重复合并、不删除在办单 hold）；
- 清理后须保留一份 `state/hold/_resolved/CLEANUP_SUMMARY_2026-12-20.md` 记录每单号清理前后数量。

## §三 验收判据（逐项给命令 + 实测）

| 项 | 判据 |
|---|---|
| B1 防复发（345 循环停止） | 修复后 `state/hold/_resolved/` 文件总数**不再随 tick 增长**；连续观察 **≥2 个 cron tick（≥10 分钟）** 后文件数不变；`history.jsonl` 里 345 的 `hold(index_regress)` 事件仍每 tick 出现（证明 hold 检测本身没被削弱），但 `hold_resolved` 不再产生新归档文件 |
| B2 存量清理完成 | `state/hold/_resolved/` 文件数从 2169 降至**每单号 ≤1 份**（约 20–30 个文件，以实际单号种类为准）；`CLEANUP_SUMMARY` 落盘且数字可对账 |
| B3 幂等性 | 清理脚本重跑一次 → 文件数不变、无报错 |
| B4 不削弱 hold 检测 | 构造一个真实的 index 倒退场景（如临时把某在办单索引改回上一态）→ `write_hold` 仍被触发、`state/hold/<tid>.md` 仍生成（证明只修归档去重，未修 hold 本身） |
| B5 边界零改动 | `git diff --stat` 仅 `orchestrator.py` + 清理脚本（如独立文件）；`git apply --check` 干净基线正向 / 已应用反向均 rc=0；`--keep`/E4/E8 语义不变（跑一遍 `test_m6_e2e_drill` + `test_m6_346` 全绿） |
| B6 全量 pytest | `env -i PATH=/usr/bin:/bin HOME=$HOME PYTHONPATH=orchestrator/v1 .venv/bin/python -m pytest orchestrator/v1/tests -q` → 0 失败（**串跑 ≥3 轮**，含 1 轮横跨 cron tick） |
| B7 D:/ 清理 | `D:/` 目录（`D:/文档/WorkBuddy/FusionTrader/data/*.db`，0B+12K）删除；`git status` 不再出现 `?? D:/` |

## §四 执行约束

- 只改 `orchestrator/v1/orchestrator.py` + 可选新增 `scripts/hold_cleanup_347.py`（幂等清理脚本）+ `orchestrator/v1/tests/test_hold_cleanup_347.py`（B1/B4/B5 回归测试）；
- 禁 `git add .` / `-A`；代码入库待粗评成立 + R11 PASS 后由 PM 执行；
- 执行范围以本派单为限，超出即停手报 PM；
- 存量清理操作前**先备份 `_resolved/` 现状清单**（`ls > /tmp/hold_resolved_before.txt`）到 `/tmp`，结案同批删除（硬规矩 3）。

## §五 五要素提示词（05 §一 场景 B）

```
📌 提示词（给 开发，DS-DEV-347）：
① 身份：你是 FusionTrader 的开发
② 背景：state/hold/_resolved/ 已膨胀至 2169 文件（24h 内），根因 = 345 卡片 done 不可逆 + 索引 #672 停在待复核 → advance 每 5min 一轮 write_hold→resolve_hold→归档新文件，无限循环；同时该循环是 346 返工 E4 漏网第 4/5 项的来源
③ 任务：按派单 §二 修 resolve_hold（同名覆盖 或 300s 内去重二选一）+ 写幂等清理脚本合并 _resolved/ 存量 + 清 D:/ 空壳；产出 交付件 + patch + 台账回合
④ 边界：只改 orchestrator.py + 新增 scripts/hold_cleanup_347.py + test_hold_cleanup_347.py；不动 three_read/advance 状态机/E4 白名单（346 范围）/345 现场/纲领/索引/流水/data；禁 git add . / -A；hold 事件本身仍须记录（只去重归档文件，不削弱检测）
⑤ 产出：交付件 + patch 落 虚拟团队/流转/、台账追加一回合、DONE 回执落 orchestrator/v1/sessions/dev/；不写索引状态、不判 gate、不代签 R11（复评预取 DS-QA-326）
```

---
**派单状态**：DS-DEV-347 · 承接角色=开发 · 提示词已附 · 索引 #674 新建「已派发」· R11 预取 DS-QA-326（待粗评成立后派发）。
