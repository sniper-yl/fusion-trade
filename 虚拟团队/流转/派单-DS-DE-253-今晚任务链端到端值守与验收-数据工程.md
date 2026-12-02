# 派单：DS-DE-253 · 今晚任务链端到端值守与验收（2026-12-02）

> **单号**：DS-DE-253　**索引**：#529　**台账回合**：PM-870
> **派发角色**：PM（系统线）　**承接角色**：数据工程（夜班值守）
> **任务性质**：**执行（值守 + 验收 + 故障处置；零代码改动）**
> **执行窗口**：**2026-12-02 19:50 ~ 21:30**（fundflow 视源端状态延至 22:30）　**优先级：P0**

---

## §零 前置

- [x] `pre_dispatch_check.sh DS-DE-253` EXIT=0；`DS-DE-253` 台账/索引 0；#529 空闲
- [x] 已确认今晚触发：dsde155 20:00 / adjfactor 20:10 / calendar-retry 20:30 / postclose 20:30 / daily-chain 20:40
- [x] 已知风险：adjfactor 修复版**首次自动运行**；postclose 新增 **adj≥5000 就绪门**（DS-DE-249，未就绪即 exit 1）
- [x] fundflow 现状：MAX(trade_date)=**2026-11-27**，11-30/12-01 **0 行**；回补监视进程**当前不在运行**

## §一 任务目标

对今晚链路做端到端值守，**确保主链跑通并留下可核验证据**；若任一环节失败，按 §三 runbook 现场处置并如实记录，不得造数、不得跳过就绪门。

## §二 范围

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | 20:00–20:15 观察 `dsde155`：exit 0、当日日线行数正常（参考 5,216±10），`_ready` 到达戳生成 |
| **R-2** | 20:10–20:25 观察 `dsde242-adjfactor`：exit 0；**当日 adj 非空 ≥ 5000**（重点：`--ignore-checkpoint` 是否生效、不得零写入）。失败则手动执行 `.venv/bin/python scripts/dsde242_adjfactor_daily.py --ignore-checkpoint` 并记录 |
| **R-3** | 20:30 观察 `calendar-retry`、`postclose`：postclose 必须 `[READY]`、`codes_count` ≈ 5,000+；若 `[NOT_READY]` → 先修 adj 再手动重跑 postclose（记录两次结果） |
| **R-4** | 20:40–21:30 观察 `daily-chain`：exit 0；run json 各 step 成功、无半截；S4 健康报告生成；**不得出现 S6_fund_flow** |
| **R-5** | 监控：`monitor_tasks.py --once --task systemd_unit_heartbeat` 对上述单元**无 critical**（若 DS-DE-252 已部署） |
| **R-6** | fundflow 恢复尝试：探测 `fflow` 端点；若可用，执行 `--target-dates 2026-11-30,2026-12-01 --resume`（必要时加 12-02），记录行数（5,212~5,220）、幂等与半截日结果；**不安装 timer** |
| **R-7** | 全过程留证：`data/dsde253/`（journal、run json、SQL 计数、时间戳） |

### ❌ 不做

- ❌ 不改任何代码（需改码立即停手报 PM）
- ❌ 不调低 5000 就绪门、不绕过、不造数、不插值
- ❌ 不安装/启停 timer、不 sudo（手动重跑脚本除外）
- ❌ 不写库（脚本自身正常写入除外）；禁全表 COUNT(*)（按 trade_date 范围）
- ❌ 不 `git add/commit/push`

## §三 故障处置 runbook（按序）

| 现象 | 处置 |
|---|---|
| adjfactor exit 1 | 查看 `data/dsde242/service.log`；手动 `--ignore-checkpoint` 重跑；仍失败 → 停，报 PM，**不得强行让 postclose 跑** |
| postclose `[NOT_READY]` | 不绕过；修 adj 后手动重跑 postclose；记录两次 codes_count |
| daily-chain 某 step 失败 | 保留 run json；仅重跑该链（不改 yaml）；连续失败 → 报 PM |
| fundflow 端点仍空响应 | 放弃本次回补，登记源端封禁证据；**不装 timer**，不留假数据 |
| monitor 报 critical | 记录 unit/Result/退出时间；与真实运行结果比对，区分真故障与配置误报 |

## §四 验收（命令+输出）

E1 主链 5 单元均 exit 0；E2 当日 stock_daily 行数、adj 非空数、`codes_count` 三数一致；E3 daily-chain run json 全 step 成功；E4 监控无 critical；E5 fundflow 明确结论（已补/仍封禁，含证据）；E6 三必答；E7 边界（零代码、零 timer 变更）。

**反例门槛**：C1 adj<5000 时 postclose **必须** exit 1（不得放行）；C2 fundflow 端点 000 时**不得**写 0 行成功；C3 重跑同一步骤行数不增（幂等）。

## §五 交付物 + 提示词

1. 交付件：`虚拟团队/流转/交付-DS-DE-253-今晚任务链端到端值守与验收-数据工程.md`（含逐步时间线、命令、数字、结论）
2. 取证：`data/dsde253/`（不入 git）
3. 台账：**DE-257**（`grep -c '^## 回合 DE-257'`=0）

