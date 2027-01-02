# 复核报告：DS-QA-400 · R11 独立复核 DS-DEV-755（备份方案优化防爆盘·设计单）· 测试质量

结论：PASS——C1–C7 阻塞判据全 PASS、R1–R3 无违反；方案文档 A1 现状基线独立复跑同口径、A2/A3/R3 覆盖与数值机械核对全在场、零执行零触碰自证成立、粗评 6 条 caveat 全部属实，无新增缺陷。

- 单号：DS-QA-400（#808）｜被复核单：DS-DEV-755（#807，attempt 1，设计单·只读）｜台账回合 PM-1850｜角色：测试质量（QA）｜R11 独立复核
- 复核对象：outbox `虚拟团队/流转/_queue/outbox/DS-DEV-755.1/`（交付 11,097 B / `3d735aadabff438addbd2dbd7149dabf`；patch 27,293 B / `3768d2e000a5903b86203d342fdf1f9b`；DONE 255 B / `da707501114936bffa81a6c4cd16938f`；manifest 2/2）；核心方案文档 `虚拟团队/流转/方案-DS-DEV-755-备份方案优化防爆盘-开发.md`（26,248 B / `723d0648780075f327bf505ee53d5807`）；粗评 4,678 B / `90b65aa009a2e4a5f37f2516b08d8d1d`
- 解释器：`.venv/bin/python -V` = Python 3.14.10（E0）
- 独立证据：`虚拟团队/流转/_evidence/DS-QA-400-R11/`（R1：未覆写 outbox / `_evidence` 原件与粗评件字节）
- HEAD 基线：`3f348aec`（粗评 PM-1850 回合）

## 一、逐判据判定（C1–C7）

