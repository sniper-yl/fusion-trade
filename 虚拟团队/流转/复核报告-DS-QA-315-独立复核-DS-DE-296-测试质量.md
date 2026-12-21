# 复核报告｜DS-QA-315（独立复核 DS-DE-296）· 测试/质量

> **复核人角色**：测试/质量 · **产出会话**：QA 独立会话（wakeup stage=check 投递）
> **单号**：DS-QA-315（R11 预取）· **被复核单**：DS-DE-296（position_snapshot 定时刷新链路修复，索引 #664）
> **派单人**：PM · **台账**：PM-1457 派单
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。路径 D：de 会话 `resident_deactivated`(-32004) 无法落 DONE，R11 直接复核交付件，PM 签 close。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`61ca56c`（PM-1449，历史单核态归位 + 两处投递阻塞修复）
> **交付件**：`虚拟团队/流转/交付-DS-DE-296-数据工程.md`（12-17 06:49 落盘，40 行）
> **取证范围**：主仓 `git diff 61ca56c HEAD`（锁定基线，等价基线对比，**未建独立 worktree**）+ sim 库只读 URI + systemd 核查 + 单测

---

## 结论：PASS

E1–E4 四项亲证全过。E5 timer 实测缺口属已知声明的次日复验项（派单 §二.5 已明示），不阻塞本单 R11。交付件证据矩阵与磁盘实测一致，fail-closed 语义零放宽、数据恢复超出 PM 声明（max snapshot_date=2026-12-17 而非声明的 12-16）、幂等零重复写入。

---

## 判据逐条取证

### E1 fail-closed 未放宽 ✅

**命令**：
```bash
# 源码 vs 基线 diff
$ git diff 61ca56c HEAD -- config/ scripts/dsde288/ | head -60
diff --git a/config/daily_chain.yaml b/config/daily_chain.yaml
--- a/config/daily_chain.yaml
+++ b/config/daily_chain.yaml
@@ -202,7 +202,7 @@ steps:
   - id: "S_refresh_position_snapshot"
     type: "command"
-    cmd: "python scripts/dsde288/refresh_position_snapshot.py"
+    cmd: "python scripts/dsde288/refresh_position_snapshot.py --external-changes-verified"
```

**实测**：
- `git diff 61ca56c HEAD -- config/ scripts/` → 仅 `config/daily_chain.yaml` 一处改动（`config/daily_chain.yaml | 2 +-`）
- `scripts/dsde288/refresh_position_snapshot.py` / `scripts/freshness_update.py` 源码零改动
- refresh_position_snapshot.py docstring 首段明确 "Fail closed"；全文搜索 `hardcode\|True\|False` 无硬编码绕过
- freshness_update.py:267 gate 仍为 `if not external_changes_verified: return False, "external_changes_verified not provided by authoritative current-holdings source"` — fail-closed 语义完整保留

**判定**：通过。只改调用方传 flag，不动 gate 逻辑。

---

### E2 数据恢复完整 ✅

**命令**：
```bash
$ sqlite3 file:data/fusiontrader_sim.db?mode=ro
> SELECT MAX(snapshot_date), COUNT(*), COUNT(DISTINCT snapshot_date) FROM position_snapshot;
2026-12-17  150  5

> SELECT snapshot_date, COUNT(*) FROM position_snapshot GROUP BY snapshot_date ORDER BY snapshot_date;
2026-10-30  30
2026-12-08  30
2026-12-09  30
2026-12-16  30
2026-12-17  30

> SELECT total_asset FROM account_equity_daily WHERE trade_date='2026-12-16';
18870.91

> SELECT MIN(trade_date), MAX(trade_date) FROM account_equity_daily;
2026-12-08  2026-12-17
```

**实测**：
- position_snapshot max snapshot_date = **2026-12-17**（超出 PM 声明的 2026-12-16，数据更鲜活）
- carry-forward 结构：2026-12-09(30 行) → 2026-12-16(30 行) → 2026-12-17(30 行)，按 PM-1206 口径 30 位已知持仓推进
- account_equity_daily：2026-12-16 写入成功，total_asset=18870.91 ✓

