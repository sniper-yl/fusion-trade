# 派单：DS-DE-240 · 监控判据配置错误修正（stock_disclosure_schedule 新鲜度判据）

> **单号**：DS-DE-240
> **索引**：#497
> **台账回合**：PM-798
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：数据工程
> **任务性质**：新派单·缺陷修正（监控判据配置错误）　**立单时间**：2026-12-01
> **优先级**：P1（假警稀释真警，451 次抑制）

---

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单任务）
- [x] 索引实行已读：#497 为新号，无同主题在办单
- [x] 台账最新回合已读：PM-797（DS-DE-239 派单）为当前水位
- [x] 三源一致性确认：一致
- [x] **DS-DE-240 三重核查**：台账 grep=0 / 索引 grep=0 / 文件 grep=0，无撞号
- [x] **段位匹配承接角色**：`DE` 段位 → 数据工程 ✅（公共条款 §八）
- [x] pre_dispatch_check.sh EXIT=0

**派单人确认**：核查完成，三源一致，同意派单。
**派单人/时间**：PM / 2026-12-01

---

## §一 必读清单（按序）

1. `config/monitor_tasks.yaml` 第 177–192 行（`stock_disclosure_schedule` 的 `max_age_hours: 74` 与 thresholds）
2. `scripts/monitor_tasks.py`（新鲜度检查的实现与抑制逻辑：`_table_freshness` L560-636、`should_alert`/抑制 L1078-1190）
3. `scripts/dsde118_disclosure_scheduler.py` 与 `fusiontrader-dsde118-disclosure.timer`（确认真实调度周期）
4. `data/monitor/alert_state/alert_state_data_freshness_check_table_stock_disclosure_schedule.json`（现状：`last_level=critical, suppressed_count=453`）
5. 纲领/04（R1 禁造数、R11）、纲领/05 §四（R11 三机械 + 结案前三问）

---

## §二 已核实事实（供判断，执行方需复核一遍）

| # | 事实 | 证据 |
|---|---|---|
| 1 | `dsde118` 实际**每周五 16:00 跑一次**，不是周一三五 | `systemctl cat fusiontrader-dsde118-disclosure.timer` → `OnCalendar=Fri *-*-* 16:00:00`，Description「每周五 16:00」 |
| 2 | 判据配 `max_age_hours: 74`，注释写「周一三五 16:00，最长 72h + 缓冲」，**与实际调度不符** | `config/monitor_tasks.yaml` L180-181 |
| 3 | 后果：每到**周二开始必然报 critical**，已抑制 453 次 | `alert_state_...stock_disclosure_schedule.json`：`last_level=critical, suppressed_count=453` |
| 4 | 假警稀释真警 → 真实断更无法识别 | 逻辑推论 |
| 5 | `stock_l4_fund_flow_eastmoney` 的 `max_age_days: 3` 已正确触发 warning（抑制 271 次），**这条是真警，不要一起改** | 派发指令明示 |
| 6 | `rt_write_delta` 当前 critical、抑制 6 次 | 需在交付件明确结论：真警 or 配置问题 |
| 7 | 通知通道 `NOTIFY_CMD` **未配置**（env 空）→ 未配置则仅落文件 | `scripts/monitor_tasks.py` L19/L1204、env NOTIFY_CMD 空 |

---

## §三 任务目标（三件事）

### R-1 修正 `stock_disclosure_schedule` 新鲜度判据（核心）

使其与「**每周五一次**」的实际调度一致（**考虑节假日顺延的缓冲**）：
- 现值 `max_age_hours: 74`（按周一三五口径 72h+缓冲）→ 改为匹配周五口径
- 建议口径：周五 16:00 跑一次，正常最长间隔 = 7 天 = 168h；加节假日顺延缓冲（如下一交易日顺延）→ **执行方须自行计算并给出准确值 + 依据**（如 `max_age_hours: 192` = 7 天 + 24h 缓冲，或按交易日历推导，写明计算过程）
- 注释同步更正（「周一三五」→「每周五」）
- **不改 monitor_tasks.py 逻辑，只改 yaml 判据**

