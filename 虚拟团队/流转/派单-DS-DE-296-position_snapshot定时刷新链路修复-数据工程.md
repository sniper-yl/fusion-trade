# 派单：DS-DE-296 · position_snapshot 定时刷新链路修复（external_changes_verified 权威源接线缺口）

> **单号**：DS-DE-296
> **索引**：#664
> **台账回合**：PM-1426
> **派发角色**：PM　**承接角色**：数据工程
> **派发时间**：2026-12-16　**优先级**：P1（持仓/净值数据冻结 5 天，UI 与分析链路依赖）
> **来源**：用户 2026-12-16 点名「position_snapshot 定时任务执行失败，请派单修复」
> **R11 适用**：是（数据管道脚本 + systemd 接线改动）→ **R11 预取 DS-QA-315**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-16 |
| 读索引实行 | `grep position_snapshot/freshness` 无同主题在办单；#664 为新建行（系统线最高 #663 之后顺延） | PM / 2026-12-16 |
| 读台账最新回合 | `## 回合 PM-1425`（DS-DEV-337/338 结案）为最新；DS-DE-296 无历史回合 | PM / 2026-12-16 |
| 三源一致性 | 新单无交付件/历史记录；三源一致（用户点名故障 + PM 故障定位取证） | PM / 2026-12-16 |

---

## §一 故障事实（PM 已取证，供开工复核，勿重新定性）

### 1.1 故障链（全部实测）
1. **定时任务本体**：`fusiontrader-freshness-update.timer`（系统级，`OnCalendar=*-*-* 21:45:00`，已装、在跑）→ `fusiontrader-freshness-update.service` → `ExecStart=…/freshness_update.py --auto-update`（**未传** `--external-changes-verified`）。
2. **拦截点**：`scripts/freshness_update.py:267`——`position_snapshot` 刷新 gate 要求「权威当前持仓源」提供 `external_changes_verified=True`，否则 `return False, "external_changes_verified not provided by authoritative current-holdings source"`。
3. **后果**：自 2026-12-10 起每晚 `result=source_not_ready` 保守跳过；`position_snapshot` 与 `account_equity_daily` 冻结在 **2026-12-09**（末次成功 PM-1206 闭环 carry-forward 至 12-09）。证据：`data/dsde289a/freshness_update.log`（末块 target_date=2026-12-14/15 均为 source_not_ready）。
4. **性质判定**：**DS-DE-289-A fail-closed 设计的接线缺口**——`refresh_position_snapshot.py` 头部明确「authoritative caller has verified current holdings and passes `external_changes_verified=True`；If holdings may have changed outside trade_log/position_snapshot, this task cannot verify them and must not claim it can. Fail closed」。定时链上**从未有权威调用方接线**，gate 恒关。job exit 0、非崩溃，但数据不推进 → 用户侧「执行失败」。

### 1.2 关键设计约束（改前必读）
- **禁止简单把 flag 置 True 或放宽 gate**——那会破坏 fail-closed 语义（`refresh_position_snapshot.py` 的 fail-closed 是 DS-DE-289-A R11（QA-253）验收过的设计）。
- `sim` 持仓由 `trade_log` 驱动（`src/trades/logger.py` 幂等先删后写 simulated 行）；「external changes」指 trade_log/position_snapshot 之外的持仓变动。
- `run_daily_chain.py` 有 `read_table_freshness`（只读）但**未调用** freshness_update 写路径；daily-chain service 存在但无 timer。

## §二 修复任务（按序执行）

### T1 权威源接线（核心）
1. 定位/确认「权威当前持仓核验」的自然宿主（候选：daily chain 的 S 步骤持仓核验后，以库调用或 CLI 带 `--external-changes-verified` 调用 `freshness_update.py update_command("position_snapshot", …)`；若 daily chain 尚无持仓核验步，评估最小新增）。
2. 接线必须**真核验**：调用方先完成对当前持仓无外部变更的核验（核验证据落日志），再传 True。核验逻辑与证据格式写进交付件。
3. 若查证后认为「sim 持仓无外部变更通道（纯 sim 演练）」→ gate 的 external-changes 分支对本库永不触发，正确解是「链上权威调用方核验 sim 库内 trade_log 完整性后传 True」，并把这个推理写进交付件 §0.5 供 PM/R11 裁。

### T2 数据恢复
- 接线后手动跑一次 refresh，把 `position_snapshot` 从 2026-12-09 推进到最新可用交易日（close 价取 `stock_daily`），`account_equity_daily` 同步；**逐行核对 carry-forward 语义**（复刻 PM-1206 口径：原行零改动、新行 append）。
- 恢复后 `SELECT MAX(snapshot_date)` 实测值写进交付件。

### T3 验证
- 手动跑 `freshness_update.py --auto-update`（或等价链）确认 gate 通过、`source ready + external_changes_verified`；
- 次日 21:45 timer 跑后复验 `position_snapshot` 随交易日推进（交付件注明「次日实测」或 PM 复验口径）；
- `web/server.py:670` 闸门②路径（total_asset=null + snapshot_lag_days）在恢复后不再触发。

## §三 边界（不做）
- 不改 `refresh_position_snapshot.py` 的 fail-closed 语义本身（那是 QA-253 验收设计）；只接线调用方。
- 不动分钟线库（只读 URI 铁律）、不动 `data/` 进 git。
- 不顺手修 daily chain 其他问题（如无 timer）——若查证发现需要，另立单报 PM。
- 不碰 `orchestrator/`（自流转骨架，337/338 刚结案）。

## §四 交付要求
- 交付件：`虚拟团队/流转/交付-DS-DE-296-position_snapshot定时刷新链路修复-数据工程.md`，含三必答（`数据口径声明`/`指标来源声明`/`未成交` 字面量）+ patch（`git diff` 导出，MD5/SHA256 实测）。
- 交付前跑：`python3 -m unittest discover -s tests -p 'test_*freshness*'`（若存在）+ 相关单测全绿。
- 台账自取 DS-DE 线回合号。

## §五 编号预取
- R11：DS-QA-315（预取，QA 自取确认）
- 台账：PM-1426（本回合）
- 索引：#664

## §六 时间口径
- 今日 2026-12-16（P1）：T1 接线 + T2 数据恢复当日完成；T3 次日 timer 实测可与交付并行（交付件注明待验项）。

---

*PM（本会话） · 2026-12-16 · PM-1426 · DS-DE-296 派单。故障定性=DS-DE-289-A fail-closed 接线缺口（gate 恒关、position_snapshot 冻结 12-09），非崩溃；修复=权威调用方真核验后接线，禁止放宽 gate。*