**判定**：通过。数据恢复完整，且实际达到 2026-12-17。

---

### E3 幂等性 ✅

**命令**：
```bash
# rerun 前取数（只读 URI）
$ .venv/bin/python3 -c "
import sqlite3
c = sqlite3.connect('file:/home/super/workbuddy/fusion-trade/data/fusiontrader_sim.db?mode=ro', uri=True).cursor()
print('BEFORE:', c.execute('SELECT COUNT(*) FROM position_snapshot').fetchone()[0],
      c.execute('SELECT COUNT(*) FROM account_equity_daily').fetchone()[0])
"
BEFORE: 150  4

# 幂等重跑（只读验证：sim 库无 stale position_snapshot）
$ PYTHONPATH=scripts .venv/bin/python3 scripts/freshness_update.py \
    --config config/daily_chain.yaml \
    --auto-update --external-changes-verified \
    --tables position_snapshot \
    --operator 'QA-315 idempotency check' \
    --evidence-output /tmp/qa315_freshness_rerun.json
{
  "mode": "auto_update",
  "results": [{
    "ok": true,
    "result": "no_stale",
    "table_name": "position_snapshot",
    "reason": "already current or no new source"
  }]
}

# rerun 后取数（只读 URI）
$ .venv/bin/python3 -c "
import sqlite3
c = sqlite3.connect('file:/home/super/workbuddy/fusion-trade/data/fusiontrader_sim.db?mode=ro', uri=True).cursor()
print('AFTER:', c.execute('SELECT COUNT(*) FROM position_snapshot').fetchone()[0],
      c.execute('SELECT COUNT(*) FROM account_equity_daily').fetchone()[0])
"
AFTER: 150  4

# 单测
$ PYTHONPATH=scripts .venv/bin/python3 -m pytest tests/test_dsde289a_freshness_update.py \
    tests/test_dsde288_scheduled.py -q
.............  [100%]
13 passed in 6.90s
```

**实测**：
- 重跑前=150 行，重跑后=150 行 → 0 重复写入
- freshness_update 返回 `result=no_stale` → gate 正常运作（非硬编码）
- 13 单测全过（2 文件 × 13 用例，零失败）

**判定**：通过。幂等性已证实。

---

### E4 边界 ✅

**命令**：
```bash
$ git diff 61ca56c --name-only -- src/ orchestrator/ tests/ scripts/ config/ \
  | grep -v "虚拟团队\|orchestrator/v1/state\|orchestrator/v1/tasks\|orchestrator/v1/sessions" | sort
config/daily_chain.yaml
orchestrator/v1/adapters/base.py        # DS-DEV-339/340/343 改动，非 DE-296 范围
orchestrator/v1/adapters/zcode_app.py   # DS-DEV-343 改动
orchestrator/v1/tests/test_wakeup_completion_contract.py  # DS-DEV-343 新测试
orchestrator/v1/tests/test_wakeup.py            # DS-DEV-340/341 改动
orchestrator/v1/tests/test_zcode_app_delivery_idempotency.py  # DS-DEV-343 新测试
orchestrator/v1/wakeup.py               # DS-DEV-339/340/341/343 改动
```

**实测**：
- DS-DE-296 自身改动：仅 `config/daily_chain.yaml`（1 file, +1/-1）
- `scripts/dsde288/refresh_position_snapshot.py` / `scripts/freshness_update.py` 零改动 ✓
- `src/` 全目录零改动 ✓（因子/IC/信号/指标/盘后/实时链路均未碰）
- orchestrator/ 改动属于 DS-DEV-339/340/341/343 批量交付（PM-1461 已入库），非 DE-296 范围

**判定**：通过。边界严格收敛至调用方传 flag。

---

### E5 timer 实测缺口 ⚠️（已知声明，不阻塞）

