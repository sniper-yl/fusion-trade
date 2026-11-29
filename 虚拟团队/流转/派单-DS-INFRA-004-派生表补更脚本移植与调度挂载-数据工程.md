# 派单 DS-INFRA-004 · 派生表补更至 11-27、脚本移植、同批挂调度 + 涨跌口径归正（P-02 / P-04）→ 数据工程（主）+ 系统线（P-04 部分）

| 项 | 值 |
|---|---|
| **单号** | **DS-INFRA-004**（双查：流转 0 / 索引 0 / 台账 0） |
| **索引条目** | #474（PM 派单后回写主表） |
| **台账回合** | PM-768（本派单回合）；交付回合 **DE-xxx**（交付时自取） |
| **派发角色** | PM（系统线） |
| **承接角色** | **数据工程**（A 段）；**系统线**（B 段，涨跌口径与 `market_snapshot`） |
| **性质** | 补数 + 脚本移植 + 调度挂载 + 口径改造（含代码改动 → 必派 R11） |
| **优先级** | **P1（第一批第 3 张，前置 DS-INFRA-003 结案）** |
| **依据** | `PM落地清单` §三 P-02/P-04；`派单-数据缺口-DS-INFRA-003.md` 动作 2、动作 5；2026-11-30 06:5x PM 实测 |

---

## 〇、三处必须先纠正的文档错误（不纠正则本单必然返工）

PM 在派发前逐脚本核实，发现 `PM落地清单` §三 P-02 对补数脚本的描述有三处与实现不符。**本单以下文为准，与旧文档冲突时以本单为准。**

### 错误 1：市值脚本指错

| 旧文档 | 实际 |
|---|---|
| 「`de059`（市值）」 | `de059_ingest_a/c/d.py` 是**一次性灌库脚本**（退市票历史股本 / 行业分类 / 概念属性），且文件头明写「双线签字齐备前**禁止运行**」。**它不是日增量入口。** |
| 正确入口 | **`scripts/slde108_market_cap_incr.py`**（名字即 `market_cap_incr`） |

### 错误 2：涨停三表的产出是两步，不是一步

旧文档只说「`de080`（三张涨停表）」，实际是**两段链路**：

```
stock_daily ──[de080_derive_limit_marks.py]──> data/de080/limit_marks.parquet
                                                        │
                              [de080_ingest_limit_marks.py]
                                                        ↓
                                    stock_limit_up / stock_lianban / stock_zhaaban
```

`derive` 负责计算（含板块阈值分段：主板 ±10%、创业板 2020-08-24 后 ±20%、科创 ±20%、ST ±5%），`ingest` 负责入表。**跳过任何一步都不行。**

### 错误 3（最严重）：这 4 个脚本在服务器上根本跑不起来

实测这 4 个脚本的库路径全是 **Windows 盘符硬编码**：

| 脚本 | 行 | 现状 |
|---|---|---|
| `scripts/de080_derive_limit_marks.py` | L23–24 | `DB = r"D:\文档\WorkBuddy\FusionTrader\data\fusiontrader.db"`<br>`OUT = Path(r"D:\...\data\de080")` |
| `scripts/de080_ingest_limit_marks.py` | L22–23 | `DB = r"D:\..."` / `WORK = Path(r"D:\...")` |
| `scripts/slde108_market_cap_incr.py` | L21–22 | `ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")` |
| `scripts/slde108_st_history_incr.py` | L23–24 | `ROOT = Path(r"D:\文档\WorkBuddy\FusionTrader")` |

服务器为 Ubuntu，`/mnt/` 为空（无 D 盘挂载），`data/de080/` 目录**不存在**（从未在服务器产出）。

**所以派生表停在 11-06 的真实原因是：脚本只能在 Windows 本地手动跑，服务器上从未成功执行过。**「没有挂调度」只是表象——即使当时挂了调度，也会因路径不存在而失败。

> **参照物**：`scripts/dsde155/daily_update.py` L23 已于 2026-11-25 迁 Ubuntu 时改为
> `ROOT = Path(__file__).resolve().parents[2]`，注释明写「由硬编码改为 `__file__` 推导」。
> **本单四个脚本按同一做法改，不要另创范式。**

### 附带情报（不在本单范围，仅登记）

全仓 `scripts/` 下 **103 个 .py 文件、150 处**存在同类 Windows 盘符硬编码（真实赋值，已排除注释误报）。
其中绝大多数是一次性回填/探针/核查脚本，跑完即弃，**不影响现网**。
**本单只改上述 4 个**。103 个的整体治理建议后续单独立技术债单，**不阻塞上线**。

---

## 一、A 段（数据工程）：补数 + 移植 + 调度

### R-1 四个脚本路径改造

- 统一改为 `Path(__file__).resolve().parents[N]` 推导仓库根，再拼 `data/`
- 改完 `grep -nE "^[^#]*=\s*(Path\()?\s*r?\"[A-Z]:\\\\" <四个文件>` 必须**零命中**
- 保留原 Windows 路径作为注释备案（便于回溯），但**不得留在生效分支**

