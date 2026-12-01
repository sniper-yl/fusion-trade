# 派单：DS-DE-241 · 数据链第 5 件：挂链入口 timer + 停旧 timer 同批 + C-1 兜底告警接线 + fund_flow/market_judgement 进链

> **单号**：DS-DE-241
> **索引**：#500
> **台账回合**：PM-806
> **派发角色**：PM（系统线 · 兼产品）　**承接角色**：数据工程
> **任务性质**：新派单（每日数据链自动化·第 5 件/7，含第 3 件 C-1 遗留必答）　**立单时间**：2026-12-01
> **优先级**：P1（第 6 件观察 3 个交易日依赖本单；fund_flow/market_judgement 停更在链上收口）
> **前置**：第 3 件 DS-DE-239 已结案（#496，C-1 缺口转本单必答）；第 4 件已裁定消解（PM-806，无需批量回补）

---

## §零 前置状态核实确认

- [x] 白名单检查通过（非白名单任务）
- [x] 索引实行已读：#500 为新号，无同主题在办单
- [x] 台账最新回合已读：PM-805（DS-DE-239 结案）为当前水位
- [x] **DS-DE-241 三重核查**：台账/索引/文件 grep=0，无撞号
- [x] **段位匹配承接角色**：`DE` 段位 → 数据工程 ✅
- [x] pre_dispatch_check.sh EXIT=0

---

## §一 已核实事实（PM 12-01 实测，执行方复核）

| 事实 | 证据 |
|---|---|
| C-1 缺口：编排器到达戳等待分支只消费 CLI `--wait-timeout-sec`，**yaml `runtime.deadline_local: "21:30"` 声明无任何源码消费**，超时 `blocked_no_stamp` 静默返回不发告警 | `grep deadline_local scripts/run_daily_chain.py` → 仅 L11 docstring；等待分支 L292-302 |
| fund_flow 断更：MAX=11-27（11-30/12-01 两个交易日缺） | PROD 实测 |
| market_judgement：MAX=11-29（「11-27 事实视图」标注行非脏行），11-30 缺；**产出为 dsde222 系列一次性脚本**（dsde222_round2_realdata/fix_judgement_and_sim/ui_tables_and_indices），无幂等日更入口 | PROD 实测 + grep |
| market_snapshot MAX=11-27（8 行），dsde227-refresh 11-30 20:30 跑成功但 snapshot 未见 11-30 行 | PROD + journal 实测 |
| 现网 3 个 20:00-20:30 链相关 timer：dsde155（20:00，到达戳生产者）/ dsde227-refresh（20:30 派生表）/ postclose（20:30 选股信号），11-30 均正常跑完 | `systemctl list-timers` + journal |
| 第 4 件（回补 11-07~11-27）**已消解**：涨停三表/market_cap 已至 11-30、st_history 至 11-27 | PM-806 裁定 |

---

## §二 任务目标（四块，同批完成）

### R-1 C-1 兜底告警接线（第 3 件遗留，必答项）

`scripts/run_daily_chain.py` 到达戳等待分支：
1. 读取 `cfg["runtime"]["deadline_local"]`（21:30 本地时钟）计算剩余秒数作为等待上限（CLI `--wait-timeout-sec` 可覆盖）
2. **超 deadline 仍无戳 → `send_alert`（level=warning/critical 自定，含「到达戳未到 trade_date=X deadline=21:30」）后退出**，再返回 `blocked_no_stamp`
3. 实测证据：模拟无戳 + deadline 已过（可临时改 yaml 提前 deadline 到 +2 分钟窗口验证），alerts.jsonl/NOTIFY 通道可见兜底告警记录

### R-2 挂链入口 timer + 停旧 timer（同批，禁新旧并行）

1. 新增 `fusiontrader-daily-chain.timer`（建议 20:40，在 dsde155 20:00 之后——S0 检到达戳、S1 幂等确认日线、S2~S5 顺跑）+ service（oneshot，`run --once`，WorkingDirectory 仓库根，参照 DS-DE-227/231 单元模板）
2. **停/留清单（逐项给依据，装新与停新同一次交付）**：
   | timer | 处置 | 依据 |
   |---|---|---|
   | dsde155 20:00 | **留** | 到达戳生产者，链 S0 依赖 |
   | dsde227-refresh 20:30 | **停**（disable） | 链 S2 已覆盖同功能，禁双跑 |
   | postclose 20:30 | 停或并入（二选一给依据） | 若 S2 后加 `S6_postclose` steps 记录则停旧 timer；若暂保留独立 timer 则须错开时刻并说明理由 |
   | calendar-retry/spotcheck/guard/monitor/sina/118/122 | 留 | 链外功能（顾问 B 类纪律：独立任务不进链）|