### R-2 逐项核对其余表判据 vs 真实 timer 周期（找同类错误）

逐项核对 `config/monitor_tasks.yaml` 里**其余表**（`stock_daily` / `stock_l4_fund_flow_eastmoney` / `realtime_daily_snapshot` 及任何其他 freshness 表）的判据与**对应 timer 的真实周期**是否一致，**列出不一致清单**——同类错误大概率不止一处。

核对方法（交付件逐表给证据）：
- 该表由哪个脚本/入口写入 → 对应 timer 的 `OnCalendar`（`systemctl cat`）
- 判据 `max_age_hours`/`max_age_days` 与该周期是否匹配（不匹配→ 列入不一致清单 + 建议修正值）
- 已知参照：`stock_daily` 由 dsde155 每日 20:00 写入（判据 `max_age_days: 2` 滞后口径，需核对是否匹配）；`stock_l4_fund_flow_eastmoney` `max_age_days: 3` **已正确（真警，不改）**

### R-3 明确回答：告警被抑制后，是否存在送达通道？

**suppressed_count=453 意味着 453 次判定没有人工可见，这本身要有个结论。** 交付件必须明确回答：
1. `NOTIFY_CMD` 未配置 → 抑制后**是否还有任何送达通道**（人工可见路径）？
2. 抑制 + 无通道 = **453 次判定完全无感知**，这是否成立？
3. 给出结论 + 建议（如：是否需要配置 NOTIFY_CMD / 是否需要"抑制 N 次后强制可见"的升级机制 / 或明确"当前无送达通道，属已知缺口"如实登记）——**本单只给结论与建议，不实现通道**（实现归另单）。
4. `rt_write_delta` 当前 critical、抑制 6 次 → 明确结论：**真警 or 配置问题**（给依据）。

---

## §四 验收标准

| # | 判据 | 实测方法 |
|---|---|---|
| 1 | 修改后**在非周五的交易日跑一次** `monitor_tasks.py --once`，`stock_disclosure_schedule` **不再产生 critical** | 造非周五交易日（或直接核对判据生效），跑 `--once`，查该表 level |
| 2 | **`stock_l4_fund_flow_eastmoney` 仍能正常报 warning**（证明没把真警一起关掉） | 跑 `--once`，查该表 level=warning |
| 3 | 「判据 vs 实际周期」对照表交付 | 交付件含逐表对照 + 不一致清单（含证据 `systemctl cat` 输出） |
| 4 | 抑制送达通道结论明确 | 交付件 §R-3 明确回答 453 次是否无感知 + rt_write_delta 真警/配置结论 |
| 5 | 只改 yaml 判据，不改 `monitor_tasks.py` 逻辑 | git diff 仅 `config/monitor_tasks.yaml` |
| 6 | 零写 PROD（md5 前后一致）+ 原型 sha256 不变 | `md5sum data/fusiontrader.db` 前后；`sha256sum ui-prototype/...html` = `b1988677…` |

**判定**：六条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

### 负向用例（≥2 条）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 假装在周五（或核对周五仍应报） | 周五 16:00 后该表仍按周期正常判定（不因改阈值而永不报——**真断更仍要能报**） |
| R2 | `stock_l4_fund_flow_eastmoney` 数据停更 >3 工作日 | 仍报 warning（真警未被误关） |

---

## §五 交付物与落点

| 交付物 | 落点 |
|---|---|
| 修好的配置 | `config/monitor_tasks.yaml`（仅判据/注释改动） |
| 「判据 vs 实际周期」对照表（含不一致清单） | 交付件内表格 + 落 `data/dsde240/judge_vs_period_table.md` |
| 交付件 | `虚拟团队/流转/交付-DS-DE-240-监控判据配置错误修正-数据工程.md` |
| 取证 | `data/dsde240/`（`--once` 跑前后 level 对照 + `systemctl cat` 输出 + md5 before/after + 抑制通道结论） |
| 台账回合 | DE-240（数据工程自行追加） |

