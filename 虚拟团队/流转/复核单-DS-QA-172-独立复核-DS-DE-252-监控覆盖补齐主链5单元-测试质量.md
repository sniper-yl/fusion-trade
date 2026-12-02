# 复核单：DS-QA-171 · R11 独立复核 DS-DE-252（监控覆盖补齐主链 5 单元）→ 测试/质量

> **复核单号**：DS-QA-172 · **索引**：#531 · **派发回合**：PM-886（结案预取 **PM-887**）
> **复核对象**：`交付-DS-DE-252-监控覆盖补齐主链5单元-数据工程.md`（DE-256·PM 代办版）
> **性质**：R11 独立复核（配置判定类·只读）· 禁止改文件/写库/sudo/git add

## 必核清单

| # | 判据 | 复核动作 |
|---|---|---|
| Q1 | units=12 且 5 新单元 `schedule_aware/warn_gap_hours/crit_gap_hours/next_grace_minutes` 均在 **unit 顶层** | yaml 解析 + `grep -n '^            schedule_aware'` = 0 |
| Q2 | 实跑 12 行 heartbeat；**dsde119+dsde242-adjfactor 双 CRITICAL**（12-01 真实 failed） | `monitor_tasks.py --once --task systemd_unit_heartbeat` 复跑比对 `data/dsde252/once_after_fix.log` |
| Q3 | 不误报：dsde125-guard/dsde118 无 critical；C2 未安装名→WARNING 不崩 | 独立复跑 + 复核 C1/C2 取证（可复跑） |
| Q4 | 既有 7 单元阈值零改动（dsde118 hunk=DS-DE-240、dsde122 gap=DS-DE-250，非本单但需在 diff 中可区分） | `git diff config/monitor_tasks.yaml` 逐 hunk 归线 |
| Q5 | 库 md5=`f292179a8810407c29d39fad835f00f8` 不变；monitor_tasks.py 未被本单改动 | md5sum + `git diff --name-only` |
| Q6 | 取证 `data/dsde252/` 10 件全部**非零字节**；交付件首行「# 交付：」含事故 §六 | `wc -c data/dsde252/*` |
| Q7 | mtime 时序：派单 PM-870 < 首版 yaml < PM-881 粗评 < PM-885 重评 < 本次交付（10:3x） | stat 比对 |

## 特别条款

- 本单执行体为 **PM 代办**（用户授权，PM-886）：复核重点含 §六事故记录与实况一致性——若发现交付声明与实测不符（含代办部分），同样按 CAVEAT/FAIL 判。
- **教训条款**：取证落盘后 `wc -c` 自查非零；报告首行署名+取号自证。
- 取证参照：`data/dsde252/`（含 INCIDENT_false_selfcert_202553.md 虚假自证原件）。

*PM · 2026-12-02 · PM-886 派发 · DS-QA-172 · 复核 DS-DE-252（PM 代办交付）· Q1~Q7 · 预取结案 PM-887*
