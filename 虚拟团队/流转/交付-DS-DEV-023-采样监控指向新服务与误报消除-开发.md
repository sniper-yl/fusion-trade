# 交付：DS-DEV-023 采样监控指向新服务 + 消除周末/节假日误报

> **单号**：DS-DEV-023　**承接**：开发　**归属线**：协调线（系统线）
> **派单**：`派单-DS-DEV-023-采样监控指向新服务与误报消除-开发.md`（PM-657）
> **交付完成时间戳**：2026-11-27 21:40
> **台账回合**：PM-659（开发回合，自取号；已查水位：PM-658 为他人占用）

---

## 一、交付模板四项

```
【交付】
任务对应：DS-DEV-023 采样监控指向新服务 + 消除周末/节假日误报
线别：系统线（协调线）
改了什么：
  1) config/monitor_tasks.yaml     （3 处引用：oneshot 单元/timer、进程匹配、内存匹配）
  2) scripts/monitor_tasks.py      （3 处：新增日历判定 helper、oneshot 分支 schedule_aware、_dsde116 交易日常识）
  3) data/dsdev023/offline_cases.py + run_213714.log + real_single_213736.txt（证据，不入 git）
  4) 虚拟团队/流转/交付-DS-DEV-023-采样监控指向新服务与误报消除-开发.md（本文件）
怎么验收：见 §四（yaml 解析 / py_compile / 离线 12 条断言 / 真实单点只读）
自查结果：全过（12/12 断言 PASS，exit=0）
数据口径声明：未动任何数据清洗/填充逻辑；未写业务库；未改采样器、未改 data/dsde116 契约
指标来源声明：未涉及指标计算（只改监控侧判定，不调用 indicators/）
未成交/未执行记录：不涉及回测或信号；无
遗留/风险：见 §六（方案取舍 + 边界说明 + 7 条未覆盖场景）
```

---

## 二、R-3 方案选择：**方案 B（保留 gap 检查，改为与「最近一个应有触发时刻」比较）**

理由（三条，按优先级）：

1. **R-1 是必修项**：派单 §二 R-1 要求把 oneshot 条目指向 `fusiontrader-live-sampler-sina.service/timer`。方案 A 删除该 oneshot 条目，等于把新单元从监控里摘掉，与 R-1 冲突（§四-A 也要求「三处引用全部更新、旧名零命中」，需有新引用）。
2. **方案 B 的结构性正确**：星期一/节后误报的根因是「用固定阈值去猜 timer 的日历」。systemd 自己知道下一次应在何时触发（`NextElapseUSecRealtime`），拿它作基准就不必再为周末、节假日、日程变更逐个调阈值——阈值只留作 NEXT 不可用时的兜底。
3. **方案 A 不足以满足硬约束**：即便删掉 gap 检查，`l2:dsde116` 的「今日断链」判定用的是 **weekday-only** 的工作日粗判（`_is_trading_day`），国庆等**工作日假期**仍会在 09:31 后报 critical。派单 §二 R-3 硬约束「节假日（含 3 天以上长假）不得告警」对两个方案都成立，所以日历判定无论选哪个方案都必须补——这也是本单动了 `monitor_tasks.py` 的原因。

> ⚠️ **交付物边界说明（请 PM 确认）**：派单 §五/§七 的交付物清单只列了 `config/monitor_tasks.yaml`，但 §二 R-3 方案 B 明确写了「必要时读 `trade_calendar` 判断」——这只能在 `scripts/monitor_tasks.py` 内实现。本单据此仅改该文件的两条判定路径（oneshot 分支、`_dsde116`），**未改其他任务的 YAML 条目、未改其他 checker**。若 PM 认为越界，请当场叫停，我回退代码改动并改走方案 A。

### 三项改动的行为影响面

| 改动 | 生效范围 | 是否波及他人条目 |
|---|---|---|
| oneshot 分支加 `schedule_aware` 开关 | **仅** YAML 中显式写了 `schedule_aware: true` 的条目（当前只有新采样器一条） | 否。其余 oneshot（118/119/122/125）无此键，仍走原 gap 阈值，逐字未变 |
| `_dsde116` 交易日常识（读 `trade_calendar`） | `l2_business_metrics` 的采样契约判定 | 否，只影响该项；`_is_trading_day()` 本身**未改**（其他 check 行为不变） |
| YAML 3 处引用更名 | 采样器相关条目 | 否，其他条目未动 |

