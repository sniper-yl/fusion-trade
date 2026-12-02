# 派单：DS-DE-249 · 任务链失败可见 + postclose 不就绪不跑

> **单号**：DS-DE-249　**索引**：#523　**台账回合**：PM-867
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（缺陷修复 · 两文件）**
> **立单时间**：2026-12-02 10:0x　**优先级**：**P0（静默降级已实际发生）**

---

## §零 前置状态核实确认

- [x] 白名单不命中；`pre_dispatch_check.sh DS-DE-249` **EXIT=0**
- [x] `^## 回合 PM-867` = **0**；`^## 回合 DE-253` = **0**；`DS-DE-249` 台账/索引 0；#523 空闲
- [x] 实测证据：`data/dsde231/pipeline_20261201_203011.json` **codes_count=1、rc=0**；`data/dsde231/empty_universe_20261130_203009.json` 空宇宙；`monitor_tasks.py` oneshot 分支只判 timer `LastTrigger`/gap，**不判服务 Result**

## §一 任务目标

两个已发生的链路问题必须收口：

1. **监控对 failed 服务失明**：12-01 18:30 spotcheck、20:10 adjfactor 均 exit 1，但 monitor 只看 timer 是否触发（触发即判 OK），**从不读服务 `Result`/`ExecMainStatus`** → 失败不可见。
2. **postclose 在 adj 未就绪时静默降级**：12-01 20:30（adjfactor 20:19 failed、adj 全 NULL）实际选股 **codes_count=1** 仍 `rc=0`；11-30 20:30 直接 `empty_universe` 仍不报错。

**目标**：失败必须可见；数据不就绪必须不跑，不得以“1 只/0 只”冒充成功。

## §二 范围（做什么 / 不做什么）

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | `scripts/monitor_tasks.py`：oneshot 分支增加**服务结果检查**——读取 `<service>` 的 `Result`、`ExecMainStatus`、`ExecMainExitTimestamp`；当 `Result != success` 且退出时间晚于该 timer 的 `LastTriggerUSec` 时，报 **critical**（带 status/时间/unit），同一 unit 本轮只报一条；unit 未安装/首触点未到维持现有 INFO，不得误报 |
| **R-2** | `scripts/dsde231_postclose_refresh.py`：交易日 gate 之后、流水线之前增加 **adj 就绪门**——查询目标日 `stock_daily` 的 `COUNT(*)` 与 `SUM(adj_factor IS NOT NULL)`；若总数=0 或非空 < **5000**（沿用 DS-DE-242 市场级成熟度阈值），落 `data/dsde231/not_ready_<ts>.json`（含两计数）、日志 `[NOT_READY]`、**exit 1，不调用流水线**；≥5000 才继续。原 R1 过滤逻辑保留 |
| **R-3** | 给出 **unit 命令清单（只出清单，不执行）**：为 `fusiontrader-postclose.service` 增加 `After=fusiontrader-dsde242-adjfactor.service`（不改 Wants/Timeout），附 `sudo cp` + `daemon-reload` 命令，交 PM 执行 |
| **R-4** | 回归与反例：按 §三 C1~C5 自造并附命令+输出；不得改选股/信号/因子逻辑，不得改 monitor 既有阈值 |

### ❌ 不做

- ❌ 不改选股、信号、因子、权重任何逻辑
- ❌ 不改 `monitor_tasks.yaml` 既有阈值/抑制规则（只允许新增“失败态检查”开关，默认开启）
- ❌ 不改 adjfactor / dsde155 / daily-chain / 其他 timer
- ❌ 不改 `dsde119`（DS-DE-248 在办）、不改交易所源
- ❌ 不写库、不造数、不删历史 json
- ❌ 不安装/启停 unit，不 `sudo`
- ❌ 禁 `git add` / `commit` / `push`

## §三 验收（逐条附命令+输出）