| 判据 | 做法与实测 | 判定 |
|---|---|---|
| C1 产物与取件指纹 | E1：§一 7 件指纹逐件复算全一致（outbox 交付/patch/DONE、流转交付副本、流转 patch 副本、方案文档、粗评）；`.accepted_manifest.json` 2/2 对齐；`_evidence/DS-DEV-755/` 12 件（E1–E8 + 解释器行 + matrix_out.md + e2/e5/e6/e7/e8 脚本）全在位 | PASS |
| C2 方案覆盖 A1 | E3：独立只读复跑 `df -B1`（total 843,832,025,088 B、used 530,158,465,024 B、avail 270,734,061,568 B，df 67%，精确 67.90%，距方案 67.89% 仅盘面自然波动）、`du -sb`（backup_dsde264 28,135,940,278 B、backup_milestone 9,378,953,781 B、两项 dsde242 backup_before.db 9,378,918,400 / 9,378,017,280 B）、红线三库 stat（9,378,918,400 / 104,071,122,944 / 30,511,656,960 B）、752 盘点报告 MD5 `71914e36…` 一致；`backup_guard.py cleanup` 默认 dry-run「保留 19 / 候选 0 / 未分类跳过 4，未删除任何文件」；`disk_watch.py` 隔离 /tmp 状态文件 dry-run「可用 252.14G → OK，候选 0」；方案 §一与交付 §一逐项对齐（E4 A1.1–A1.3） | PASS |
| C3 方案覆盖 A2 | E4 A2.1–A2.6：沿用 `_TS_TAIL`/scan_timed_backups；时间戳正则捕获 + 非法回退 mtime+WARN；ISO 周 `isocalendar` / `YYYY-MM` 归属；代表优先级「月→周→日」；日 7 份/7 天、周 4 份/28 天、月 3 份/约 90 天、合计 ≤14 份 ≤122.2 GiB、`cap_gb` 150 GiB 应急封顶；`plan_cleanup` 升级替代、`apply_cleanup` 唯一真删、weekly_backup_cleanup.py 保留 7 天回滚窗口且职责收窄、disk_watch.py 取消自删改调 `cleanup_once`；保护名单 6 类（红线三库/未结案单副本/在办引用/里程碑/未分类/符号链接 + 25% 安全线）；最小改动面与回滚（`git revert`、daily_keep=999 参数回退）；默认 dry-run、`--apply` 须 `--round` + 二次判定 + 留痕 | PASS |
| C4 方案覆盖 A3 | E4 A3.1–A3.5 + R3：`1 − avail/total` 口径与 80%/157.18 GiB 停机、75%/196.47 GiB 连续 2 轮恢复、PAUSE_80/WARN_85/CRIT_90 及 150G/100G 兼容与 3600s 防刷屏；停机清单（06:17 cleanup、整库 backup、slde147 周快照、weekly --apply）与绝不停清单（advance_cron、queue_monitor、heartbeat、live_status、disk_watch 告警出口、legacy_auto_issue）；预测 7 日同采样时刻 avail + 清理释放加回、公式 `net_gb`/`daily_net_gb`/`days_to_full`/`eta_date`、CV>0.5 与样本<3 标 low、每日 06:20 一次、≤14/≤7/≤3 分级；超期清最旧按「月→周→日→同日冗余」+ mtime 最旧优先、`--apply` 五项二次判定、`cleanup_once` 合并双入口与 plan 快照留痕；52.4G 未分类 4 项逐路径/字节/来源单/结案状态列出且**设计上不得自动删**、全部进 protected、用户确认后另派单；R3 拆为 4 实施单 + 1 条件触发单，每单 ≤6 判据 | PASS |
| C5 零执行与只读红线 | E5：QA 复核窗口内 `data/guard_alerts.log`（6,556 B / `d83f1a04…` / mtime 1798820071）、`data/disk_watch_alert.json`（304 B / `9e5b2afb…`）、752 报告 `71914e36…`、方案文档 `723d0648…` before/after 全一致；dev 16 条证据命令无 `--apply`/rm/unlink/crontab 修改；工作区 scripts/backup_guard.py 他单 hunk（+14/−4，`force_table`，早于本单派发）未被 patch 带走（patch 1 文件仅方案文档）；E2 干净 HEAD apply 后方案 MD5 与流转根一致 | PASS |
| C6 证据链与规范 | E6：交付首行 `# 交付：`、行首 `结论：A1–A3 全 PASS…`、三必答三字段齐、矩阵 rows=8 fp=`a06bd9980b006e9a5a634109bfc8a233`（E1–E8 + 解释器行）；QA 亲跑 `evidence_gen --check` rc=0、`evidence_precheck` rc=0；交付结论与证据一致、E1–E8 可重放 | PASS |
| C7 caveat 核对 | E5：粗评 §三 6 条逐条核验成立且不影响实质结论——①他单 hunk +14/−4 属实且未带入 patch；②双删入口收敛归实施单 4；③52.4G 仅候选须用户确认；④backup_milestone 处置权在 PM；⑤80% 与 150G 口径取舍已在方案 §3.1 给出；⑥证据留档 `虚拟团队/流转/_queue/outbox/DS-DEV-755.1/_evidence/DS-DEV-755/` 在位 | PASS |

## 二、R1–R3 反例核查

- R1：QA 全部重跑产物仅写 `虚拟团队/流转/_evidence/DS-QA-400-R11/`；outbox 原件、`_evidence/DS-DEV-755/`、粗评件字节未动（E1 复算一致）；未跑 `--apply`、未删任何 `data/` 文件。
- R2：只读取证；disk_watch 显式指向 `/tmp/qa400_disk_watch_state.json` 与 `/tmp/qa400_disk_watch_alert.log`（临时文件结案前清理）；生产 `data/disk_watch_alert.json` / `guard_alerts.log` MD5 零变化；未改 `scripts/` 与 crontab。
- R3：未 `git add`/`commit`；未改交付/方案/派单件字节；未碰策略线 SL-* 文件。

## 三、发现