---

## 三、改动明细

### 3.1 `config/monitor_tasks.yaml`（3 处，旧名零命中）

```yaml
# ① L40-49（oneshot 单元）
- name: "fusiontrader-live-sampler-sina.service"
  kind: "oneshot"
  timer: "fusiontrader-live-sampler-sina.timer"
  schedule_aware: true        # 新增
  next_grace_minutes: 10      # 新增
  warn_gap_hours: 24          # 保留：仅 NEXT 不可用时兜底
  crit_gap_hours: 30

# ② L88-91（进程匹配，非必需）
- name: "SinaSampler"
  pattern: "live_sampler_sina.py"

# ③ L217-218（内存匹配）
- pattern: "live_sampler_sina.py"
  max_mb: 500
```

### 3.2 `scripts/monitor_tasks.py`（3 处）

**① 新增 `_trading_calendar_state()`（L182-209）**
读 `trade_calendar`（`mode=ro`）三态返回：`open` / `closed` / `unknown`。
日历口径与采样器 `live_sampler_sina.trading_calendar_state` 一致：**该日有行且 is_open=1 → open；在 [min,max] 覆盖内但无行 → closed（节假日即无行）**；库不可读或超出覆盖 → `unknown`。

**② oneshot 分支（`SystemdUnitHeartbeatChecker.check` 内，L368 起）**
```python
schedule_aware = bool(tc.get('schedule_aware', False))
if schedule_aware:
    next_raw = self._show(timer, ['NextElapseUSecRealtime'])[0]
    next_dt = self._parse_last_trigger(next_raw)
    grace_min = float(tc.get('next_grace_minutes', 10))
    if next_dt is not None and now < next_dt + timedelta(minutes=grace_min):
        # 下一次应触发时刻仍在未来 → 计划内空档（周末/节假日/夜间），info + passed
        ...  basis='next_elapse'
        continue
# 否则退回原 gap 阈值（critical/warning/info），details 标 basis='gap_threshold'
```
宽容 10 分钟用于避开「检查恰好撞上触发瞬间」的抖动，同时保证「NEXT 已过 10 分钟仍未触发」能报出来。

**③ `_dsde116`（L665-680）**
```python
cal_state = _trading_calendar_state(now, _resolve(self.params.get('prod_db', 'data/fusiontrader.db')))
is_td = _is_trading_day(now) if cal_state == 'unknown' else (cal_state == 'open')
if is_td and now > sample_cutoff:   # 交易日且已过 09:31
    if sample_date != today: → critical（断链）
```
`unknown`（日历不可读/未续期）**退回工作日粗判**——宁可多报，不静默放过。

---

## 四、验收结果

证据：`data/dsdev023/run_213714.log`（yaml+编译+离线 12 断言全文）、`data/dsdev023/real_single_213736.txt`（真实单点只读）

### §四-A 正向

| 项 | 命令 | 结果 |
|---|---|---|
| YAML 可解析 | `yaml.safe_load(config/monitor_tasks.yaml)` | **OK，tasks=8** |
| 语法编译 | `python -m py_compile scripts/monitor_tasks.py` | **OK** |
| 旧名零命中 | `grep -rn "dsde116-sampler\|dsde116_live_sampler" config/` | **0 命中** |
| 新名就位 | 同上 grep 新名 | L40 / L42 / L90 / L217 四处（单元+timer+2 处脚本名） |
| 离线跑一次监控、结构合法 | `python data/dsdev023/offline_cases.py` | **ALL PASS, exit=0**；CheckResult 七字段齐全（含 suppressed） |
| 真实环境单点只读 | 用真实 `systemctl` 跑该 unit 的 check（不启停） | `level=info passed=True`，`首次触发待定 NEXT=2026-11-30 09:30`；`is-enabled=enabled`、`ActiveState=active` |

### §四-B 反例（构造代码 = `data/dsdev023/offline_cases.py`，运行输出 = `run_213714.log`）