| # | 验收项 | 判据 |
|---|---|---|
| **E1** | 监控可识 failed | 对一个 `Result=exit-code` 的服务（如 12-01 留存的 failed unit，或注入假 `systemctl show` 输出）运行 monitor `--once`，输出含该 unit **critical** 与 `ExecMainStatus=1` |
| **E2** | 不误报 | 未安装 unit / 首触点未到 / 正常 success 三类 → 均 **不出现 critical** |
| **E3** | postclose 不就绪不跑 | 注入 `filled=0` 与 `filled=4999` → **exit 1**、产出 `not_ready_*.json`、日志含 `[NOT_READY]`、**流水线未执行** |
| **E4** | 就绪正常跑 | 注入 `filled=5210` → 正常执行/或 `--check-only` 返回通过；R1 过滤逻辑不变 |
| **E5** | 边界 | `git diff --name-only` 仅 `scripts/monitor_tasks.py` + `scripts/dsde231_postclose_refresh.py`（+ 可选 yaml 开关 + 交付件/台账） |
| **E6** | 三必答 | 数据口径 / 指标来源 / 未成交未执行的处理 |
| **E7** | 隔离 | 零写库；未安装 unit；`data/` 未入库 |

**反例 ≥5 条**：

| # | 反例 | 期望 |
|---|---|---|
| **C1** | `Result=exit-code` 且晚于 LastTrigger | monitor 报 **critical**（不得 info） |
| **C2** | 当日 adj 全 NULL（filled=0） | postclose **exit 1**，不产选股结果，写 not_ready |
| **C3** | filled=4999（差 1 只） | **exit 1**（门槛 5000 严格执行） |
| **C4** | timer 未安装/从未触发 | monitor **INFO**，不得 critical |
| **C5** | `git diff` 检查 | 不含选股/因子/信号、不含 dsde119/dsde122/adjfactor |

## §四 约束

- ✅ 阈值 5000 为既有市场级成熟度门槛，**不得调低/绕过**
- ✅ 失败判定以 systemd `Result` 为准，不得用“日志无 stderr”推断成功
- ✅ 取证落 `data/dsde249/`（不入 git）
- ❌ 不写复核报告、不判 gate

## §五 交付物 + 执行提示词

### 交付物

1. 交付件：`虚拟团队/流转/交付-DS-DE-249-任务链失败可见与postclose不就绪不跑-数据工程.md`
2. 取证：`data/dsde249/`（monitor 输出、not_ready json、反例日志；不入 git）
3. 台账：**DE 段自取号 `DE-253`**，落盘前 `grep -c '^## 回合 DE-253'` 自证 = 0

### 执行提示词

```
① 身份：FusionTrader 虚拟团队 · 数据工程
② 任务：执行 DS-DE-249 —— 任务链失败可见 + postclose 不就绪不跑
③ 性质：新派单（缺陷修复 · 最小改动）
④ 口径：执行范围以派单文件《派单-DS-DE-249-任务链失败可见与postclose不就绪不跑-数据工程.md》§一、§五 为限，超出即停手报 PM。仅改 scripts/monitor_tasks.py（oneshot 增读服务 Result/ExecMainStatus，failed 报 critical，未安装/首触点未到不得误报）与 scripts/dsde231_postclose_refresh.py（adj 非空 <5000 或总数=0 → not_ready + exit 1，不跑流水线）；unit 只出命令清单不执行；不改选股/因子/信号/其他 timer/dsde119；不写库、不 sudo、不 git add。自造 C1~C5 反例并附命令+输出。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-249-任务链失败可见与postclose不就绪不跑-数据工程.md；取证 data/dsde249/（不入 git）；台账取 DE-253（落盘前 grep 自证 = 0）。
```

## §六 后续流程

交付 → PM 粗评（E1~E7 + C1~C5）→ **必派 R11**（R11 需自造“failed 服务 + adj=0”两类反例）→ 结案 → PM 执行 unit 命令清单并验证一次。

## §七 依据

- `data/dsde231/pipeline_20261201_203011.json`（codes_count=1, rc=0）
- `data/dsde231/empty_universe_20261130_203009.json`
- `scripts/monitor_tasks.py` L331–L397（oneshot 仅判 LastTrigger/gap）
- `scripts/dsde231_postclose_refresh.py` L66–L81（R1 过滤）
- 07-数据字典 / DS-DE-242 的 5000 市场级成熟度阈值

## §八 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 本线当前最大号 | PM-866（本回合用 **PM-867**） |
| 预取结案编号 | **PM-868** |
| 结案判据 | E1~E7 全过 + C1~C5 不反向触发 + R11 PASS |
| 边界 | `data/` 不入 git；unit 只出清单；选股/因子零改动 |