3. 交付件附**触发时序图**（20:00→20:30/20:40→…各环节跑什么，无循环、无双写）
4. systemd 操作需 sudo 的：单元文件落 `data/dsde241/systemd_units/` + 命令清单交付（参照 DS-DE-231 先例，由用户执行安装）

### R-3 fund_flow + market_judgement + market_snapshot 进链

1. **fund_flow**：`config/daily_chain.yaml` 新增 S 步骤（幂等入口 `scripts/slde094_daily_ingest.py` 复核可否直用；不可则包一层薄壳）
2. **market_judgement**：dsde222 系列是一次性脚本——**本单不重写研判逻辑**，只把「当日事实行生成」收敛为幂等入口（薄壳或选现有可跑脚本），进链一个 step；11-29 视图行保留（有标注非脏行）
3. **market_snapshot**：并入 S2 派生步骤覆盖（dsde227_derived_refresh 是否已含——实测 11-30 无新行，需查明并修正）
4. 验收（顾问原话）：**连续两个交易日数据跟上**——本单交付时 11-30 缺口补齐（12-01 晚间链跑后 fund_flow/market_judgement/market_snapshot 至 12-01 为达标实证）

---

## §三 验收门槛

### §三-A 正向
- [ ] R-1：deadline 模拟实测——超时**发出兜底告警**（alerts 记录在案）
- [ ] R-2：daily-chain timer active；停旧清单逐项执行（`systemctl is-enabled` 前后对照）
- [ ] R-2：触发时序图交付，无双跑/无循环
- [ ] R-3：链跑后 fund_flow / market_judgement / market_snapshot 跟上 12-01（连续第 1 个交易日）；次日（12-02）复核第 2 日跟上
- [ ] 幂等：同日重复跑链不产生重复行
- [ ] 零异常写 PROD（仅链内各脚本既定业务写入）+ 原型 sha256 `b1988677…` 不变

### §三-B 负向用例
| # | 输入 | 期望 |
|---|---|---|
| N1 | 删当日到达戳 + deadline 已过跑链 | 兜底告警发出（非静默）——正是 C-1 修复的实证 |
| N2 | 停旧 timer 后当日手动再跑旧脚本 | 不报错但**记录为冗余执行**；链内 step 幂等，重跑无双写 |
| N3 | fund_flow 源不可用（模拟断网/空返回） | 如实 0 行 + note，**不造数不静默失败**（R1）|

---

## §四 执行约束

- ❌ 禁改 `fusiontrader-prototype.html`（sha256 冻结）；禁碰 monitor_tasks.py（判据修正归 DS-DE-240）
- ❌ **分钟线只检测不入库**（守门人 SL-265 裁定，S3 现状保持）
- ❌ 禁重写 market_judgement 研判逻辑（只收敛幂等入口）；禁造数（R1）；禁 gate/OOS/admission
- ❌ 装/停 timer 涉及 sudo 的：单元文件 + 命令清单交付，用户执行（DS-DE-231 先例）
- ❌ 禁用「N/N 通过」代替范围声明
- ✅ 可改：`scripts/run_daily_chain.py`（C-1 接线）/ `config/daily_chain.yaml`（steps 增补）/ 新增薄壳脚本

---

## §五 交付物与落点

| 交付物 | 落点 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DE-241-链入口timer与C1接线与两表进链-数据工程.md` |
| timer 单元 | `data/dsde241/systemd_units/fusiontrader-daily-chain.{service,timer}` + 安装/停用命令清单 |
| 取证 | `data/dsde241/`（C-1 模拟实测日志 + systemctl 前后对照 + 时序图 + 12-01 链跑产出 + 幂等验证） |
| 台账回合 | DE-241（数据工程自行追加） |

## §六 后续流程

交付 → PM 受理 → 粗评（独立复跑 N1/C-1 + systemctl 核对）→ **必派 R11**（含代码+调度变更）→ 结案评审；**第 6 件（观察 3 个交易日）自本单链跑首日起算**，观察记录归 PM 跟踪。

## §七 依据

- 顾问数据链方案第 5 件（停旧 timer 与挂新入口同批，禁新旧并行；验收=连续两个交易日跟上）
- DS-DE-239 结案 C-1 必答裁定（QA-154 发现 + PM-805 登记，索引 #496 备注）
- 第 4 件消解裁定（PM-806：11-07~11-27 回补已被 DS-DE-227+调度覆盖，实测至 11-30）
- DS-DEV-038 例外登记（fund_flow/market_judgement 补齐归本单）
- 公共条款 §八（DE→数据工程）

## §八 Git 结案提交锁定

① 协调线（结案人=PM）② 预取编号 PM 段最大+1（结案时定），锁定 2026-12-01 ③ 判据=§三 A/B 全过 + R11 通过 ④ 边界：`scripts/run_daily_chain.py`、`config/daily_chain.yaml`、薄壳脚本、`data/dsde241/`、交付件——逐项显式 add

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-DE-241（第 5 件，含 C-1 必答）*