```text
① 身份：FusionTrader 虚拟团队 · 数据工程（夜班值守）
② 任务：执行 DS-DE-253 —— 2026-12-02 今晚任务链端到端值守与验收
③ 性质：新派单（值守+验收，零代码改动）
④ 口径：以《派单-DS-DE-253-今晚任务链端到端值守与验收-数据工程.md》§一~§三 为限。按 20:00→20:10→20:30→20:40 顺序观察 dsde155 / adjfactor / calendar-retry / postclose / daily-chain；重点：adj 非空≥5000、postclose 必须 READY、daily-chain 全 step 成功且无 S6；失败按 runbook 手动重跑并记录，不得绕过就绪门/造数；fundflow 端点可用才回补 11-30/12-01，不装 timer；不改代码、不 sudo、不 git add。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-253-今晚任务链端到端值守与验收-数据工程.md；取证 data/dsde253/；台账 DE-257（grep 自证=0）。
```

## §六 后续

交付 → PM 粗评（按 E1~E7 + 数字核对）→ 结案（预取 **PM-873**）。本单零代码，免 R11；若值守中改了代码，自动转 R11 并报 PM。

## §七 依据

- `systemctl list-timers`（今晚触发时刻）
- DS-DE-249 交付（postclose 就绪门）
- DS-DE-247/248（adjfactor 修复、mktcap 收口）
- DS-DE-244 交付（fundflow R-3 阻塞、MAX=11-27）
- AR-068（资金流备源裁定：S1 同源 kline 降级 + S2 等解封）

## §八 Git 结案锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 预取结案 | ~~PM-873~~（已随 DS-DE-249 结案消耗）→ **改锁 PM-884** |
| 边界 | `data/` 不入 git；零代码；fundflow timer 不安装 |


---

## §九 PM 确认（PM-884 · 2026-12-02 10:22）：Setup 属实，**非交付**——本单今晚才算执行完毕

### 9.1 Setup 核实（PM 亲验，通过）

- **今晚链前置成立**：5 个 timer 全部 `enabled`，`list-timers` NEXT ＝ 20:00 dsde155 / 20:10 adjfactor / 20:30 calendar-retry / 20:30 postclose / 20:40 daily-chain（昨日 LAST 均正常触发）
- 5 单元心跳监控已生效（DS-DE-252 配置本体·PM-881 实测 12 单元、真实 failed 双 critical）
- 就绪门已在位（DS-DE-249·QA-171 复核 PASS_WITH_CAVEAT·PM 复跑 rc=1 实证）

### 9.2 判归

| 项 | 判定 |
|---|---|
| 交付件（10:14 落盘） | **是派单件早期拷贝**（标题仍"# 派单"、无值守内容）——与 252 同模式**第二例**。值守结果今晚才有，"上午交付"只能记 Setup |
| `data/dsde253/` | 空（预期——值守未开始），今晚必须分时取证 |
| 台账 DE-257 | 未写（今晚交付时补，值守回合仍用 DE-257） |
| 单态 | 已派发 → **执行中（Setup 完成，待今晚 21:30 后交付）** |

### 9.3 今晚值守补令（随原 §一~§五 生效）

| # | 要求 |
|---|---|
| R-20 | **21:30 后重写交付件**（覆盖拷贝件）：E1~E7 逐项=今晚真实命令+输出（journalctl/systemctl status/data 落盘文件交叉≥2 类），C1~C3 实况记录（未发生则写"未触发"），三必答、署名 |
| R-21 | **分时取证 `data/dsde253/`**：`2000_dsde155.log`、`2010_adjfactor.log`、`2030_calendar.log`、`2030_postclose.log`、`2040_chain.log`、`final_summary.txt`（含库 md5 值守前后对照、E2 门槛判定值） |
| R-22 | adjfactor **重点**：12-01 该服务真实 failed（monitor critical 在案）——今晚若再失败，交付必须含根因指向（journalctl stderr）与"postclose 因此 NOT_READY"因果记录，**不得静默** |
| R-23 | fundflow E7：源可用才补 11-30/12-01，不可用如实 skip（AR-068 超时点已过，升级裁定归用户，值守只取证） |
| R-24 | 台账 **DE-257**（落盘前 grep=0 自证）；不改代码、不 sudo、不 git add |

### 9.4 验收（今晚）

- **E8** 交付件为真实值守记录（非拷贝），E1~E7+反例齐全
- **E9** `data/dsde253/` ≥6 件且非零字节（教训条款：落盘后 `wc -c` 自查）
- **E10** 全链结论明确：READY→chain 全 step 无 S6，或 NOT_READY→阻断记录完整
- **E11** 库 md5 与基线 `f292179a8810407c29d39fad835f00f8` 差值＝仅今晚正常入库所致（值守本身零写）

值守交付落盘 → PM 粗评 → 免 R11（值守类·即时通过，前提 E8~E11 过）→ 结案 **PM-884**。


### 9.5 补记（PM-893 · timer 部署完毕）

dsde122-monthly.timer 已部署（`*-*-01..15 17:40`、Persistent=true、enabled，diff=0）。生产月标记不存在 → **今天 17:40 为单一交易所源生产首跑（实跑非 SKIP）**。值守 19:50 开始时先回看：`systemctl status fusiontrader-dsde122-monthly.service` + `data/dsde122/last_run_month.txt` + 最新 `run_*.json`，结果计入值守交付 **R-25**（success→引用为 250/251 生产实证；failed→按 R-22 同格式记根因，勿手动重跑超过一次）。
