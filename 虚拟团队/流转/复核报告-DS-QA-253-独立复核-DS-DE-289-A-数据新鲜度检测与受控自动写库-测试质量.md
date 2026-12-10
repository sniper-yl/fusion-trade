# 复核报告 · DS-QA-253 · 独立复核 DS-DE-289-A（数据新鲜度检测 + 受控自动写库·gate③ 后终态）

【复核报告】
产出会话：测试/质量（独立会话，接续） · 2026-12-10 15:15 +0800
复核对象：DS-DE-289-A（索引 #605）交付件（主交付 + 窗口执行段 + gate②/gate③ 段）+ 取证 `data/dsde289a/gate3_20261210/` + 库内实测
对应复核单：派单-DS-QA-253-独立复核-DS-DE-289-A-数据新鲜度检测与受控自动写库-测试质量.md（mtime 2026-12-10 15:09:02 +0800）
本报告 mtime：写入时刻 2026-12-10 15:15 +0800（晚于派单/复核单，满足 R11.1 时序）

> **独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/数据工程自述；PM-1252 亲测结论仅作对照。所有数字均由复核方库内独立查询、只读重跑或取证核对得到。

---

## 三层结论

**事实（独立实测可证）**
1. **E4 gate③ 终态**：QA 只读 URI 独立查 PROD `position_snapshot` → `MAX(snapshot_date)=2026-12-09`、`count=3`（原有 2026-11-03、2026-12-08 两行 + 新增 2026-12-09 一行）。新行 `id=8 / sh.600000 / quantity=4600 / cost_price=11.021603362787783 / close_price=10.32 / unrealized_pnl=-3227.375468823799 / source=simulated`。
2. **E4 真实性与重算**：QA 独立查 `stock_daily.close@sh.600000/2026-12-09=10.32`（与新行 close 一致）；按 `(10.32-11.021603362787783)*4600` 重算 = `-3227.375468823799`，与库内 PnL 逐位吻合。QA 独立查 `trade_log` 中 `entry_date>2026-12-08 OR exit_date>2026-12-08` = **0** 行。PROD `PRAGMA quick_check=ok`。
3. **E4 原行零改动（内容级）**：QA 独立比对写前备份与当前 PROD 的 `position_snapshot` 全行——备份两行 `id=6(11-03, close=11.458647642521184, pnl=2010.403686773645)`、`id=7(12-08, close=10.27, pnl=-3457.3754688238027)` 与当前库对应行**逐字段完全一致**；备份 `MAX=2026-12-08 count=2`、目标日行=0，当前 `count=3`（+1）。
4. **E6 取证与 md5**：QA 独立 `md5sum` 写前备份 = `4b9ebef845402c79cab7e26211e8cdc6`（与 verification.json 一致）；备份 `quick_check=ok`、4,477,050,880 B；当前 PROD db md5 = `e73038257fb9ca8e288022da6268b910`（与 verification.json after-wal-checkpoint 一致）。`verification.json` 6,785 B、`pm_reply.txt` 4,381 B 非零。
5. **E1 检查覆盖**：`config/daily_chain.yaml` 在既有四表之外增量添加 `stock_lianban`(PROD trade_date, warning=1/critical=1)、`position_snapshot`(PROD snapshot_date, 1/2)、`position_snapshot`(SIM, 1/2)、`account_equity_daily`(SIM trade_date, 1/3)，既有 `freshness_thresholds` 未覆盖。
6. **E2 只读检测**：QA 独立重跑 `.venv/bin/python scripts/freshness_update.py`（脚本默认 read-only，无 `--auto-update` 分支见 L818-820）→ `{"mode":"read_only","stale":[],"n_stale":0}` exit=0，零写库。
7. **E5 受控写库机制**：脚本含写前 `db_snapshot.snapshot` + bounded verify + `db_snapshot.restore` 回滚、md5 before/after、审计 JSONL、`max_retries=3`/`retry_backoff_seconds=300`、`max_daily_writes=3` 熔断、`_proc_lock.acquire("daily_chain")`、`external_changes_verified` 未提供即拒写（L267-268）、`justified_exceptions` 需 PM 三读。live 系统级 timer：`is-enabled=enabled`、`is-active=active`、`FragmentPath=/etc/systemd/system/fusiontrader-freshness-update.timer`、`OnCalendar=*-*-* 21:45`、`Persistent=yes`、NextElapse=2026-12-10 21:45 CST。
8. **gate② 告警落文件**：`env | grep NOTIFY_CMD` = 0 命中；`data/daily_chain/alerts.jsonl` 244 行、`data/dsde289a/freshness_alerts.jsonl` 20 行，抽样 `dispatched=false`（未外发）。
9. **R1~R5**：新行系 carry-forward 已知持仓（qty/cost 保留）+ 真实 close 重算，无造数；`git diff --name-only -- src/indicators/ src/factors/` 零输出（无指标/清洗口径改动）；窗口段 `auto_update_run_20261210.json` 记 `no_stale` 零写库，gate 未满足段如实留痕。

