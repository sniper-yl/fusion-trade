# 交付：DS-DEV-755 · 备份方案优化防爆盘（设计单·先方案后实施）· 开发

结论：A1–A3 全 PASS、R1–R3 无违反；只读设计已完成，零执行零实现，交付待受理与用户确认未分类项。

> **单号**：DS-DEV-755（索引 #807）｜**承接角色**：开发（dev）｜**attempt**：1｜**优先级**：P2
> **派单件**：`虚拟团队/流转/派单-DS-DEV-755-备份方案优化防爆盘-设计-开发.md`｜**派单回合**：PM-1849
> **方案文档**：`虚拟团队/流转/方案-DS-DEV-755-备份方案优化防爆盘-开发.md`（本单核心交付，含现状基线、四项机制设计、实施拆分建议、风险与回滚）
> **任务性质**：**设计单（只读设计，零执行）**；无源码改动，patch 仅含方案文档新增
> **R11**：必派（复核单号派复核时按实测最大号取）

## 一、A1 现状容量基线（只读实测）

| 项 | 实测值 | 证据 |
|---|---|---|
| `df -B1` | total 843,832,025,088 B（785.88 GiB）；used 529,923,620,864 B（493.53 GiB，df 显示 67%）；avail 270,968,905,728 B（252.36 GiB）；精确 `1 − avail/total` = 67.89% | E1 |
| `du -sb data/backup_*` | `data/backup_dsde264` 28,135,940,278 B（26.21 GiB）；`data/backup_milestone` 9,378,953,781 B（8.73 GiB）；其余 10 个 0/32,768 B 的 `-wal`/`-shm` 同伴 | E2 |
| 红线三库 | `data/fusiontrader.db` 9,378,918,400 B；`data/store_str_minute_history.db` 104,071,122,944 B；`data/store_sys_realtime.db` 30,511,656,960 B | E2 |
| `backup_guard.py cleanup` dry-run | 保留 19 项 / 候选 0 项（约 0.0G）/ 未分类跳过 4 项；末行 `dry-run：未删除任何文件` | E3 |
| `disk_watch.py` dry-run（状态文件隔离到 `/tmp`） | 可用 252.35G → OK（WARN<150G / CRIT<100G）；候选 0 项约 0.0G；生产 `data/` 零写入 | E4 |
| DS-DEV-752 盘点报告 | MD5 `71914e368508d45503504ff816b655b8` 与派单一致；4 项未分类逐项列明（路径/字节/来源单号/结案状态） | E5 |
| crontab | `*/5 disk_watch.py`、`17 6 backup_guard.py cleanup --cap-gb 100 --apply`、`30 10 * * 1 weekly_backup_cleanup.py --list`、`0 9 * * 1 slde147_cron_run.py` 等 | E6 |

## 二、A2/A3 方案要点（全文见方案文档）

- **A2 分档保留**：沿用 `_TS_TAIL` 识别与红线三库保护；从文件名提取时间戳（非法回退 mtime 并 WARN），按自然日 / ISO 周（`isocalendar`） / `YYYY-MM` 归日档（7 份，7 天）、周档（4 份，28 天）、月档（3 份，约 90 天），代表优先级「月→周→日」，合计上限约 122.2 GiB。`plan_cleanup` 升级为唯一分档选择器，`weekly_backup_cleanup` 职责收窄为无时间戳任务单备份（7 天回滚窗口保留），`disk_watch` 取消自删分支；保护名单含红线三库、未结案/在办引用副本、里程碑快照、未分类 4 项；默认 dry-run、`--apply` 须 `--round` 与二次判定。
- **A3① 80% 停机**：采用 `1 − avail/total` 口径（避开 df 取整 Use% 误差），80% ≈ 可用 157.18 GiB 触发 PAUSE，迟滞至可用 ≥196.47 GiB（≤75% 已用）连续 2 轮恢复；停 06:17 cleanup、整库备份入口、周快照整库复制等，绝不停 advance/queue_monitor/心跳/live_status/disk_watch 监控告警；复用 `data/disk_watch_alert.json` 增字段、`data/guard_alerts.log`、`NOTIFY_CMD`。
- **A3② 爆盘预测**：7 日同采样时刻 avail + 清理释放加回得毛增长 `daily_net_gb`，`days_to_full = avail_now / daily_net_gb`、`eta_date = today + floor(days_to_full)`；样本 <3 日或 CV>0.5 或净增 ≤0 标 `low` 不报确定日期；写入 `disk_watch_alert.json` prediction 字段，每日 06:20 一次，≤14 日提示、≤7 日 WARN、≤3 日 CRIT。
- **A3③ 超期清最旧**：仅清分档候选，顺序「月档超期→周档超期→日档超期→同日冗余」，同档 mtime 最旧优先；`--apply` 五项二次判定（红线/路径/剩余空间 ≥25% 且单次释放 ≤缺口×1.5/在办状态/停机门禁）；与 `disk_watch --apply` 合并为唯一 `cleanup_once` 入口，统一 `--round` + plan 快照留痕。
- **A3④ 52.4G 未分类旧备份**：4 项逐项列入候选处置清单（路径/字节/来源单号/结案状态/建议），**设计上不得自动删**，全部进保护名单；用户确认后另派独立处置单。

