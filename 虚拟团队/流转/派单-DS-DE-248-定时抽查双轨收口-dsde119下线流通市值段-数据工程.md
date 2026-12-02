# 派单：DS-DE-248 · 定时抽查双轨收口：dsde119 下线流通市值抽查段（仅保留复权抽查）

> **单号**：DS-DE-248　**索引**：#522　**台账回合**：PM-866
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（最小改动 · 单文件）**
> **立单时间**：2026-12-02 09:5x　**优先级**：P1（每月必然 failed + 双轨重复）

---

## §零 前置状态核实确认

- [x] 白名单不命中；`bash scripts/pre_dispatch_check.sh DS-DE-248` **EXIT=0**（人工判定三源一致＝是：本单为新立单，索引原无记录属预期）
- [x] `^## 回合 PM-866` = **0**；`^## 回合 DE-252` = **0**（DE 段最大 251）
- [x] `DS-DE-248` 台账 0 / 索引 0；**索引 #522 空闲**
- [x] 三源一致：索引 #522 ↔ 台账 PM-866 ↔ 本派单

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-02 09:5x**

---

## §一 任务目标

系统线月度抽查脚本 `dsde119_monthly_spotcheck.py`（18:30 timer）仍使用 **已被裁撤的 NeoData 抽查源**，导致：

1. 每月首交易日 18:30 **12/12 流通市值 ERROR**（`config/neodata_connector.json` 不存在），service 必 failed；
2. 与 **17:40 `dsde122-monthly`（交易所官方源）** 形成**双轨重复抽查**；
3. 12 月人工补跑 `run_20261202_013354.json` 的 12 条 `mv=ERROR` 会污染月度结论。

**已生效裁决（本单依据，不再重议）**：

| 裁决 | 结论 |
|---|---|
| 裁定-SL-220（11-21） | **NeoData 裁撤**（硬编码不可复跑、自由流通 vs 登记流通口径混同致假阳性） |
| 架构判定-DS-AR-065 v2（11-28） | 流通股本属**事实型**，**交易所官方一手源单源即可**；iFinD 保留兜底 |
| DS-DE-217（#450，11-28 结案） | 已实装 `dsde122_monthly_spotcheck.py` 默认交易所源；12-01 17:40 实跑 `source_tag=exchange_official_gbjg` |

**本单目标**：把 `dsde119` 的流通市值段**下线并标记 RETIRED**，只保留复权因子抽查；**不新增抽查源、不改阈值、不动 dsde122**。

---

## §二 范围（做什么 / 不做什么）

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | 修改 `scripts/dsde119_monthly_spotcheck.py`：mktcap 分支不再调用 `neodata_market_cap()`，改为 `{"status":"RETIRED","reason":"SL-220 裁撤 NeoData；AR-065 交易所官方单源；已由 dsde122 17:40 承担"}`；`summary` 增 `mktcap_retired` 计数，`errors` **只统计复权异常**；控制台输出 `mv=RETIRED`，**不得再出现 `mv=ERROR`** |
| **R-2** | **复权抽查零改动**：12 只样本、`REL_THRESHOLD=0.001`、365 天窗口、sina 缓存 TTL、AUDIT 判据全部保持原值（diff 证明未动） |
| **R-3** | **历史留存**：`data/dsde119/` 下既有 `run_*.json`、`last_run_month.txt`、`cache/` **不改不删**；12 月 ERROR 结论作废但原件保留 |
| **R-4** | **回归自测**：`python scripts/dsde119_monthly_spotcheck.py --force` 实跑一次，产出新 run json，附命令+输出 |
| **R-5** | **反例验证**：按 §三 C1~C4 自行构造并留证（命令+输出） |

### ❌ 不做

- ❌ 不改 `scripts/dsde122_monthly_spotcheck.py`、`config/dsde122/exchange_source.json`（交易所源单点不动）
- ❌ 不改 `REL_THRESHOLD` / 样本数 / 窗口 / AUDIT 判据（0.1% 禁放宽）
- ❌ 不删、不改写任何历史 run json / 台账 / 复核报告
- ❌ 不改 systemd unit / timer（18:30 调度保留，跑复权抽查）
- ❌ 不安装/启停任何 timer，不 `sudo`
- ❌ 不写生产库（本脚本只读库；如涉写库须先 `sqlite backup API` 快照）
- ❌ 不判 gate / admission / OOS / R3 / R6
- ❌ **禁 `git add` / `commit` / `push`**

---

## §三 验收（逐条附命令+输出）

| # | 验收项 | 判据 |
|---|---|---|
| **E1** | 代码层去 NeoData | `grep -n 'neodata_market_cap(' scripts/dsde119_monthly_spotcheck.py` = **0 调用**（函数定义可留但不得被调用）；RETIRED 字面在位 |
| **E2** | 运行层 exit 0 | `--force` 实跑 **exit 0**；新 run json `summary.errors=0`、`mktcap_retired=12`；stdout **无 `mv=ERROR`** |
| **E3** | 复权未削弱 | 新 run json 中 adjust **12/12** 为 `COMPARED` 或 `AUDIT`（无 NOT_RUN/ERROR）；`git diff` 证明 `REL_THRESHOLD`、`N_PER_TIER`、`WINDOW_DAYS` 未变 |
| **E4** | 历史未动 | `md5sum data/dsde119/run_20261202_013354.json` 前后一致；`last_run_month.txt` 仍为 `2026-12` |
| **E5** | 边界未越 | `git diff --name-only` **仅** `scripts/dsde119_monthly_spotcheck.py`（+ 交付件/台账追加） |
| **E6** | 三必答 | 交付件含：数据口径 / 指标来源 / 未成交未执行的处理 |
| **E7** | 隔离 | `git status data/` 无入库；未安装/未启停 timer；未 sudo |

