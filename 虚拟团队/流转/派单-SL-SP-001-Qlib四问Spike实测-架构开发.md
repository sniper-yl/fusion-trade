# 派单 · SL-SP-001 · Qlib 四问 Spike 实测（架构 · 开发 · Spike）

> **承接角色**：架构（牵头）+ 开发（执行） | **派单角色**：策略线守门人
> **派单依据**：外部监督者报告 §十 G 段 P0·1 天 spike（2026-11-13）+ 用户 2026-11-13 20:0x「派发 Spike 四问给架构+开发」
> **派单性质**：**Spike 实测**（只读、隔离环境、不动现有代码/数据、1 天内完成）
> **派单时间**：2026-11-13 20:1x

---

## 〇、人话版任务（先看这里）

**核心目的**：用事实回答「Qlib 能不能用、怎么用」，把「要不要迁移」从印象之争变成事实之争。

**只做一件事**：在隔离环境（Python 3.11 虚拟环境）里 `pip install pyqlib`，用我们自己的数据跑通 Alpha158 + 一次 TopkDropoutStrategy 回测，回答四个具体问题。

**不做任何改动**：不动 `src/`、不动 `data/*.db`、不发预注册、不判 gate、不改现有代码。

---

## 一、背景与依据

| 来源 | 内容 |
|---|---|
| 外部监督者报告 §十 G 段 P0 | 建议 1 天 spike，回答四问后再决定是否迁移 |
| 用户 2026-11-13 20:0x | 「派发 Spike 四问给架构+开发」 |
| 守门人 SL-035 | 记录了 spike 四问内容与验收标准 |
| R6 | 本单不计入 R6 检验族实验（纯 spike 实测） |

---

## 二、四问清单（必须逐项回答）

| # | 问题 | 预期（据公开资料） | 为什么要问 |
|---|---|---|---|
| **1** | Alpha158 是否含基本面/另类因子？ | **否**，全为价量衍生技术表达式 | 决定能否替代现有因子体系 |
| **2** | Qlib 是否内置 PBO / CPCV / Purged KFold / Deflated Sharpe？ | **否** | 决定「过拟合防线」是否仍需自研 |
| **3** | T+1、ST±5%、100 股整数倍、佣金最低 5 元能否表达？ | **部分**：`trade_unit`/`min_cost`/`limit_threshold` 有，ST±5% 需按 `stock_st_period` 自建映射 | 决定业务规则保留层工作量 |
| **4** | 退市票（338 只）、202 期逐期成分池、as-of 流通股本市值能否进 `instruments`？ | **需自建**，无内置语义 | 决定数据层返工量 |

---

## 三、执行要求（硬性约束）

| 约束 | 说明 |
|---|---|
| **隔离环境** | Python 3.11 虚拟环境（非项目 3.14 解释器） |
| **只读** | 不修改 `src/`、不碰 `data/*.db`、不发预注册、不判 gate |
| **数据源** | 用我们自己的数据（`stock_daily` 导出 → Qlib 二进制格式） |
| **产出** | 四问实测表（逐项 PASS/FAIL + 证据命令/输出） |
| **交付** | `data/spike_qlib_155/spike_report.md` + 证据日志 |

---

## 四、验收标准（硬性）

| # | 验收项 | 通过标准 |
|---|---|---|
| 1 | 四问逐项 PASS/FAIL + 证据命令/输出 | 逐项给出，不可模糊 |
| 2 | 证据可复现 | 提供可复现命令与输出截图/日志 |
| 3 | 零改动 | `src/` 与 `data/*.db` 零改动（附 `git`/mtime 证据） |
| 4 | 一轮内完成 | 1 人日内完成（约 8 小时） |

---

## 五、交付物

| 文件 | 内容 |
|---|---|
| `data/spike_qlib_155/spike_report.md` | 四问实测表 + 证据命令/输出 + PASS/FAIL 结论 |
| `data/spike_qlib_155/evidence/` | 证据日志、命令输出截图、原始输出文件 |
| `data/spike_qlib_155/spike_summary.json` | 机器可读的 PASS/FAIL 结果 |

---

## 六、边界声明

- **不计入 R6**（纯 spike，非检验族实验）
- **不写生产库、不改 `src/`、不发预注册、不判 gate、不触样本外**
- **不改变现有代码/数据/配置**
- **仅产出 spike 报告，供后续决策参考**

---

## 七、依据链

外部监督者报告 §十 G 段 P0 / 守门人 SL-035 / 用户 2026-11-13 20:0x「派发 Spike 四问给架构+开发」/ `01-红线与约束.md` R1/R2/R3/R4/R5/R6/R7/R11/L23 / `PM-098`（裁定须联网核实） / `PM-099 §六` / `流转/台账回合编号规则.md`（唯一权威）。

---

## 附：执行提示词（会话正文，不落盘文件）

> **SL-SP-001 Spike 执行提示词**：
> 
> 1. 创建 Python 3.11 独立虚拟环境（`python -m venv venv_qlib_spike`），激活后 `pip install pyqlib`。
> 2. 将 `data/fusiontrader.db` 中的 `stock_daily`、`daily_market_cap`、`universe_snapshot` 导出为 Qlib 所需的二进制格式（参考 Qlib 文档 `scripts/dump_bin.py`）。
> 3. 运行 Qlib 官方 `examples/benchmarks/LightGBM/workflow_config_lightgbm_Alpha158.yaml`，验证 Alpha158 能否跑通。
> 4. **四问实测**：
>    - Q1：遍历 Alpha158 所有表达式，统计是否含基本面/另类字段（如 `PB`、`PE`、`ROE`、`news`、`sentiment` 等）。
>    - Q2：全文搜索 Qlib 源码 `PBO`/`CPCV`/`PurgedKFold`/`DeflatedSharpe`/`DSR`，确认是否内置。
>    - Q3：查阅 `trade_unit`/`min_cost`/`limit_threshold` 参数，测试 ST±5% 是否可通过 `stock_st_period` 映射实现。
>    - Q4：尝试将退市票（338 只）、202 期逐期成分池、as-of 流通股本市值写入 Qlib `instruments`，记录缺失字段。
> 5. 产出 `data/spike_qlib_155/spike_report.md`，四问逐项 PASS/FAIL + 证据命令/输出。
> 6. 验收：四项逐条给出可复现命令与输出；`src/` 与 `data/*.db` 零改动。

---

**派单编号**：SL-SP-001（Spike 段实扫最大 `000` +1）  
**派单时间**：2026-11-13 20:1x  
**编号规则**：`流转/台账回合编号规则.md`（唯一权威）