**推断（基于事实的分析，非实测结论）**
1. `systemctl --user` 查 timer 显示 not-found/inactive 属**作用域误用**——unit 安装于系统级 `/etc/systemd/system/`，系统级 `systemctl` 实测 enabled/active 且 FragmentPath/OnCalendar/Persistent 正确，非部署缺陷。
2. gate3 目录内唯一 0 字节文件是备份主库伴随的 `.db-wal`（SQLite checkpoint TRUNCATE 后遗留），主备份文件非零且 `quick_check=ok`，属正常快照伴生物，非取证失败。
3. commit 后立即取 live-db md5 与写前相同是 WAL 未 checkpoint 所致；checkpoint 后 md5 变化且内容级对账（备份 vs 当前行数/原行/新行）成立，与 verification.json 的 scope_note 一致。
4. gate③ `external_changes_verified=true` 依据为用户确认（item #16 e249 / item #15 PM-1215），QA 按派单 §三只复核执行正确性，不重裁用户授权本身。

**未知（未实测/不在本单范围）**
1. QA 未独立重跑 `systemd-analyze verify`（引用 PM-1212 取证 + 独立核对 live `systemctl show` 状态）；未独立重跑 22 项 pytest（引用 `E4_pytest_recheck.txt`）。
2. restore 到临时目标后的独立 `quick_check` 在取证中明确标注「stopped after restore + query verification」，QA 未补跑全量 restore quick_check；但源备份 `quick_check=ok` 已独立复现。
3. 用户视觉确认（数据补齐后终验）属结案判据，非 R11 范围；本复核不代签 PM close。

---

## 一、功能与测试（E1/E2/E4~E6）

| 判据 | 结论 | 关键独立实测输出 |
|---|---|---|
| E1 检查覆盖扩展 | PASS | daily_chain.yaml 三表/四 check 增量在位，分级阈值 1/2、1/2、1/3、1/1，既有四表未覆盖 |
| E2 只读检测 | PASS | `mode=read_only stale=[] n_stale=0 exit=0`；脚本无 `--auto-update` 时不写库 |
| E4 gate③ carry-forward 终态 | PASS | PROD MAX=2026-12-09 rows=3；sh.600000 qty=4600/cost=11.021603362787783 保留、close=10.32 真实、pnl=-3227.375468823799 逐位重算；原两行零改动；trade_log after 12-08=0 |
| E5 受控写库机制 | PASS | 快照/回滚/md5/审计/重试 3×5min/熔断 3/次/proc_lock/gate fail-closed 均在代码与 live timer 状态中实证 |
| E6 取证 | PASS | 写前备份 md5=4b9ebef8… 与 verification.json 一致、quick_check=ok；当前 PROD md5=e7303825…；verification.json/pm_reply.txt 非零；0 字节仅 .db-wal 伴生物 |

**功能缺陷**：无阻断级缺陷。未发现写库越界、口径漂移或证据造假。

---

## 二、红线与约束（R1~R5 独立复核）

- **R1 无造数**：通过。新行是 carry-forward 已知持仓（quantity/cost 逐字保留）+ 真实 `stock_daily.close=10.32` 重算；`trade_log` 无 12-08 后事件；无默认值/示意值/新发明持仓。
- **R2 无 gate 绕过**：通过。`external_changes_verified` 未提供即 fail-closed（代码 L267-268 + 窗口段 `source_not_ready` 拒绝写入实证）；`proc_lock` 守并发；窗口执行 `no_stale` 零写库。
- **R3 口径未改**：通过。真实 close 重算、quantity/cost preserved；adj_factor 未引入第三套口径；`src/indicators/`、`src/factors/` 零改动。
- **R4 无清洗/填充逻辑改动、无验收判据改动**：通过。未改既有清洗/填充；`git diff --name-only -- src/indicators/ src/factors/` 零输出；派单判据未被改写。
- **R5 未成交/未执行如实登记**：通过。窗口段零写库段、gate③ 未满足拦截段均留痕（`auto_update_run_20261210.json`、`verification.json.scope_controls`、`freshness_alerts.jsonl`），未凑 `ok=true`。

**红线逐条（R1–R12 + R11.1）**：R1 通过 / R2 通过 / R3 通过 / R4 通过 / R5 通过 / R6 通过（N/A，无因子/试验变更）/ R7 通过（取证齐全可复跑）/ R8 通过（N/A）/ R9 通过（N/A）/ R10 通过（N/A）/ R11 通过（本报告独立产出，mtime 15:15 > 派单 15:09:02）/ R11.1 通过（首屏三要素齐 + 时序成立）/ R12 通过（系统线 DS 前缀正确）。**红线触碰：0 条；一票否决未触发。**
**约束逐条 C1–C8**：全部符合（技术栈/存储/指标模块/来源标记/验收口径未改；未引入规范外依赖）。**约束违反：0 条。**

