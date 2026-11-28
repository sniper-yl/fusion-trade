# 复核报告：DS-QA-130 独立复核 DS-DE-215（数据质量两项核查）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-215（索引 #447，交付 DE-201，2026-11-28 10:20）
对应复核单：复核单-DS-QA-130-独立复核-DS-DE-215-数据质量两项核查-测试质量.md（PM-680，mtime 2026-11-28 12:18:15）
本报告 mtime：见 §一.1（晚于复核单）
复核范围：复核单 §二 A–E + §三 必答三问；结论按「事实 / 推断 / 未知」分层
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行，结案前须 R7 更正 2 处）。红线触碰 0 条；只读合规成立。**

| 项 | 结论 | 分层 |
|---|---|---|
| fund_flow 入库管道断（无常态日更链路） | **成立**，独立复现 | 事实（单批次 + 无 timer/cron/unit/安装项） |
| 源端整体是否出数 | **交付写"非源端停更"越界**；我独立复测得**样本票 000001 更新至 11-27** | 样本=事实；全市场=未知 |
| 11-23 仅 69 行（半截日） | 数值成立；成因为推断 | 事实（69 行）/ 成因=推断 |
| dsde125 两项 ALERT | **真 ALERT，非误报**；三项判据独立复算全 false | 事实 |
| data_asset_health 4 项 ALERT 定性 | 3 误报 + DA-STR-12 真缺失，**全部独立复现** | 事实 |
| 只读零写库 | **成立** | 事实（DB mtime 00:17:23 前后不变；0 写语句） |
| **CAVEAT-1** | 交付 E8「端点被空响应拒绝」**不可复现**：同一端点现 http=200、返回 klines 至 11-27 | 须 R7 更正 |
| **CAVEAT-2** | §1.2 标题「（非源端停更）」与 §1.3/§四「未知」**自相矛盾**；且 §1.2 第 3 条把"半截日成因"写成事实口吻 | 须 R7 统一分层 |

---

## 一、A 三机械

### 1. mtime 时序

```bash
$ ls -l --time-style=full-iso 虚拟团队/流转/复核单-DS-QA-130-*.md 虚拟团队/流转/交付-DS-DE-215-*.md
-rw-rw-r-- 1 super super 4605 2026-11-28 12:18:15 复核单-DS-QA-130-...md
-rw-rw-r-- 1 super super 5906+ 2026-11-28 10:10:02 交付-DS-DE-215-...md
```

本报告首次落盘 mtime = **2026-11-28 12:46:31**（晚于复核单 12:18:15；后续校订仅顺延）。

### 2. 首屏署名

首屏已写「产出会话：测试/质量（独立会话，首次）」+ 复核对象 + 对应复核单，无代写。

### 3. 可复跑证据

- 库内复算脚本：`/tmp/dsqa130/sqlcheck.py`（全部 `mode=ro`，见 §二 B1/B4/B6）；
- 命令与原始输出：本报告逐条内嵌；交付证据文件 `data/dsde215/evidence-DS-DE-215-20261128.txt`（5,906 B，mtime 10:10:02）比对一致；
- 端点复测：`curl` 单次只读，响应存 `/tmp/dsqa130/fflow.json`（不入库）。

---

## 二、B 独立取证（6 组，均不引用交付件结论）

### B1 fund_flow 日期范围 / 末日行数 / 批次分布

```python
c = sqlite3.connect('file:data/fusiontrader.db?mode=ro', uri=True)
```

```
[B1-1] MIN/MAX/COUNT = ('2026-05-11','2026-11-23',166603)
[B1-2] 2026-11-23=69  11-20=1388  11-19=1388  11-18=1389  11-17=1389  11-16=1389  11-13=1389  11-12=1389
[B1-3] ingested_at 批次：('2026-11-23T15:49:20', 166603, '2026-05-11','2026-11-23')  ← 全表仅 1 批
[B1-5] 交易日历 11-24/25/26/27 is_open=1（4 个交易日）
```

与交付 E1–E5 一致；`workday_lag=4` 计算正确。

### B2 无 fund_flow 定时器 / cron / 单元 / 安装项