## 三、判据核对

| 判据 | 级别 | 结果 | 证据 |
|---|---|---|---|
| A1 现状容量基线取证（df/du/红线三库/两 dry-run/752 报告与 4 项） | 阻塞 | ✅ | §一 + E1–E5 / E6 |
| A2 分档保留方案（规则/数值/衔接/保护名单/改动面/回滚/dry-run 语义） | 阻塞 | ✅ | 方案 §二 |
| A3 告警停机 + 爆盘预测 + 超期清最旧 + 未分类仅候选 | 阻塞 | ✅ | 方案 §三 |
| R1 零执行红线（无删/无 `--apply`/无 crontab/无 `scripts/` 改/无 `data/` 写） | 阻塞 | ✅ 生产 `data/guard_alerts.log` size/mtime 与开工前一致；752 报告 MD5 一致；`disk_watch` 取证状态文件隔离到 `/tmp` | E4 / E7 / E8 |
| R2 路径不相交与证据可复核 | 阻塞 | ✅ 仅写 outbox、交付件、方案文档；`evidence_gen` 生成矩阵、`evidence_precheck` 放行、文档 patch 干净 HEAD apply --check rc=0 | E8 |
| R3 实施拆分建议（≤6 阻塞判据/单功能串行） | 阻塞 | ✅ 方案 §四拆为 4 个实施单 + 1 个条件触发单（用户确认后另派），每单 ≤6 判据 | 方案 §四 |

## 发现

1. **现有两处自动删除入口并存**：crontab `17 6 * * * backup_guard.py cleanup --cap-gb 100 --apply` 与 `disk_watch.py --apply`（CRIT 时直调 `apply_cleanup`）存在双删风险；方案将其收敛为唯一 `cleanup_once` 入口，属后续实施单 4 范围，本单未改任何脚本或 crontab。
2. **`disk_watch.py` 默认会写生产状态文件**：其 `DEFAULT_ALERT_FILE = data/disk_watch_alert.json` 且 5 分钟 cron 独立刷新；本单取证以 `--alert-file /tmp/dev755_disk_watch_state.json --log-file /tmp/dev755_disk_watch_alert.log` 隔离，生产 `data/` 零写入（E7）。
3. **80% 与现有 150G WARN 线接近但不完全重合**：当前 total 785.88 GiB 下 80% 已用对应可用 157.18 GiB，150G 对应 80.91%；方案给出 `--warn-gb = min(150, total×0.20)` 兼容口径与 `--pause-pct 80` 精确口径的取舍说明，避免引入第三套判据。
4. **seal 机械门槛对 dev 角色要求 patch**：设计单无源码改动，按 DS-DEV-751/752 既有惯例以「仅含方案文档新增」的文档型 patch 满足机械门槛，应用后不产生任何生产脚本变更（E8）。

## 三必答