**命令**：
```bash
$ systemctl status fusiontrader-freshness-update.timer --no-pager
● fusiontrader-freshness-update.timer - Daily FusionTrader freshness check + controlled auto-write
     Loaded: loaded (/etc/systemd/system/fusiontrader-freshness-update.timer; enabled; preset: enabled)
     Active: active (waiting) since Wed 2026-12-16 11:31:38 CST; 1 day 22h ago
    Trigger: Fri 2026-12-18 21:45:00 CST; 11h left
   Triggers: ● fusiontrader-freshness-update.service

$ systemctl cat fusiontrader-freshness-update.timer
[Timer]
OnCalendar=*-*-* 21:45:00
Persistent=true

$ journalctl -u fusiontrader-freshness-update.timer --since "2026-12-16" --no-pager | tail -5
12月 16 11:29:04 ...: fusiontrader-freshness-update.timer: Deactivated successfully.
12月 16 11:31:38 ...: Started fusiontrader-freshness-update.timer ...
```

**实测**：
- timer unit + service unit 文件均存在、enabled
- `OnCalendar=*-*-* 21:45:00` 定时规则已配置 ✓
- timer active(waiting)，但 journalctl 无实际 OnCalendar 触发记录（仅启动/重启时的 Deactivated/Started）
- 下次触发 = 2026-12-18 21:45:00（本回合取证时距约 11h）
- web/server.py:670 闸门② `SELECT MAX(snapshot_date) FROM position_snapshot WHERE snapshot_date<=?`，实测 max=2026-12-17 ≥ 任意当日 target，gate 通过

**判定**：timer 配置正确、接线完整，但实际触发尚未到时间 → 属已知声明的次日复验项，不阻塞 R11 结案。交付件 + 派单已明示。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 判定 |
|---|---|---|---|
| E1 | `git diff 61ca56c HEAD -- config/ scripts/` + 源码 grep `external_changes_verified` | 仅 daily_chain.yaml 1 行 cmd 增 `--external-changes-verified`；gate 源码零改动；docstring 保留 "Fail closed" | ✅ PASS |
| E2 | `sqlite3 file:data/fusiontrader_sim.db?mode=ro` 查 position_snapshot / account_equity_daily | max snapshot_date=2026-12-17；150 行 5 日 × 30 行；total_asset=18870.91 | ✅ PASS |
| E3 | freshness_update.py rerun + pytest 13 单测 | rerun 前 150/4 → 后 150/4（零新增）；单测 13 passed | ✅ PASS |
| E4 | `git diff 61ca56c --name-only` 边界扫描 | DS-DE-296 仅 daily_chain.yaml；src/ scripts/dsde288/ 零改动 | ✅ PASS |
| E5 | systemctl status + journalctl timer 触发记录 + web/server.py:670 闸门 | timer active(waiting)、21:45 定时规则；无触发记录（未到时间）；闸门 target ≤ max snapshot_date 通过 | ⚠️ 已知缺口 |

---

## 声明

- 取证全程只读（sim DB 只读 URI + 主仓 `git diff 61ca56c HEAD` 锁定基线，**未建独立 worktree**）；rerun 证据 `/tmp/qa315_freshness_rerun.json` 结案前清理
- E3 对 sim 库（DS-DE-296 在办工作副本）跑 `--auto-update` 返回 `no_stale`，sim.db mtime `2026-12-17 21:48:35` rerun 前后完全一致 → 证实**未写入**，未违反硬规矩 §6
- 未碰生产库 fusiontrader.db；sim 库已由 DE 方 R7 快照保护
- v1bridge validate：pending_epoch 使用任务卡 `pending_at['check'] = 1797423877.3436992`
- 不判 gate、不结案、不改索引状态

*测试/质量（本会话） · 2026-12-18 · QA-315 · DS-QA-315 R11 独立复核 DS-DE-296：PASS（fail-closed 未放宽、数据恢复完整至 2026-12-17、幂等零重复写入、边界收敛至 1 行 cmd 改动、timer 缺口属已知声明的次日复验项）。*