```bash
$ systemctl list-timers --all --no-pager | grep -iE 'fund|slde094|slde095|adj'   → （无）
$ crontab -l                                                                     → no crontab for super
$ grep -rliE 'fundflow|fund_flow|slde094' /etc/systemd/system/                   → （空）
$ grep -nE 'fund|slde094|slde095' scripts/systemd/install_all_units.sh           → （空）
```

`config/monitor_tasks.yaml` L147 的 `"data/slde094"` 只是 `log_error_rate` 的日志目录，**不是调度**。→ 交付"无常态日更链路"成立（事实）。

### B3 监控阈值与滞后

```bash
$ sed -n '186,189p' config/monitor_tasks.yaml
        - table: "stock_l4_fund_flow_eastmoney"
          db: "data/fusiontrader.db"
          date_column: "trade_date"
          max_age_days: 3
```

实际 lag=4 > 3 → 真信号。交付引 L186-189 准确。

### B4 dsde125 三项判据独立复算（2026-11-28）

```
stock_daily MAX = 2026-11-27
stock_daily 中 adj_factor 非空 MAX = 2026-11-25
2026-11-27 当日：总数 5219，adj 非空 0 → 非空率 0.0
post_close_daily_factors（实时库 data/store_sys_realtime.db，mode=ro）MAX = 2026-11-26，16,372 行
→ ① a_side=false ② b_side=false ③ nonnull=false（三项全 false）
```