无阻塞缺陷，无新增 caveat。登记一条实施期注意：方案 §3.1 的 `--warn-gb` 兼容口径（150G≈80.91%）与严格 80%（157.18 GiB）存在约 0.91% 差距，方案已明确 `--pause-pct=80` 为主判据、150G 仅作兼容下限，实施单 2 须按此口径落地，避免引入第三套判据（与粗评 caveat ⑤ 同口径）。

## 四、三必答声明

- **数据口径声明**：只读复核；未写库、未写生产台账/索引/队列/状态；生产 `data/guard_alerts.log` 与 `data/disk_watch_alert.json` 在 QA 窗口内 MD5 零变化；disk_watch 取证状态文件隔离 /tmp 并于结案前清理；独立证据仅新增于 `虚拟团队/流转/_evidence/DS-QA-400-R11/`。
- **指标来源声明**：全部指标来自 outbox `DS-DEV-755.1` 交付件、方案文档、粗评件与其 Evidence Matrix E1–E8，以及本会话亲跑产物 E1–E6（命令与产物见下方矩阵）；未引用未复核二手数值；df 数字随时间自然浮动已按同口径核对。
- **未成交·未执行记录声明**：本复核为只读设计单复核，无交易/回测/下单行为；未执行任何 `--apply`、未删改任何备份或 `data/` 文件；无未成交或未执行记录需要声明。

## Evidence Matrix

<!-- evidence_gen:v1 rows=6 fp=c7a6c6073fdad8aeafc49a0be30fe36c -->

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-400-R11/e1_g4.py | [E1_g4] rc=0，0.1s，首行：OK outbox交付 size=11097 md5=3d735aadabff438addbd2dbd7149dabf | 虚拟团队/流转/_evidence/DS-QA-400-R11/E1_g4.txt | 1798888410 | 765 | 8e748852607ecaf1ea162951f0d8743a |
| E2 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-400-R11/e2_patch.py | [E2_patch] rc=0，2.3s，首行：apply --check rc: 0 | 虚拟团队/流转/_evidence/DS-QA-400-R11/E2_patch.txt | 1798888412 | 319 | afedb3c1a5b822b3d0d097d6196c00d8 |
| E3 | bash 虚拟团队/流转/_evidence/DS-QA-400-R11/e3_baseline.sh | [E3_baseline] rc=0，0.4s，首行：=== df -B1 === | 虚拟团队/流转/_evidence/DS-QA-400-R11/E3_baseline.txt | 1798888413 | 1899 | 8bf691ffc8ba42e55083db941c8e6e46 |
| E4 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-400-R11/e4_coverage.py | [E4_coverage] rc=0，0.1s，首行：OK A1.1 df/du/三库 missing=[] | 虚拟团队/流转/_evidence/DS-QA-400-R11/E4_coverage.txt | 1798888413 | 663 | f46bce3a206773077644523dc46104f7 |
| E5 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-400-R11/e5_zero_touch.py | [E5_zero_touch] rc=0，0.6s，首行：=== before === | 虚拟团队/流转/_evidence/DS-QA-400-R11/E5_zero_touch.txt | 1798888413 | 1374 | 82d4d041b88a176d977514f9492d1cc6 |
| E6 | .venv/bin/python 虚拟团队/流转/_evidence/DS-QA-400-R11/e6_format.py | [E6_format] rc=0，0.7s，首行：first_line: # 交付：DS-DEV-755 · 备份方案优化防爆盘（设计单·先方案后实施）· 开发 OK True | 虚拟团队/流转/_evidence/DS-QA-400-R11/E6_format.txt | 1798888414 | 948 | 152d6928433f8d7ab1c79cb3a44db517 |
| 解释器 | .venv/bin/python -V | 3.14.10 | 虚拟团队/流转/_evidence/DS-QA-400-R11/E_interpreter.txt | 1798888315 | 42 | b5289f2a2e2fb45b89ffbd7079b0c91a |
