# 派单：DS-DE-250 · 月度抽查遇非交易日自动顺延（防整月漏检）

> **单号**：DS-DE-250　**索引**：#524　**台账回合**：PM-867
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（调度逻辑修复 · 单脚本 + timer 草案）**
> **立单时间**：2026-12-02 10:0x　**优先级**：P1（下个自然月即触发漏检）

---

## §零 前置状态核实确认

- [x] 白名单不命中；`pre_dispatch_check.sh DS-DE-250` **EXIT=0**
- [x] `^## 回合 PM-867` 已用于本批派单（同回合双派单，见台账）；`^## 回合 DE-254` = **0**；`DS-DE-250` 台账/索引 0；#524 空闲
- [x] 实测事实：`fusiontrader-dsde122-monthly.timer` = `*-*-01 17:40`；脚本 L490–L500 非交易日 → `SKIP_NOT_TRADING_DAY` **exit 0 且不重试**；`data/dsde122_last_run.txt` **只写不读**，无月度幂等门

## §一 任务目标

月度流通股本抽查（交易所官方源）只在**每月 1 日 17:40** 触发：

- 若 1 日为周末/节假日 → 脚本 skip、exit 0，**当月不再运行**，整月漏检；
- 下一触发点 **2027-01-01** 恰为元旦假期，**1 月将必然漏检**；
- 无月度幂等记录，无法“顺延窗口内补跑一次”。

**目标**：1–7 日窗口内任一天为交易日即补跑一次；同月只跑一次；非交易日不报 failed。

## §二 范围（做什么 / 不做什么）

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | `scripts/dsde122_monthly_spotcheck.py`：新增**月度幂等门**——读取月度标记（建议 `data/dsde122/last_run_month.txt`，由成功运行写入 `YYYY-MM`）；若当前月已跑过 → `SKIP_DONE_MONTH` **exit 0**；未跑且当日为交易日 → 正常执行；未跑且非交易日 → `SKIP_NOT_TRADING_DAY` **exit 0**（保持可顺延）。成功写完 run json 后写月度标记 |
| **R-2** | `scripts/systemd/fusiontrader-dsde122-monthly.timer`（仓库文件）：`OnCalendar` 由 `*-*-01 17:40:00` 改为 **`*-*-01..07 17:40:00`**，`Persistent=true`；附安装命令清单（`sudo cp` + `daemon-reload` + `restart`），**由 PM 执行，本单不安装** |
| **R-3** | 兼容与回归：`--ignore-trading-day` 验收路径保持可用；`--source ifind` 兜底路径不动；交易所源/阈值/样本规则零改动；监控配置无需改（timer 变为 1–7 日触发，gap 远小于既有 744h 阈值） |
| **R-4** | 反例验证 C1~C4，附命令+输出 |

### ❌ 不做

- ❌ 不改交易所源实现、不改 `config/dsde122/exchange_source.json`
- ❌ 不改 0.1% 阈值、样本数、三档抽样规则
- ❌ 不改 `dsde119`（DS-DE-248 在办）、不改其他 timer
- ❌ 不安装/启停 timer、不 `sudo`（只出命令清单）
- ❌ 不写生产库、不造数、不删历史 run json
- ❌ 禁 `git add` / `commit` / `push`

## §三 验收（逐条附命令+输出）

| # | 验收项 | 判据 |
|---|---|---|
| **E1** | 非交易日顺延 | 注入“1 日为非交易日” → skip exit 0、**不写月标记**；注入“4 日为交易日” → 正常执行并写 `YYYY-MM` |
| **E2** | 同月幂等 | 当月已有标记 → `SKIP_DONE_MONTH` **exit 0**，不产生新 run json |
| **E3** | 交易日正常 | 交易日 + 无标记 → 实跑（或 `--ignore-trading-day` 验收跑），12 条样本、`source_tag=exchange_official_gbjg` |
| **E4** | 口径零改动 | `git diff` 证明 `FLAG_THRESH=0.001`、样本规则、交易所源 URI 未变 |
| **E5** | 边界 | diff 仅脚本 + 仓库内 timer + 交付件/台账；未安装 unit |
| **E6** | 三必答 | 数据口径 / 指标来源 / 未成交未执行的处理 |
| **E7** | 隔离 | 零写库；`data/` 未入库；历史 run json md5 未变 |

**反例 ≥4 条**：

| # | 反例 | 期望 |
|---|---|---|
| **C1** | 2027-01-01（节假日） | exit 0 SKIP，不写月标记，**不报错** |
| **C2** | 2027-01-04（首个交易日，同月未跑） | 正常执行，写 2027-01 |
| **C3** | 2027-01-05（同月已跑） | `SKIP_DONE_MONTH` exit 0，不重复 |
| **C4** | 1–7 日全部非交易日 | 每日 skip exit 0，不误报 failed，留日志 |

## §四 约束

- ✅ 交易日判定沿用 `trade_calendar`；缺行沿用现口径（告警但按交易日跑）
- ✅ 月标记只在**成功产出 run json 后**写入，失败不得标记（保证可重试）
- ✅ 取证落 `data/dsde250/`（不入 git）
- ❌ 不以“今天是否是 1 日”为唯一条件

## §五 交付物 + 执行提示词

### 交付物

1. 交付件：`虚拟团队/流转/交付-DS-DE-250-月度抽查非交易日顺延-数据工程.md`
2. 取证：`data/dsde250/`（注入日期/标记/反例日志；不入 git）
3. 台账：**DE 段自取号 `DE-254`**，落盘前 `grep -c '^## 回合 DE-254'` 自证 = 0

### 执行提示词

```
① 身份：FusionTrader 虚拟团队 · 数据工程
② 任务：执行 DS-DE-250 —— 月度流通股本抽查遇非交易日自动顺延（防整月漏检）
③ 性质：新派单（调度逻辑修复）
④ 口径：执行范围以派单文件《派单-DS-DE-250-月度抽查非交易日顺延-数据工程.md》§一、§五 为限，超出即停手报 PM。仅改 scripts/dsde122_monthly_spotcheck.py（月度幂等门 + 交易日顺延；成功后才写 data/dsde122/last_run_month.txt）与仓库内 scripts/systemd/fusiontrader-dsde122-monthly.timer（OnCalendar 改 01..07 17:40、Persistent=true）；交易所源/阈值/样本/ifind 兜底零改动；timer 只改仓库文件、不安装不 sudo；不写库、不 git add。自造 C1~C4 反例并附命令+输出。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-250-月度抽查非交易日顺延-数据工程.md；取证 data/dsde250/（不入 git）；台账取 DE-254（落盘前 grep 自证 = 0）。
```

## §六 后续流程

交付 → PM 粗评（E1~E7 + C1~C4）→ **必派 R11**（R11 需用注入日期验证 1 月漏检已被消除）→ 结案 → PM 安装 timer 并观察一次实际触发。

## §七 依据

- `scripts/systemd/fusiontrader-dsde122-monthly.timer`（`*-*-01 17:40`）
- `scripts/dsde122_monthly_spotcheck.py` L490–L500（非交易日 skip、不重试）、L646（`last_run.txt` 只写）
- `systemctl list-timers`：NEXT=**2027-01-01 17:40**（元旦）
- 裁定-SL-220 / DS-AR-065 v2（交易所官方源为唯一 mktcap 抽查）

## §八 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 本线当前最大号 | PM-866（本回合用 **PM-867**） |
| 预取结案编号 | **PM-869** |
| 结案判据 | E1~E7 全过 + C1~C4 不反向触发 + R11 PASS |
| 边界 | `data/` 不入 git；timer 只改仓库文件；源/阈值零改动 |