判据原文核对 [dsde125_integrity_guard.py](file:///home/super/workbuddy/fusion-trade/scripts/dsde125_integrity_guard.py#L48-L87)：`af_max==sd_max`、`rt_max==sd_max`、`rate>=NONNULL_RATE_MIN(0.99)` —— 与交付 E11 转述**逐字一致**，非转抄错误。11-27 快照 `checks={a:false,b:true,nonnull:false}, status=ALERT` 亦与 `data/dsde125/guard_log/latest.json`（mtime 11-27 23:29:33）逐字段一致。

### B5 回补窗口硬编码 / 无 adj timer / guard 日程

```bash
$ grep -n 'MAIN_WIN_START' scripts/dsde200_backfill_adjfactor_routeA.py
57: MAIN_WIN_START, MAIN_WIN_END = "2026-11-21", "2026-11-25"
$ systemctl cat fusiontrader-dsde125-guard.timer  → OnCalendar=*-*-* 17:30:00
$ systemctl cat fusiontrader-dsde155.timer        → OnCalendar=*-*-* 20:00:00
```

无 adj 回补 timer（B2 已覆盖）。交付 E12 准确。

### B6 资产台账锚点逐项核对

```
台账 data/底座-数据资产台账.json：
  L226/L250  DA-CMN-09/10  path="D:/new_tdx/T0002/hq_cache/base.dbf"
  L373       DA-STR-06     glob="D:/new_tdx/vipdoc/*/fzline/*.lc5" expected=9605
  L517       DA-STR-12     path="data/de043/margin_em_full_daily.parquet"
实测（只读，含 AGENTS.md §一 声明的外部通达信目录）：
  /home/super/tdx_data/new_tdx/T0002/hq_cache/base.dbf 存在，3,869,035 B（11-25 09:36）
  /home/super/tdx_data/new_tdx/vipdoc/**/fzline/*.lc5 = 9,635 个（> 9,605）
  库内 stock_industry=5,667 行、industry_tree=568 行
  data/de043/ 不存在；库内 margin 类表 = 0
```

→ 3 项误报（Windows 锚点未随迁移更新）+ DA-STR-12 真实缺失，**与交付定性完全一致**。

---

## 三、C 结论链反查

| # | 检查 | 结论 |
|---|---|---|
| C1 | 「无常态日更链路」是否只凭"无 timer"推断？ | **否**。已查 cron / /etc/systemd/system / 安装脚本 / 仓库脚本；唯一残留是脚本实体（`scripts/slde094_*.py`）与 yaml 日志目录引用，均非调度。缺口＝Windows 侧计划任务未查（本机无 Windows，交付已列为未知）。 |
| C2 | 「源端未停」是否被误写成结论？ | **是，存在越界**：§1.2 标题「根因结论：入库管道缺口（**非源端停更**）」与正文「结论：管道断，**不是源端停**」；而 §1.3/§四 又写"未查证·待核"。同一文件自相矛盾，违反"推断不得写成事实/未知不得写成结论"。→ **CAVEAT-2** |
| C3 | 「11-23 半截日」有无证据？ | 69 行为事实；"收盘前回补导致半截"为推断，原始目录 `data/slde094/raw` **确认不存在**（无法复算）。交付 §四已列为推断，但 §1.2 第 3 条以事实口吻表述 → 同属 CAVEAT-2（表述层）。 |
| C4 | dsde125 判据是否取自代码原文？ | **是**。代码 L48-87 与交付 E11 逐字一致（我已独立读码）。 |
| C5 | `suppressed=true` 是否属实、是否与 DE-214 一致？ | **属实**。`monitor_20261128.jsonl` 该表 CRITICAL 行 `suppressed=True, workday_lag=4`；11-27=160 行、11-28=153 行（截至本回合）。与 DE-214「心跳间隔内抑制、不静默」一致。 |

### 附：源端端点复测（新增独立证据，直接影响 C2）

```bash
$ curl -sS 'https://push2his.eastmoney.com/api/qt/stock/fflow/daykline/get?lmt=0&klt=101&secid=0.000001&fields1=f1,f2,f3,f7&fields2=f51,...' -o /tmp/dsqa130/fflow.json
http=200
klines=120  first=2026-06-04  last=2026-11-27
tail dates=['2026-11-20','2026-11-23','2026-11-24','2026-11-25','2026-11-26','2026-11-27']
```

**事实**：本回合该端点可达（200）且返回 120 条日线资金流，末日期 **2026-11-27**（样本票 000001 平安银行）。
**推断**：源端至少对样本票仍在出数；全市场出数性未抽样验证，不能外推。
**未知**：交付 10:20 时点探测失败的成因（时段/IP/UA/限流均可能）；全市场覆盖与最新可用日。

> 由此：交付 E8「该 API 端点在当前网络被空响应拒绝」**不可复现**（CAVEAT-1）；同时它 §1.2 的「非源端停更」在**方向上**被我的样本证据支持，但当时交付**没有该证据**，属"未证即断"。

---

## 四、D 只读性与范围

| # | 检查 | 证据 | 判定 |
|---|---|---|---|
| D1 | 生产库 mtime 前后不变 | `stat data/fusiontrader.db` → `4045877248  2026-11-28 00:17:23`（交付 10:20 核查后仍为 00:17:23） | ✅ 零写库 |
| D2 | SQL 全 `mode=ro`、无写语句 | 证据文件 `grep -icE 'INSERT|UPDATE|DELETE|CREATE TABLE|DROP '` → **0**；E1 命令含 `?mode=ro` | ✅ |
| D3 | 配置/单元零改动 | `git status --porcelain -- config/ scripts/systemd/install_all_units.sh data/systemd/` → **空** | ✅ |
| D4 | 未销号/未改阈值/未代写复核报告 | 阈值仍 `max_age_days: 3`；`grep -rl '产出会话：数据工程' 复核报告-*.md` → **0** | ✅ |

---

## 五、E 建议可执行性

| # | 检查 | 结论 |
|---|---|---|
| E1 | 建议是否附依据 | P0 附入库批次/无调度（E3/E6）；P1 附注册表 notes（E4）；P2 附阈值 L186-189 + `suppressed=true`；dsde125 附回补窗口 L57 与判据 E11；资产附锚点 L226/250/373/517 | ✅ |
| E2 | 是否明确"不建议调阈值掩盖"且未实改 | §1.4 P2、§2.3「不建议改判据或降阈值」；D3 实测零改动 | ✅ |
| E3 | 未知项是否列全 | §四 列 6 项：源端出数、11-23 成因、手工未入库、因子表 11-27 原因、DA-STR-12 迁移、Windows 侧任务 | ✅（覆盖复核单 5 项 + 1 项补充） |

---

## 六、必答三问

1. **「管道断、源端未停」证据够不够？源端能否说"未停"？**
   - 管道断：**够**（单批次 + 无任何调度，我独立复现）。
   - "源端未停"：交付**不能说**，它却写了"非源端停更"（CAVEAT-2）。我本回合独立复测仅能证明**样本票更新至 11-27**，全市场仍为**未知**——正确表述应为「入库管道断；源端出数性：样本票已更新，全量未验证」。
2. **dsde125 两项 ALERT 是真缺口还是判据/日程问题？**
   - **真缺口**。三项判据我独立复算全 false（adj 11-25 vs 日线 11-27；因子表 11-26 vs 11-27；最新日非空率 0）。17:30 guard 早于 20:00 入库只是次要日程观察项，不改变根因。
3. **这份核查有没有任何一处写库或改配置？**
   - **没有**。DB mtime 00:17:23 前后一致、证据 0 写语句、config/单元工作区零改动、无代写复核报告。

---

## 七、红线与约束

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 禁造数 | 通过 | 只读；缺值 NULL 未填充；端点探测不落库 |
| R2/R3/R6/R8/R9/R10 | 不适用 | 无回测/策略/因子/开仓 |
| R4 指标共用 | 通过（未触） | 无 `indicators/` 改动 |
| R5 双管线 | 不适用 | 单管线期 |
| R7 更正注记 | 通过（本单无原文改写）；**建议**对 E8/§1.2 追加更正注记 | — |
| R11 独立复核 | 通过 | 本报告由测试/质量独立产出 |
| R11.1 三要素+mtime | 通过 | 见 §一 |
| R12 | 不适用 | 系统线 `DS-DE-215` |

| 约束 | 判定 |
|---|---|
| C1 技术栈 | 符合（无新增依赖） |
| C2 存储口径 | 符合（SQLite + 本地文件） |
| C3/C4/C5/C6 | 不适用 |
| C7 降级显式告知 | 符合（`suppressed` 与告警日志如实落盘） |
| C8 依赖 | 符合 |

**数据抽查 / 指标抽查 / 口径校验抽查**：本单为只读核查交付，无新落库数据、无指标计算 → 三项不适用；替代为 §二 B1/B4/B6 的库内逐项复算。

---

## 八、观察项（不阻断）

- **O-1 连报次数口径未注明**：交付称"连续 271 次 lag=4"，我实测日志 11-27=160 行、11-28=153 行（截至 12:43）；未给统计截止时刻与口径，数字不可复算（不影响"持续告警"定性）。
- **O-2 证据引用文件名不精确**：E6 引 `自动化清单-2026-11-25.md`，实际文件名 `自动化任务清单-2026-11-25.md`，内容（SL-DE-094 已删除 / SL-DE-095 PAUSED）核对一致。
- **O-3 端点探测方法脆弱**：单次 curl 失败即判"被拒"证据不足；建议后续探测加 UA/重试/时段与多票抽样。
- **O-4 实时库读取需 busy timeout**：我首次读 `store_sys_realtime.db` 遇 `database is locked`，`timeout=30` 后成功；提示后续只读脚本应显式设超时。

---

## 九、结论与前置

**PASS_WITH_CAVEAT** —— 主线结论（管道断、dsde125 真 ALERT、3 误报+1 真缺失、只读零写库）全部独立复现成立；但须在结案前完成两项 R7 更正（不删原文）：

1. **CAVEAT-1**：更正 E8/§1.3「端点被空响应拒绝」为「探测失败·当时不可复现」；并补本回合复测事实（http=200、klines 120 条、末 11-27、样本票 000001）。
2. **CAVEAT-2**：统一分层——§1.2 标题与结论删去/限定「非源端停更」，改为「入库管道断（源端出数性：样本票已更新、全量未知）」；§1.2 第 3 条半截日成因标注为推断。

---

## 十、边界自证

- 未改代码/配置/库；未拉数入库；未销号 ALERT；未调阈值；未启停 systemd；未 `git add`/`commit`/`push`；未创建/修改他人复核报告。
- 只读动作：SQL 全 `mode=ro`；端点 `curl` 单次 GET 仅落 `/tmp/dsqa130/fflow.json`；外部通达信目录仅 `ls/find` 计数（AGENTS.md §一 声明的项目数据路径）。
- 新增文件仅本报告 + 台账追加。

---

*测试/质量 · 2026-11-28 · DS-QA-130 · PASS_WITH_CAVEAT · 红线 0 · 结案前须 R7 更正 2 处（E8 取证不可复现 / §1.2 分层矛盾）*
