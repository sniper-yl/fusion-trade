# 复核报告：DS-QA-201 · 独立复核 DS-DE-268（orchestrator 夹具单告警噪音隔离）

> **复核单号**：DS-QA-201 · **台账回合**：QA-201 · **索引**：#553
> **复核对象**：交付-DS-DE-268-orchestrator夹具单告警噪音隔离（DE-276，2026-12-05 12:35）
> **性质**：R11 独立复核（代码+状态文件核验类·只读） · **复核时间**：2026-12-05
> **取号自证**：`grep -c '^## 回合 QA-201' 虚拟团队/05-台账.md` **落盘前=0**（max=QA-200）

---

## 结论先行

**PASS_WITH_CAVEAT（通过，红线 0，四判据 4/4 成立 · CAVEAT 3 条，均不阻断）**。

核心机制（单一 alarm() 漏斗 + 动态判定 + fail-safe 主流）代码层与状态文件层双实证成立；迁移数据 22→5 与夹具流 17+注释完全吻合；幂等重跑实证在位。CAVEAT 集中在：迁移后 1 条夹具单告警（244 @05:18:12Z）落主流孤例、Q4 取证方式偏弱、§三.3「首行」措辞不精确。

---

## Q1 · 主流 244=0 / 0541=0，夹具流 17 条+注释行 ✅ 事实层

```
$ wc -l data/dsde268/alarm_before_migration.jsonl data/dsde268/alarm_after_migration.jsonl data/dsde268/alarm_fixture_after_migration.jsonl
  22 data/dsde268/alarm_before_migration.jsonl
   5 data/dsde268/alarm_after_migration.jsonl
  18 data/dsde268/alarm_fixture_after_migration.jsonl

$ grep -o '"task": "[^"]*"' data/dsde268/alarm_before_migration.jsonl | sort | uniq -c
     2 "task": "DS-DE-0541"
    15 "task": "DS-DE-244"
     2 "task": "DS-DE-267"
     2 "task": "DS-DE-268"
     1 "task": "DS-DEV-052"

$ head -1 orchestrator/v1/state/alarm_fixture.jsonl
# [DS-DE-268 migrated 2026-12-05T04:31:53Z] 以下 17 条自 state/alarm.jsonl 迁入（…来源单：['DS-DE-0541', 'DS-DE-244']…）
```

- **事实**：迁移前 22 条构成 = 244×15 + 0541×2 + 267×2 + 268×2 + 052×1；迁移后主流 5 条（052/267/268 真实巡检告警）；夹具流 18 行 = 1 注释 + 17 告警。与 DE 申报完全一致。
- **推断**：迁移按 §二.1 动态判定执行，条数口径（派单「244 累计 17 条」= 244 本体 15 + 同批夹具单 0541 的 2）成立。
- **未知**：无。

## Q2 · 再跑夹具测试 → 新告警只落夹具流 ✅ 事实层（代码+迁移后实况双证）

```
$ sed -n '152,162p' orchestrator/v1/orchestrator.py
def alarm(task_id: str, reasons: list[str]) -> None:
    dest = ("state/alarm_fixture.jsonl" if _is_fixture_task(task_id)
            else "state/alarm.jsonl")
    v1_write(dest, json.dumps({...}), append=True)

$ grep -n 'alarm(' orchestrator/v1/orchestrator.py
152:def alarm(...)   294: alarm(tid, res["reasons"])   313: alarm(tid, r)   353: alarm(tid, [...])
```

- **事实**：全部 3 个调用点（L294/313/353）经唯一 alarm() 函数，无旁路写入；`_is_fixture_task` 动态读 task json 的 `index_override`，标志常量 `FIXTURE_OVERRIDE_MARK = "tests/fixtures/"`（L163）；任务缺失/JSON 不可读 → fail-safe 主流（真实告警绝不漏出）。**迁移后实况佐证**：05:15:56~05:17:46 的 244×5 条、05:22:02 的 0541/052 各 1 条共 7 条新夹具告警全部落夹具流（现夹具流 25 行 = 1 注释 + 24 条）。
- **推断**：分流即时生效且持续工作；DE 的 /tmp 副本重放结论与代码路径一致。
- **未知**：无（/tmp 副本已清理，代码层+实况双证替代重放）。

## Q3 · 真实任务告警仍落主流 ✅ 事实层

```
$ cat orchestrator/v1/state/alarm.jsonl（主流 9 条，迁移后新增）
04:16:20 DS-DEV-052 / 04:22:28+29 DS-DE-267+268 / 04:29:53×2 / 04:56:27 DS-DE-268
05:18:12 DS-DE-244 ← 孤例（见 C1）
05:22:01/02 DS-DE-267+268 / 05:22:02 DS-DE-256（R11.1 真实告警）
```

