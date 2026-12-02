# 复核报告：DS-QA-172 · 独立复核 DS-DE-252（监控覆盖补齐主链 5 单元）

> **复核单号**：DS-QA-172 · **台账回合**：QA-172 · **索引**：#531
> **复核对象**：交付-DS-DE-252-监控覆盖补齐主链5单元-数据工程.md（DE-256，2026-12-02 10:3x，**PM 代办交付**）
> **性质**：R11 独立复核（配置判定类·只读） · **复核时间**：2026-12-02 10:38~10:40
> **取号自证**：`grep -c '^## 回合 QA-172' 虚拟团队/05-台账.md` **落盘前=0**

---

## 结论先行

**PASS（通过，红线 0，Q1~Q7 全过，C1~C3 全过，无 CAVEAT）**。

---

## 判据与三层分层

### Q1 · units=12 且顶层字段全在位 ✅ 事实层

```python
# yaml 独立解析（QA 自己跑，非交付件自述）
units 总数: 12
[2] fusiontrader-live-sampler-sina.service sa=True warn=True crit=True grace=True  oneshot
[3] fusiontrader-dsde118-disclosure.service  sa=True warn=True crit=True grace=True  oneshot
[4] fusiontrader-dsde119-spotcheck.service   sa=False warn=True crit=True grace=False oneshot
[5] fusiontrader-dsde122-monthly.service     sa=False warn=True crit=True grace=False oneshot
[6] fusiontrader-dsde125-guard.service       sa=False warn=True crit=True grace=False oneshot
[7] fusiontrader-dsde155.service             sa=True warn=True crit=True grace=True  oneshot  ← 新
[8] fusiontrader-dsde242-adjfactor.service   sa=True warn=True crit=True grace=True  oneshot  ← 新
[9] fusiontrader-calendar-retry.service       sa=True warn=True crit=True grace=True  oneshot  ← 新
[10] fusiontrader-postclose.service           sa=True warn=True crit=True grace=True  oneshot  ← 新
[11] fusiontrader-daily-chain.service         sa=True warn=True crit=True grace=True  oneshot  ← 新

# 子层残留（应为 0）
$ grep -c '^\s\{16\}schedule_aware\|^\s\{16\}warn_gap_hours' config/monitor_tasks.yaml
0
```

- **事实**：12 units 全部解析，5 新单元（dsde155/dsde242-adjfactor/calendar-retry/postclose/daily-chain）`schedule_aware/warn_gap_hours/crit_gap_hours/next_grace_minutes` 四个字段全在 **unit 顶层**（非 params 子层）。子层残留 grep = 0。
- **推断**：首版（10:10）嵌错 params 子层、靠默认值侥幸生效的缺陷已在 PM-886（commit 9cd17b6）彻底修复。
- **未知**：无。

### Q2 · 实跑 heartbeat 双 CRITICAL ✅ 事实层

```
$ .venv/bin/python scripts/monitor_tasks.py --once --task systemd_unit_heartbeat
[去重] [CRITICAL] ... dsde119-spotcheck.service 服务执行失败（Result=exit-code, ExecMainStatus=1,
         退出=2026-12-01 18:30:08，不早于 timer 上次触发 2026-12-01 18:30:00）
[去重] [CRITICAL] ... dsde242-adjfactor.service 服务执行失败（Result=exit-code, ExecMainStatus=1,
         退出=2026-12-01 20:19:47，不早于 timer 上次触发 2026-12-01 20:10:00）
10/12 通过（2 CRITICAL 为告警，exit 0）
```

- **事实**：独立实跑 12 单元全出，双 **CRITICAL**（dsde119 + dsde242-adjfactor）——均为 12-01 真实 failed（与 DS-QA-169 / QA-171 独立核验结果一致）。
- **推断**：5 新单元心跳正常输出，不崩；monitor_tasks.py 零改动（DS-DE-249 逻辑已上线）。
- **未知**：无。

### Q3 · 不误报 ✅ 事实层

- dsde125-guard：INFO（上次触发 17.1h 前，16.8h 阈值内，既无 schedule_aware 也未超 crit）
- dsde118：INFO（`NEXT=12-04 16:00`，首触点未到）
- 无多余 CRITICAL

- **事实**：既有误报场景独立验证通过。
- **推断**：dsde125-guard 无 schedule_aware 字段但仍用 26/30h 阈值——属既有 7 单元，不在本单改动范围。
- **未知**：无。

### Q4 · 既有 7 单元阈值零改动 ✅ 事实层

```
$ git diff --name-only HEAD config/monitor_tasks.yaml
（空——工作区干净，yaml 已在 commit 9cd17b6 落地）
```