**数据抽查**：QA 独立查 PROD/SIM 持仓快照全行 + 新行字段 + 备份逐行对照 + trade_log + stock_daily 真实 close（10+ 项），未发现填充/造数/回退填充。
**指标抽查**：指标目录零改动，未新增/单边更新指标。
**口径校验抽查**：新行 PnL 独立重算逐位吻合；备份原行逐字段未变；count 变化仅 `position_snapshot +1`。

**产品视角评审**：是否符合产品定义：是（新鲜度检测扩展 + 受控自动写库按方案 B 落地，告警 fallback 遵循用户裁定）；业界最佳实现对照：【适配】在线快照 + 有界校验 + 回滚 + 审计 + 熔断 + proc_lock，属受控写库常规范式；易用性/可用性：达标（timer 系统级 active，失败告警落文件，不静默失效）。

---

## 结论

**PASS（放行）** —— E1/E2/E4~E6 全过、R1~R5 全拒、红线 0 触碰、约束 0 违反；PROD carry-forward 新行经 QA 库内独立实测与写前备份逐行对账，真实 close 重算、原行零改动、无造数无 gate 绕过。

**披露项（不判 FAIL）**：
1. gate② 用户裁定「不接 Slack 外发」（NOTIFY_CMD 未配置，告警落 `data/daily_chain/alerts.jsonl` + `data/dsde289a/freshness_alerts.jsonl` 双文件 fallback）——按派单 §三为披露项。
2. gate3 目录 `.db-wal` 0 字节为 SQLite 快照伴生物，主备份非零且 quick_check=ok——非取证失败。

**观察（不阻断）**：QA 未独立重跑 pytest/restore 全量 quick_check，引用取证已核对；timer 的 `--user` 作用域查询 not-found 系作用域误用，系统级状态正常。
本复核**不代签 PM close**、不改索引/流水、不重裁用户 gate③ 授权；用户视觉确认（数据补齐后终验）属结案判据。

---

## 附录：命令与输出（独立实测原文摘录）

```
$ .venv/bin/python -c "…sqlite3 connect('file:data/fusiontrader.db?mode=ro',uri=True)…"
PROD_MAX ('2026-12-09', 3)
ALL_ROWS [[6,'2026-11-03','sh.600000',4600,11.021603362787783,11.458647642521184,2010.403686773645,'simulated'],
          [7,'2026-12-08','sh.600000',4600,11.021603362787783,10.27,-3457.3754688238027,'simulated'],
          [8,'2026-12-09','sh.600000',4600,11.021603362787783,10.32,-3227.375468823799,'simulated']]
REAL_CLOSE_1209 (10.32,)
RECOMPUTE -3227.375468823799 DB -3227.375468823799 MATCH True
TRADELOG_AFTER_1208 0
QUICK_CHECK ok
SIM_MAX ('2026-12-09', 90)

$ md5sum data/dsde289a/gate3_20261210/backup_…_144617.db data/fusiontrader.db
4b9ebef845402c79cab7e26211e8cdc6  …backup….db
e73038257fb9ca8e288022da6268b910  data/fusiontrader.db

$ .venv/bin/python -c "…backup read-only pragma quick_check + select position_snapshot…"
BACKUP_QUICK_CHECK ok
BACKUP_ROWS [[6,'2026-11-03',…,11.458647642521184,2010.403686773645,…],[7,'2026-12-08',…,10.27,-3457.3754688238027,…]]
BACKUP_MAX_COUNT ('2026-12-08', 2)

$ .venv/bin/python scripts/freshness_update.py     # 默认只读
{"mode":"read_only","stale":[],"n_stale":0}   exit=0

$ systemctl is-enabled fusiontrader-freshness-update.timer → enabled
$ systemctl is-active  fusiontrader-freshness-update.timer → active
$ systemctl show fusiontrader-freshness-update.timer -p FragmentPath -p OnCalendar -p Persistent -p NextElapseUSecRealtime
FragmentPath=/etc/systemd/system/fusiontrader-freshness-update.timer
OnCalendar=*-*-* 21:45:00   Persistent=yes   NextElapseUSecRealtime=Thu 2026-12-10 21:45:00 CST

$ env | grep -c NOTIFY_CMD → 0
$ wc -l data/daily_chain/alerts.jsonl data/dsde289a/freshness_alerts.jsonl → 244 / 20（抽样 dispatched=false）
$ find data/dsde289a/gate3_20261210/ -size 0 -print → …backup….db-wal（唯一 0 字节，伴生物）
```

**QA 改动文件清单**：新增本报告；追加台账 QA-252 回合；`data/dsqa253_freshness_readonly.json`（QA 只读复跑输出）。未改代码、未改交付件、未改索引/流水/卡片；未 commit/push（归 PM 结案人统一提交）。
