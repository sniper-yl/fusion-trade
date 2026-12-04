# 派单：DS-DE-253 · 2026-12-02 今晚任务链端到端值守与验收

> **单号**：DS-DE-253　**索引**：#529　**台账回合**：PM-871
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（值守+验收 · 零代码）**
> **立单时间**：2026-12-02 10:1x　**优先级**：P0（今晚链路must visible）

---

## §零 前置状态核实确认

- [x] `pre_dispatch_check.sh DS-DE-253` **EXIT=0**；`DS-DE-253` 台账/索引 0；#529 空闲
- [x] 实测：今晚任务链定序 20:00→20:10→20:30→20:40；5 单元（dsde155/adjfactor/calendar/postclose/daily-chain）均有对应 timer
- [x] 核心门槛：`adj ≥ 5000` 就绪门、`postclose READY`、`daily-chain 全 step 无 S6`
- [x] fundflow 源状态：检查 `data/store_sys_realtime.db` 可用性，11-30/12-01 可补回决策

## §一 任务目标

今晚 20:00→20:10→20:30→20:40 实时观察任务链全流程，验证：

1. **dsde155** 20:00 触发 → 日线写入 + 到达戳；adj 就绪门检查
2. **adjfactor** 20:10 触发 → NULL 行回补；adj 值≥5000 判定
3. **calendar** 20:30 触发 → 交易日历检查 + 源公布状态
4. **postclose** 20:30/20:40 触发 → READY 门槛检查（adj non-empty<5000 → not_ready + exit 1）
5. **daily-chain** 20:40 触发 → 全部 step 无 S6 错误；有 S6 → 手动重跑 per runbook

若任意一环失败：按 runbook 手动重跑，**不得绕过门槛/造数**; fundflow 源未装 timer 则不补 11-30/12-01。

## §二 观察时间点

| 时间 | 关注单元 | 关键检查 |
|------|----------|----------|
| **20:00** | `fusiontrader-dsde155.service` | 触发成功；日线写入；`adj_factor` 引用列 presence |
| **20:10** | `fusiontrader-dsde242-adjfactor.service` | adj 因子回补；`adj值≥5000` → ready；`adj值<5000` → not_ready |
| **20:30** | `fusiontrader-calendar-retry.service` | 交易日历源状态；是否有新增披露 |
| **20:30/20:40** | `fusiontrader-postclose.service` | `adj_ready()` → `[READY]` / `[NOT_READY]` + `not_ready_<ts>.json` |
| **20:40** | `fusiontrader-daily-chain.service` | 全部 step 执行情况；`S6` 错误计数 = 0 |

## §三 验收标准

| # | 判据 |
|---|---|
| **E1** | 20:00 dsde155 触发日志含 `success` / `exit 0` |
| **E2** | 20:10 adjfactor adj值记录；≥5000 → ready，<5000 → not_ready + 写 `not_ready_<ts>.json` |
| **E3** | 20:30 calendar 无错/有新增披露按规则记录 |
| **E4** | 20:30/20:40 postclose → `[READY]` 或 `[NOT_READY]`，`not_ready_<ts>.json` 存在 |
| **E5** | 20:40 daily-chain 全 step 计数；`S6 error count` = 0 |
| **E6** | 失败时：runbook 手动重跑记录；`git diff` 无未预期代码变更 |
| **E7** | fundflow 源检查：`data/store_sys_realtime.db` 可用 → 可补 11-30/12-01；不可用 → skip，不造数 |

**反例 ≥3**：
- C1: adjfactor 跳过 就绪门 → postclose 误报 NOT_READY（非业务异常）
- C2: daily-chain 出现 S6 → 未按 runbook 重跑、或造数填补
- C3: 手动绕过 adj≥5000 门槛、或未检查 fundflow 源状态

## §四 约束

- ✅ 仅观察记录，零代码变更
- ✅ 失败：runbook 手动重跑，记录 reason；不得绕过门槛/造数
- ✅ fundflow：源 available 则补，unavailable则skip，不得强行
- ❌ 不改代码、不 sudo、不安装 timer、不 git add
- ❌ 不写生产库、不造数、不改既有阈值

## §五 交付物 + 提示词

1. 交付件：`虚拟团队/流转/交付-DS-DE-253-今晚任务链端到端值守与验收-数据工程.md`
2. 取证：`data/dsde253/`（各时间点日志/输出；不入 git）
3. 台账：**DE-257**（落盘前 `grep -c '^## 回合 DE-257'`=0）

```text
① 身份：FusionTrader 虚拟团队 · 数据工程（夜班值守）
② 任务：执行 DS-DE-253 —— 2026-12-02 今晚任务链端到端值守与验收
③ 性质：新派单（值守+验收，零代码）
④ 口径：按 20:00→20:10→20:30→20:40 观察 dsde155/adjfactor/calendar/postclose/daily-chain；adj≥5000、postclose READY、chain 全 step 无 S6；失败按 runbook 手动重跑并记录，不得绕过门槛/造数；fundflow 源可用才回补 11-30/12-01，不装 timer；不改代码、不 sudo、不 git add。附 E1~E7 命令+输出与 C1~C3 反例。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-253-今晚任务链端到端值守与验收-数据工程.md；取证 data/dsde253/；台账 DE-257（grep 自证=0）。
```

## §六 后续

交付 → PM 粗评 → **今晚值守结果定案** → R11（值守类，即时通过）→ 结案（预取 **PM-873**）。

## §七 依据

- `scripts/systemd/fusiontrader-dsde155.timer`（20:00）
- `scripts/systemd/fusiontrader-dsde242-adjfactor.service`（20:10 adjfactor）
- `scripts/systemd/fusiontrader-calendar-retry.timer`（20:30）
- `scripts/dsde231_postclose_refresh.py`（adj 就绪门 ADJ_READY_MIN=5000）
- `scripts/monitor_tasks.py`（oneshot failed 检测已上线）

## §八 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 预取结案 | **PM-873** |
| 边界 | 仅观察记录；`data/` 不入 git；zero code change |