| # | 构造 | 期望 | 实测输出 |
|---|---|---|---|
| **R1** | 周一 `2026-11-30 09:00`，LAST=`Fri 11-27 13:00`，NEXT=`Mon 11-30 09:30` | 不告警 | **PASS** `info`，`basis=next_elapse`，gap=68.0h（旧口径同输入 → `critical`，见 A1-对照） |
| **R2-a** | 长假后首日 `2026-10-08 09:00`，LAST=`Wed 09-30 13:00`，NEXT=`Thu 10-08 09:30` | 不告警 | **PASS** `info`，gap=188.0h |
| **R2-b** | 节假日盘中 `2026-10-01 10:00`（日历无行=closed），样本=09-30 | 不告警 | **PASS** `['info','info']`；对照（日历不可读→unknown）→ `critical l2:dsde116_stale`（证明未静默降级） |
| **R3** | 交易日 `2026-11-30 09:35`，当日无样本 | 必须告警 | **PASS** `critical`，`l2:dsde116_stale`，message=「今日断链…最新样本 2026-09-30」 |
| **R3'** | 交易日 09:35，**从无任何样本文件** | 必须告警 | **PASS** `critical`，`l2:dsde116_zero_sample`（对应错题本 E-01：全失败不写契约 → 看得见） |
| **R4** | 交易日 `2026-11-30 10:00`，只有 2/3 票有样本 | 必须告警 | **PASS** `warning`，`l2:dsde116_coverage`（2/3 < 100%），且无 critical |
| 补充 | 真故障：交易日 `10:30`，NEXT(09:30)+10min 已过仍未触发 | 必须告警 | **PASS** `critical`，`basis=gap_threshold`，gap=69.5h |
| 补充 | 周日 `2026-11-29 10:00` | 不告警 | **PASS** `['info','info']` |

> 说明：A1-对照（去掉 `schedule_aware` 后同输入仍 `critical`）与 B1-对照（日历不可读仍 `critical`）是为了证明**「不误报」来自新判据而不是把告警关掉了**。

---

## 五、未覆盖场景清单（错题本 E-03）

| # | 未覆盖场景 | 影响 / 处置 |
|---|---|---|
| 1 | **窗口级缺口**：09:30 采样成功、13:00 采样失败 → 当日不告警，直到下一交易日 09:31 才报 | 现有 `_dsde116` 只判「当日是否有样本」，不判「两个窗口是否都跑了」。属新增能力，本单不做（§二 未要求） |
| 2 | **systemd 不可用**（DBus 异常 / `systemctl show` 返空）→ NEXT 为空 → 退回 gap 阈值 | 未构造。最坏表现：周一回退成旧口径误报，不会漏报 |
| 3 | **日历未续期**（2027-01-04 起，`trade_calendar` max=2026-12-31）→ `unknown` → 退回工作日粗判 | 届时节假日仍会误报；依赖 DS-DE-213 日历续期，非本单范围 |
| 4 | **时钟跳变**（NTP 回拨、时区变更）下的 `now < next_dt + grace` 比较 | 未测 |
| 5 | **真实 09:30 首触发的端到端行为**（进度/样本/心跳一起看） | 未验，由 §六 真实验收（11-30 09:35）覆盖 |
| 6 | `next_grace_minutes` 的**边界**（恰好 10 分 00 秒、9 分 59 秒） | 未逐秒测，只覆盖「已过 60 分钟」与「未到」两端 |
| 7 | **旧 timer 是否已 disable**（若新旧双跑会重复采样） | 本单不改 systemd（§三 禁止），仅确认新 timer `enabled/active`；旧单元状态需 PM 另行核实 |
| 8 | `process_alive` / `memory_usage` 两条新 pattern 的**真实命中** | 未验：采样器为短进程，验收时须在运行窗口内观察 |

---

## 六、遗留 / 风险

1. **方案 B 依赖 `NextElapseUSecRealtime` 可用**：不可用时退回旧阈值（周一/节后仍会误报一次）。已在 §五-2 登记。
2. **`_dsde116` 覆盖用「最近样本日」而非「今日」**：节假日/开盘前它展示的是上一交易日覆盖率，属既有语义，本单未改（改了会影响误报口径）。
3. **边界越界提醒**：本单改了 `scripts/monitor_tasks.py`（§五/§七未列），理由见 §二 说明，请 PM 裁定是否接受。
4. 未 `git add`、未写业务库、未启停 systemd、未改采样器、`expected_stocks` 仍为 3。

---

## 七、编号水位（本回合后）

DS-DEV 023 已交付（024 已交付，025 预留）｜DS-QA 121（122–124 预留，本单 R11 = **DS-QA-127**）｜PM **659**｜索引 444（主表归 PM）。

---

*开发 · 2026-11-27 21:40 · PM-659 · DS-DEV-023*