---

## §六 执行约束

- ❌ **禁改 `scripts/monitor_tasks.py` 逻辑**（本单只改 yaml 判据；逻辑缺陷另立单）
- ❌ **禁改 `fusiontrader-prototype.html`**（sha256 `b1988677…` 冻结基准）
- ❌ **禁写 PROD 库**（跑 `--once` 用 `mode=ro`，md5 前后一致）
- ❌ **禁把 `stock_l4_fund_flow_eastmoney` 真警一起关掉**（它是正确 warning，验收 §四.2 必须仍能报）
- ❌ **禁手写 SQL 造数**（R1 红线）
- ❌ **禁实现 NOTIFY_CMD 送达通道**（本单只给结论建议，实现归另单）
- ❌ **禁用「N/N 通过」代替范围声明**
- ✅ 可改 `config/monitor_tasks.yaml` 判据/注释
- ✅ 可跑 `monitor_tasks.py --once`（只读核查）

---

## §七 零越权边界

- 不判 gate / 不触 OOS / 不升 admission
- 不改 `indicators/`（R4）
- 不碰策略线任务表（5001–9999）
- 不代写复核报告（R11）
- 不改 monitor_tasks.py 逻辑、不实现通知通道

---

## §八 后续流程

1. 数据工程交付 → PM 受理检查（流程合规 + 三必答在位）
2. PM 粗评（独立实测 `--once` 非周五 disclosure 不 critical + fund_flow 仍 warning + 对照表 + 通道结论）
3. **必派 R11**（含判据实质裁定 → 适用 R11；改 yaml 影响监控判定，属阈值/判据实质裁定）
4. 结案评审 → 结案

---

## §九 依据

- 派发指令（2026-12-01）：修正 stock_disclosure_schedule 判据对齐周五调度 + 逐项核对不一致清单 + 抑制送达通道结论 + rt_write_delta 定性
- 已核实事实（§二，7 条）：timer `OnCalendar=Fri *-*-* 16:00`、yaml L180 `max_age_hours:74` 注释错、alert_state critical/453、fund_flow 真警 271、NOTIFY_CMD 未配置、rt_write_delta critical/6
- 验收（非周五不 critical + fund_flow 仍 warning）
- 公共条款 §八（单号归属 DE→数据工程）

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | DS-DE-* 系统线数据工程单，不触验证层/gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-798（本派单回合） |
| 预取结案编号 | 取号规则：PM 段最大号+1，只增不复用（结案时以实际最大为准） |
| 锁定时点 | 2026-12-01 |

### ③ 结案判据
- [ ] **非周五交易日 `--once`，stock_disclosure_schedule 不再 critical**（对应 §四.1）
- [ ] **`stock_l4_fund_flow_eastmoney` 仍报 warning**（真警未关，对应 §四.2）
- [ ] **「判据 vs 实际周期」对照表交付，含不一致清单**（对应 §四.3）
- [ ] **抑制送达通道结论明确 + rt_write_delta 定性**（对应 §四.4）
- [ ] 只改 yaml 不改 monitor_tasks.py（对应 §四.5）
- [ ] 零写 PROD + 原型 sha256 不变（对应 §四.6）
- [ ] R11 独立复核：☐ 通过
- **结案判定**：全部通过 → 结案放行提交

### ④ 交付物文件边界
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | `config/monitor_tasks.yaml` | 修改（判据/注释） | ☐ 属本单 |
| 2 | `虚拟团队/流转/交付-DS-DE-240-监控判据配置错误修正-数据工程.md` | 新增 | ☐ 属本单 |
| 3 | `data/dsde240/` | 新增（取证 + 对照表） | ☐ 属本单 |

> **边界声明**：结案提交仅覆盖上表文件；工作区其他未结案改动一律不纳入本次 commit。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-DE-240*