**反例 ≥4 条**（必须自造并附命令+输出）：

| # | 反例 | 期望 |
|---|---|---|
| **C1** | `config/neodata_connector.json` 不存在（当前实况） | **exit 0**，mktcap=RETIRED，**不得 ERROR** |
| **C2** | 模拟复权外部源异常（monkeypatch `sina_factors` 抛错） | 该票 adjust=ERROR → `errors>0` → **exit 1**（不得因下线 mktcap 而吞掉复权失败） |
| **C3** | `--scheduled` 且本月已跑（`last_run_month=2026-12`） | **exit 0**（月度门槛不回归） |
| **C4** | `ls -l --time-style=full-iso` 对比 `dsde122_monthly_spotcheck.py`、`exchange_source.json` | mtime 未变（零改动） |

---

## §四 约束

- ✅ 改动限 `scripts/dsde119_monthly_spotcheck.py` 单文件
- ✅ 取证落 `data/dsde248/`（**不入 git**）
- ✅ 复权口径按 07-数据字典与 SL-214 R5，**不得借本单调整**
- ❌ 不新引第三抽查源、不恢复 NeoData、不配置 iFinD 凭证
- ❌ 不写复核报告、不代 QA 出结论

---

## §五 交付物 + 执行提示词

### 交付物

1. **交付件**：`虚拟团队/流转/交付-DS-DE-248-定时抽查双轨收口-dsde119下线流通市值段-数据工程.md`
   - §一 覆盖范围（R-1~R-5）
   - §二 执行结果（E1~E7 + C1~C4 命令输出）
   - §三 三必答
   - §四 边界声明
   - §五 改动文件清单（单文件 + 行号）
2. **取证**：`data/dsde248/`（run json 副本、diff、反例日志；不入 git）
3. **台账**：**DE 段自取号，取 `DE-252`**；落盘前 `grep -c '^## 回合 DE-252'` **自证 = 0**

### 执行提示词（可直接交给数据工程）

```
① 身份：FusionTrader 虚拟团队 · 数据工程
② 任务：执行 DS-DE-248 —— 定时抽查双轨收口：dsde119 下线流通市值抽查段，仅保留复权抽查
③ 性质：新派单（最小改动 · 执行）
④ 口径：执行范围以派单文件《派单-DS-DE-248-定时抽查双轨收口-dsde119下线流通市值段-数据工程.md》§一、§五 为限，超出即停手报 PM。仅改 scripts/dsde119_monthly_spotcheck.py：mktcap 段改 RETIRED（依据 SL-220 裁撤 NeoData、AR-065 交易所官方单源、已由 dsde122 17:40 承担）；复权抽查 12 只/0.1%/365 天零改动；不改 dsde122、不改 unit/timer、不写库、不 sudo、不 git add/commit/push、不删历史样本。按 §三 自造 C1~C4 反例并附命令+输出。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-248-定时抽查双轨收口-dsde119下线流通市值段-数据工程.md；取证 data/dsde248/（不入 git）；台账取 DE-252（落盘前 grep 自证 = 0）。
```

---

## §六 后续流程

```
交付落盘 → PM 粗评（E1~E7 + C1~C4）
  ├─ 通过 → 必派 R11（改动月度自动作业判定逻辑，属必复核）
  └─ R11 PASS → 结案；18:30 保留为复权抽查，17:40 为唯一 mktcap 抽查
```

---

## §七 依据

- `裁定-SL-220-三线自建抽查统一裁定-守门人.md`（NeoData 裁撤）
- `架构判定-DS-AR-065-流通股本月度抽查源替代iFinD裁定-架构.md` v2（交易所官方单源 + iFinD 兜底）
- `交付-DS-DE-217-流通股本月度抽查源替代iFinD-阶段二实装-数据工程.md`（#450 结案）
- `data/dsde122/run_20261201_174003.json`（`source_tag=exchange_official_gbjg`）
- `data/dsde119/run_20261202_013354.json`（12/12 mktcap ERROR 实况）
- `纲领/05-公共条款.md` §三（写入纪律）、§四（R11）

---

## §八 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 本线当前最大号 | PM-865（本派单回合用 **PM-866**） |
| 预取结案编号 | **PM-867** |
| 结案判据 | E1~E7 全过 + C1~C4 不反向触发 + R11 PASS + 红线零触碰 |
| 交付物边界 | 派单/交付/复核单/复核报告 + `scripts/dsde119_monthly_spotcheck.py` + `data/dsde248/`（不入 git）+ 台账/索引/流水追加 |

> **边界声明**：`data/` 一律不入 git；`dsde122`/交易所源/阈值/unit **零改动**；本单不新增抽查源。