- **事实**：非夹具任务（267/268/256/052）告警全部落主流；夹具流无真实任务告警混入。
- **推断**：分流方向正确，未误隔离真实告警。
- **未知**：05:18:12 孤例写入者无法从现存日志溯源（见 C1）。

## Q4 · 244 task json 与 hold 零改动 ⚠️ 事实层（取证偏弱）

```
$ git status --porcelain | grep 244
?? orchestrator/v1/tasks/done/DS-DE-244.json   ← 未跟踪文件

$ git diff orchestrator/v1/tasks/done/DS-DE-244.json
(空 — 但对未跟踪文件 git diff 恒为空，证据力弱)

$ stat -c '%y' orchestrator/v1/tasks/done/DS-DE-244.json
2026-12-05 13:22:02  ← 交付(12:35)之后，orchestrator 状态机写入痕迹
```

- **事实**：244 task json 为 git 未跟踪文件，「git diff=0」对该文件恒真、证据力弱；mtime 13:22 晚于交付，指向 orchestrator 状态机对 05:18 hold 的自动回写（`_resolved/DS-DE-244_20261205051813.md` 在 05:18:13 落盘），非 DE 迁移动作。
- **推断**：DE 未改动 244 task json 成立（迁移脚本只读写 alarm 文件），但取证方式未达「可证零改动」强度。
- **未知**：基线快照缺失，无法做内容级 diff。

## §三 口径差异登记核验

| # | DE 申报 | 独立核验 | 判定 |
|---|---|---|---|
| §三.1 | 17 条 = 244 本体 15 + 0541 2 | before 迁移构成实测一致 | ✅ |
| §三.2 | 052 task json 亦含夹具标志 | `"index_override": "tests/fixtures/索引样例-052待复核.md"` 实测在位 | ✅ 口径张力如实登记，处置权归 PM |
| §三.3 | task2 脚本首行 `rm -rf tasks state sessions` | 实际在 L12（非首行），内容属实；改用 /tmp 副本重放理由成立 | ✅ 措辞不精确（C2） |
| §三.4 | `_freshness_audit.py` 0 处读 alarm | `grep -c alarm scripts/_freshness_audit.py` = 0 | ✅ |

## 隔离

- 本次复核只读：未写 alarm 文件、未跑迁移脚本、未启停任何 unit、未 git add；orchestrator.py 改动为 DE 侧未 staged 状态（M），复核未触碰。
- 取证 `data/dsqa201/` 不入 git。

## 红线触碰

改状态机 / 写告警文件 / sudo / 启停 unit —— 全未触碰。

## CAVEAT 汇总

| # | 事项 | 影响 | 处置 |
|---|---|---|---|
| C1 | 迁移后 05:18:12Z 一条 DS-DE-244（夹具单）告警落主流，与「夹具单告警只落夹具流」表面冲突；同期其余 7 条新夹具告警均正确入夹具流；现存日志无法溯源写入者（疑为旧代码 orchestrator 进程实例未重启） | fail-safe 方向未破（真实告警零丢失），主流多 1 条夹具噪音；机制本身已实证正确 | 建议 PM 核 orchestrator 进程重启；如再现，查双实例 |
| C2 | DE §三.3 称脚本「首行 rm -rf」，实际在 L12 | 措辞不精确，实质（会清空 v1 现态）正确 | 登记不改 |
| C3 | Q4「git diff=0」对未跟踪文件恒真，证据力弱；244 task json mtime 13:22 有状态机回写痕迹 | 「零改动」推断成立但非可证强度 | 登记不改；如需强证可补基线 md5 |

## 取证清单实况（PM-892 纪律：原样贴）

```
--- 复核侧只读取证（落盘 data/dsqa201/）---
q1_before_after_lines.txt      q1_before_composition.txt
q2_alarm_func.txt              q2_call_sites.txt
q3_mainstream_now.txt          q4_git_status_244.txt
q4_mtime_244.txt               s3_claims_verify.txt
ls count: 8 / 5797 B
（另复用 DE 侧 data/dsde268/ 7 件 / 9,459 B 全非零，未重采）
```

*测试/质量（独立会话） · 2026-12-05 · QA-201 · DS-QA-201 · DS-DE-268 · **PASS_WITH_CAVEAT · 红线 0 · 四判据 4/4 · CAVEAT 3 条（C1 孤例待 PM 核进程 / C2 措辞 / C3 取证强度）· 隔离完整**