- **数据口径声明**：本单不读/不写生产库与 data/；容量基线全部来自只读命令 `df -B1`、`du -sb data/backup_*`、`stat` 与 `crontab -l`；未分类 4 项以 `虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md`（MD5 `71914e368508d45503504ff816b655b8`）为唯一判据源；`disk_watch.py` 取证用 `/tmp` 隔离状态与告警日志。
- **指标来源声明**：785.88 GiB / 252.36 GiB / 67.89% / 157.18 GiB 等数字由 E1 `df -B1` 实测字节换算；备份尺寸来自 E2；dry-run 输出与「未分类跳过 4 项」来自 E3/E4/E5；crontab 入口来自 E6；零改自证来自 E7；patch 干净基线可应用来自 E8；矩阵由 `scripts/evidence_gen.py` 实跑验收命令清单生成（含解释器行 `3.14.10`）。
- **未成交·未执行记录声明**：本单为只读设计单，无交易/回测/下单行为；未执行任何 `--apply`、未删/改任何文件、未改 `scripts/` 生产脚本、未改 crontab、未写库、未 `git add`/`commit`/`push`、未碰策略线与 `config/approved_next_steps.json`；仅写方案文档与 outbox 交付件/证据。

## Evidence Matrix

<!-- evidence_gen:v1 rows=8 fp=8ef2a4d9c522e9df966ffc4b9e8597a8 -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E_interpreter.txt | 1798885926 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | df -B1 /home/super/workbuddy/fusion-trade | [E1] rc=0，0.0s，首行：文件系统 1B的块 已用 可用 已用% 挂载点 | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E1_df.txt | 1798885926 | 223 | bf23d2461ca02609749aa6501b93a0ee |
| E2 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/e2_sizes.py | [E2] rc=0，0.1s，首行：=== du -sb data/backup_* === | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E2_sizes.txt | 1798885926 | 2040 | ee6cbd642709f8fbf4b0f1bde513d56b |
| E3 | .venv/bin/python scripts/backup_guard.py cleanup | [E3] rc=0，0.2s，首行：[backup_guard] 扫描根 /home/super/workbuddy/fusion-trade/data：保留 19 项 / 候选删除 0 项（约 0.0G）/ 未分类跳过 4 项 | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E3_backup_guard_dryrun.txt | 1798885926 | 3909 | 509cc9c23f7498af5c4c5270bafc7ed9 |
| E4 | .venv/bin/python scripts/disk_watch.py --alert-file /tmp/dev755_disk_watch_state.json --log-file /tmp/dev755_disk_watch_alert.log | [E4] rc=0，0.2s，首行：[disk_watch] 可用 252.35G → OK（WARN<150G / CRIT<100G）；候选 0 项约 0.0G；状态文件 /tmp/dev755_disk_watch_state.json | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E4_disk_watch_dryrun.txt | 1798885926 | 301 | 480d4404de41a5f498bbf0bb5f5e40e1 |
| E5 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/e5_unclassified.py | [E5] rc=0，0.0s，首行：report: 虚拟团队/流转/盘点报告-DS-DEV-752-未分类旧备份判定-开发.md | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E5_unclassified.txt | 1798885927 | 3926 | 00afda7ece21498838fb2ed42551217b |
| E6 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/e6_crontab.py | [E6] rc=0，0.1s，首行：=== crontab -l（仅列 FusionTrader 相关条目；$REPO=仓库根，$HOME/.orca=Orca 环境目录） === | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E6_crontab.txt | 1798885927 | 1420 | 0e537c8568cf8c02996db07ed8afe3d5 |
| E7 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/e7_zero_touch.py | [E7] rc=0，0.1s，首行：=== 开工前基线（data/guard_alerts.log / DS-DEV-752 报告） === | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E7_zero_touch.txt | 1798885927 | 2217 | 31491cdbf6c3fb1b40c0c46a6e79b30e |
| E8 | .venv/bin/python 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/e8_patch_apply_check.py | [E8] rc=0，4.5s，首行：patch: 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/patch-DS-DEV-755-备份方案优化防爆盘-设计.patch size=27293 | 虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/E8_patch_apply_check.txt | 1798885931 | 293 | eff94c5389050338739f87e5c0abf62a |