### R-2 补数至 11-27

按链路顺序执行，**不得手写 SQL 插入**：

| 步骤 | 脚本 | 目标表 |
|---|---|---|
| 1 | `de080_derive_limit_marks.py` | 产出 `data/de080/limit_marks.parquet` |
| 2 | `de080_ingest_limit_marks.py` | `stock_limit_up` / `stock_lianban` / `stock_zhaaban` |
| 3 | `slde108_market_cap_incr.py` | `daily_market_cap` |
| 4 | `slde108_st_history_incr.py` | `stock_st_history` |

- 四脚本均**无 argparse**，走 `main()` 全量/自判增量模式。`derive` 为全量重算，跑一次自然覆盖 11-07~11-27，**不需要逐日循环**
- 写库走 DS-DE-008 六步（备份 → 副本 → fingerprint 前后 → diff → 锚点）
- `fp_diff` 的 `unexpected` 必须为 `[]`

### R-3 挂调度（与补数同批，不可拆）

- 新增 systemd timer，**收盘后触发**（建议 16:30 之后，与 `dsde155` 20:00 错开或串联）
- 必须做交易日判定：`trade_calendar` 存在该日期才执行（**不要用 `weekday()<5`**，调休会误判）
- **只补数不挂调度 = 本单不结案**（见验收 3）

---

## 二、B 段（系统线）：涨跌口径 + `market_snapshot`

### R-4 涨跌口径改 `close vs prev_close`

- 现状：`web/server.py` L694 用 `close > open` 判断涨跌 → 低开高走但收跌的票被算成"涨"，涨跌家数系统性偏乐观
- 改为 `close` 与前一日 `close` 比较
- 优先方案：在 A 段产出的汇总表中预计算，接口直读；若直连计算，**实测单次响应必须 < 2 秒**

### R-5 建 `market_snapshot`

```sql
CREATE TABLE market_snapshot (
  trade_date TEXT NOT NULL,
  session    TEXT NOT NULL,   -- pre / mid / close
  up_cnt INTEGER, down_cnt INTEGER, flat_cnt INTEGER,
  limit_up INTEGER, limit_down INTEGER,
  bomb_rate REAL, max_board INTEGER,
  amount REAL,
  created_at TEXT,
  PRIMARY KEY (trade_date, session)
);
```

- **口径裁定：只建这一张表。`market_daily_summary` 作废，不要建两张。**
- 三时段口径：`pre`（盘前，用前一交易日收盘数据）、`mid`（午盘，用实时快照）、`close`（收盘后）

---

## 三、硬边界

| 禁止 | 说明 |
|---|---|
| 不手写 SQL 插入 | 必须走脚本链路 |
| 不补 11-28 / 11-29 | 周六周日，本来就没有行情。`stock_daily` 也没有这两天 |
| 不用 `de059_*` | 一次性灌库脚本，需双线签字，不是日增量 |
| 不建 `market_daily_summary` | 已作废 |
| 不改其余 103 个 Windows 路径脚本 | 技术债，另单处理 |
| 不改前端 | v5 零改动是硬约束 |
| 不动 `stock_unlock` / `stock_limit_down` 建表 | 归 P-11（DS-INFRA-007） |

---

## 四、验收门槛（A/B 两段可分批报，但整单一次结案）

### A 段

| # | 判据 |
|---|---|
| 1 | 四个脚本 Windows 盘符硬编码归零（附 grep 输出为空） |
| 2 | `stock_limit_up` / `stock_lianban` / `stock_zhaaban` / `daily_market_cap` / `stock_st_history` 五表 `MAX(trade_date)` **均 ≥ 2026-11-27** |
| 3 | `systemctl list-timers \| grep fusion` **能看到新条目**，且次日**不靠人手**自动更新 |
| 4 | `fp_diff` 的 `unexpected == []`，六步留痕齐 |

### B 段

| # | 判据 |
|---|---|
| 5 | 取 3 个交易日，涨跌家数与公开数据（东财/同花顺）偏差 **< 2%** |
| 6 | 三时段 `pre/mid/close` 均有数据，且 `session` 取值正确 |
| 7 | 页面 `/api/market/breadth` 响应 **< 2 秒** |

### 整单

| # | 判据 |
|---|---|
| 8 | 派生表补正后，DS-INFRA-003 的 `limit_up` 自动由 `null` 变真数字，**接口零改动** |
| 9 | 零写非目标表、不改 `web/src/`、不动 gate |
| 10 | R11 独立复核 |

---

## 五、交付后动作

1. PM 粗评（A/B 分段落逐条核）
2. **必派 R11**
3. 结案后回写主表 #474、#476（P-04 挂靠行）

---

> 📌 提示词见会话正文（公共条款 §一）。

*PM · 2026-11-30 · PM-768 · 派 DS-INFRA-004（P-02+P-04，第一批③）· 纠正三处：市值脚本指错 / 涨停两段链路 / 四脚本 Windows 路径在 Ubuntu 跑不了 · 必派 R11*
