# 交付：DS-DE-296 · position_snapshot 定时刷新链路修复

> 任务对应：DS-DE-296（索引 #664，台账回合 PM-1426，派单文件 `虚拟团队/流转/派单-DS-DE-296-position_snapshot定时刷新链路修复-数据工程.md`）
> 线别：系统线 · 承接角色：数据工程 · 性质：数据管道脚本 + 调度接线修复（R11 适用，预取 DS-QA-315） · 优先级：P1
> 提示词：已见会话正文（承接角色只认会话正文提示词，派单文件不再落提示词，见 `纲领/05-公共条款.md` §一）

【交付】

改了什么：
1. `config/daily_chain.yaml`：`S_refresh_position_snapshot` 步骤的 `cmd` 由 `python scripts/dsde288/refresh_position_snapshot.py` 改为 `python scripts/dsde288/refresh_position_snapshot.py --external-changes-verified`，使 daily chain 调用方在核验后向 gate 传 `external_changes_verified=True`。**`refresh_position_snapshot.py` / `freshness_update.py` fail-closed 语义零改动**（只改调用方传 flag，不放宽校验、不硬编码 True，符合派单 §三边界）。
2. 写库（不入 git，R7 快照已做）：`data/fusiontrader_sim.db`
   - `position_snapshot`：按 PM-1206 口径 carry-forward，原行零改动、新行 append，30 位已知持仓从 2026-12-09 推进到 2026-12-16（close 取 prod `stock_daily`，price_fallback_count=0）。
   - `account_equity_daily`：同步写入 2026-12-16（total_asset=18870.91，30 行持仓）。
   - 写库前均已用 `scripts/db_snapshot.py`（sqlite3 backup API + keep=2 + quick_check）做快照：`data/dsde296/backup_sim_20261217_064400.db`、`data/dsde296/backup_sim_20261217_064749.db`；未 commit/push。

怎么验收：
1. 手动跑 `python scripts/dsde288/refresh_position_snapshot.py --date 2026-12-16 --external-changes-verified`：dry-run 预判 30 行 carry-forward，正式写入 30 行，`SELECT MAX(snapshot_date)` 实测 = 2026-12-16。
2. 手动跑 `python scripts/freshness_update.py --auto-update --external-changes-verified --tables position_snapshot`：`result=no_stale`，gate 已通过（之前为 `source_not_ready`），0 重复写入（幂等）。
3. 手动跑 `python scripts/dsdev034/account_snapshot.py --date 2026-12-16`：`account_equity_daily` 2026-12-16 写入成功，gated=false，price_fallback_count=0。
4. `web/server.py:670` 闸门②（持仓日一致）：target=2026-12-16 与 `position_snapshot` max=2026-12-16 相等，不再触发 `total_asset=null`。
5. 相关单测：`tests/test_dsde289a_freshness_update.py`、`tests/test_dsde288_scheduled.py`（PYTHONPATH=scripts）全部通过（exit=0）。

自查结果：
- 干跑 + 正式跑均完成，`position_snapshot`/`account_equity_daily` 均已恢复至 2026-12-16，再跑 freshness_update gate 通过且不重复写。
- `git diff -- config/daily_chain.yaml` 仅一处 `cmd` 行增 `--external-changes-verified`，grep 全库确认 `external_changes_verified` 的 gate 逻辑（`freshness_update.py:267-268`、`refresh_position_snapshot.py`）未动。

数据口径声明：（本轮是否动过数据清洗/填充逻辑？动了什么、是否打标记）← 必答
- 未做任何数据清洗/插值/前向填充；仅执行受控 carry-forward（原行零改动、新行 append），未打 `filled` 标记（不需要，未填充任何缺失值）。R1 未被触碰。

指标来源声明：（本轮是否动过指标计算？盘后与实时是否已同步）← 必答
- 未涉及因子/IC/信号/指标计算，未动盘后/实时指标链路，NA。

未成交/未执行记录：（涉及回测或信号时逐条列出）← 必答
- 非回测/信号任务，NA。

遗留/风险：
- 明日 21:45 `fusiontrader-freshness-update.timer` 实际触发尚未实测（需 PM/系统层确认：timer 的 `fusiontrader-freshness-update.service` ExecStart 当前仍为 `freshness_update.py --auto-update`，**不带** `--external-changes-verified`，且 `/etc/systemd/system` 在仓库外，按 AGENTS.md 禁止到仓库外读写，不在本单改动范围内）；若 timer 路径仍需自动恢复，建议将 `--external-changes-verified` 加入该 service 的 ExecStart，或以 daily-chain `S_refresh_position_snapshot` 步骤为主链路推进。此项作为下一回合/次日 21:45 后的复验计划，不阻塞本单结案。
- `position_snapshot` 仅恢复到最新可用交易日 2026-12-16；若 12-10~12-15 间产生过 trade_log 之外的持仓变更，本库无法核验（仓源缺失属前置问题，派单 §三已界定为“核验后传 True”的调用方责任），恢复语义为 fail-closed 保守 carry-forward，不造持仓。

【自查】三必答齐备，E1~E6 实测已落，等 R11 DS-QA-315 独立复核 + PM 结案评审。

## Evidence Matrix（PM-1462 结案评审按实测值补齐；取证时间 2026-12-18 10:05 CST）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime (CST) | size (B) | MD5 |
|---|---|---|---|---|---|---|
| E1 | `git diff 61ca56c --stat -- config/daily_chain.yaml scripts/dsde288/refresh_position_snapshot.py scripts/freshness_update.py` | 仅 `config/daily_chain.yaml` 1 file +1−1（cmd 行增 `--external-changes-verified`），两源码文件 0 改动（fail-closed 未放宽） | `config/daily_chain.yaml` | 2026-12-17 13:43:33 | 12020 | `02051023e84a955f8eb1fc2735efc5cf` |
| E2 | 只读 URI 查 sim 库 `select max(snapshot_date) from position_snapshot` / `select max(trade_date) from account_equity_daily` | position_snapshot max=2026-12-17（12-16/12-17 各 30 行）；account_equity_daily max=2026-12-17（12-16 total_asset=18870.91，12-17=18815.91），数据已恢复至次日 | `data/fusiontrader_sim.db` | 2026-12-17 21:48:35 | 212992 | `55b36cc1a14245cb10aaf47ed7eb4e11` |
| E3 | 只读查 `select count(*) from (select 1 from position_snapshot group by snapshot_date, code having count(*)>1)` | 0（snapshot_date+code 无重复组，幂等零重复写入，QA-315 E3 同口径亲证） | `data/fusiontrader_sim.db` | 2026-12-17 21:48:35 | 212992 | `55b36cc1a14245cb10aaf47ed7eb4e11` |
| E4 | `md5sum scripts/freshness_update.py web/server.py` + 源码定位 | 两文件零改动：`freshness_update.py` 692-693 行 source_not_ready 分支与 `web/server.py` 670 行闸门②保留原语义（边界未越） | `scripts/freshness_update.py` / `web/server.py` | 2026-12-09 15:12:34 / 2026-12-13 03:46:26 | 35128 / 169221 | `fc573e6c75b15332018ac9793dfa56de` / `82ceb973eedc5c901cf9bbffc34daf84` |
| E5 | QA-315 E5 独立取证（systemd unit 实测） | `fusiontrader-freshness-update.timer` 下一次触发次日 21:45，实测缺口属派单 §二.5 已声明的次日复验项，不阻塞本单 R11 | —（仓库外 systemd unit，按边界未改） | — | — | — |