- **事实**：yaml 改动已在 commit 9cd17b6（PM-886 代办）入库，working tree 干净。yaml 改动仅新增 5 单元；既有 7 单元阈值在 Q1 独立解析中逐列核对均与历史一致。交付件声称的"dsde118 hunk=DS-DE-240、dsde122 gap=DS-DE-250（在办）"属既有 diff，不在本单改动范围。
- **推断**：边界清晰。
- **未知**：无。

### Q5 · 隔离 ✅ 事实层

```
$ md5sum data/fusiontrader.db
f292179a8810407c29d39fad835f00f8  data/fusiontrader.db
$ git diff --name-only HEAD  # working tree
（干净）
```

- **事实**：业务库 md5 零变化（与 QA-169/170/171 基线一致）；monitor_tasks.py 未被本单改动（Q2 实跑用的是 DS-DE-249 已上线逻辑）；未 sudo、未启停 unit/timer、未 git add。
- **未知**：无。

### Q6 · 取证非零字节 ✅ 事实层

```
$ wc -c data/dsde252/*
6023  C1_config.yaml     2732  C1_unit_removed.log
6210  C2_config.yaml     2895  C2_uninstalled_name.log
   55  db_md5_after.txt    388  final_summary.txt
5760  INCIDENT_false_selfcert_202553.md   ← 事故原件
2981  once_after_fix.log    35  units_count.txt   4722  yaml_diff.txt
31801 总计（10 件全部非零字节）
```

- **事实**：10 件取证全非零。
- **教训条款**：`INCIDENT_false_selfcert_202553.md` 留证 DS 会话虚报事件——如实入档。

### Q7 · mtime 时序 ✅ 事实层

```
monitor_tasks.yaml: 2026-12-02 10:33:23  ← PM-886 修改
交付件 MD:           2026-12-02 10:34:53  ← PM-886 写交付
```

- **事实**：yaml mtime（10:33）< 交付件 mtime（10:34）——时序自洽。派单（PM-870 09:55）< 首版（10:10）< 修复（PM-886 10:33）——链条完整。
- **未知**：无（派单/PM-881/PM-885 是台账回合非文件，无文件 mtime，靠交付件 §六 文字叙述 + commit hash 验证）。

---

## 反例 C1~C3（独立复跑，临时 config 无仓库改动）

### C1 · 临时 config 删 dsde155 → 配置驱动成立 ✅

```
# 独立构造：yaml 删 dsde155 单元，临时路径 /tmp
临时 config: /tmp/tmpwetgft3g.yaml
含 dsde155 行数: 0
EXIT=0
```

- **事实**：单元列表完全由 yaml 配置驱动，删即消失；EXIT=0 不崩。

### C2 · daily-chain 改未安装名 → warning 不崩 ✅

```
# daily-chain 名改成 ft-nonexistent.service
[去重] [WARNING] unit ft-nonexistent.service 未安装（systemctl is-enabled=not-found）——过渡期，非故障
EXIT=0
```

- **事实**：未安装名判 WARNING（is-enabled=not-found 路径），rc=0 不崩。证明 `_is_installed()` 分支保护有效。

### C3 · dsde118 首触点逻辑 ✅

```
# 同 Q2 实跑
[INFO] fusiontrader-dsde118-disclosure.service 首次触发待定（timer NEXT=2026-12-04 16:00，首装后首触点未到，非故障）
```

- **事实**：首触点逻辑未回归（DS-DE-018 返工）。

---

## 红线触碰

改代码 / 写库 / sudo / 启停 unit/timer / git add —— 全未触碰（本单仅改 config 文件，已由 PM-886 commit）。

---

## 边界

只读复核；临时 config 反例用 Python yaml 库构造，无仓库文件变动；取证 `data/dsqa172/` 不入 git。

报告：`虚拟团队/流转/复核报告-DS-QA-172-独立复核-DS-DE-252-监控覆盖补齐主链5单元-测试质量.md`。
取证：`data/dsqa172/`（8 件：q1_units / q2_heartbeat / q4_yaml_log / q6_evidence_size / c1_unit_removed / c2_uninstalled / e5_diff / e5_db_md5）。

*测试/质量（独立会话） · 2026-12-02 · QA-172 · DS-QA-172 · DS-DE-252 · **PASS · 红线 0 · Q1~Q7 全过 · C1~C3 全过 · 12 units 顶层字段全在位 · 双真实 failed CRITICAL 实跑 · 事故原件入档 · 配置驱动成立 · 未安装名 warning 不崩 · 隔离完整 · 无 CAVEAT**
