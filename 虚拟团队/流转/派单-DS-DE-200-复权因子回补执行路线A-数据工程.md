# 派单：DS-DE-200 · 复权因子回补执行（路线A local_tdx gbbq 单源）

> **单号**：DS-DE-200　**索引**：#423　**台账回合**：PM-577
> **派发角色**：PM　**承接角色**：**数据工程**
> **任务性质**：数据回补执行（协调线 PM 结案）
> **立单时间**：2026-11-26　**优先级**：P0 · 选股管道阻塞
>
> **前置**：架构 DS-AR-061 归一化口径已裁定（`架构判定-DS-AR-061-复权因子归一化口径裁定-架构.md`）。本单执行路线A，**PM 已实测纠偏两处架构实现线索**（见 §二）。

---

## §一 任务目标

按架构 DS-AR-061 路线A，用**本地 TDX gbbq 单源**回补 `stock_daily.adj_factor`，解除选股管道 R1 阻塞。

**回补范围**：
1. 主市场 11-21~11-25（5 交易日）
2. 270 只零因子标的历史全段

---

## §二 PM 实测纠偏（重要，勿照抄架构伪代码）

按用户准则"不采信要验证"，PM 亲测架构引用的实现线索，发现两处不符，**数据工程实现时须按实测纠正**：

| # | 架构伪代码/参考写法 | PM 实测 | 纠偏 |
|---|---|---|---|
| 1 | `from pytdx.reader.gbbq_reader import GbbqReader` + `GbbqReader(path)` | ❌ **TypeError**（`GbbqReader()` 无参构造、无 `.read()`）| 正确：`from pytdx.reader import GbbqReader` + `GbbqReader().get_df(str(gbbq_path))` |
| 2 | 复用 `scripts/run_adjfactor_backfill.py`（引用为参考） | 该脚本**主源是 baostock**（`bulk_baostock`/`probe_baostock`）、gbbq 仅作零事件举证、硬编码 `D:\new_tdx\...` Windows 路径 | **不要复用**。须新写路线A脚本，主源=local_tdx gbbq |

**gbbq 数据实测（路线A数据源已确认可用）**：
- 路径：`/home/kelvin/tdx_data/new_tdx/T0002/hq_cache/gbbq`
- category=1（除权除息事件）：**64102 行 / 6008 代码**
- 日期范围：1990-03-01 ~ 2026-12-08
- 列：`market, code, datetime, category, hongli_panqianliutong, peigujia_qianzongguben, songgu_qianzongguben, peigu_houzongguben`

---

## §三 回补算法（架构 DS-AR-061 路线A，数据字典 §二 定版）

**递推公式**：
```
上市首日 f=1.0
逐事件累乘 f *= P_prev / ref
ref = (P_prev - D + 配股价×配股率) / (1 + 送股率 + 配股率)
```
- **前视截断**：`ev_date <= trade_date` 才参与（`ASOF_CUTOFF=20261030` 沿用）
- **P_prev 来源**：本地 TDX `.day` 文件全历史（库内 stock_daily 仅 483 交易日，不可作事件日前收盘来源）
- **零事件边界**（架构 §4.1）：
  - 查成功 + 确实零事件 + 本地无除权记录 → 派生 1.0
  - 查成功 + 零事件 + 本地**有**除权记录 → 口径矛盾，留 NULL、进质量台账
  - 查失败 → 留 NULL、进质量台账
- **禁用清单**：baostock `foreAdjustFactor` **永久禁用**（前复权≈1.0，量级不符）；`backAdjustFactor` **仅月度抽查、不写库、不覆盖 TDX**

---

## §四 验收门槛（逐项可勾选）

- [ ] **判据 1**：回补后主市场 11-21~11-25 `adj_factor` 非空率 ≥ 99%（逐日统计）
- [ ] **判据 2**：270 只零因子标的历史非空率达标（按架构 J1≤0.15%/J2≤0.20%，异常票留痕不造数）
- [ ] **判据 3**：`source_tag=tdx_gbbq`、`vendor=tdx_local`、`source=post_close`
- [ ] **判据 4**：J1（逐事件乘数残差）/J2（票内归一化序列偏差）全通过，J3 超限清单机械输出
- [ ] **判据 5**：六步写库留痕（备份→副本验证→主库→前后指纹→fp_diff→新锚点），fp_diff 仅含 stock_daily.adj_factor
- [ ] **判据 6**：零越权——不碰 fusiontrader.db 以外库、不判 gate、不触 OOS、不起子代理、不用 baostock 值覆盖/修正 TDX

---

## §五 交付物

| # | 文件/路径 | 性质 |
|---|-----------|------|
| 1 | `scripts/dsde200_backfill_adjfactor_routeA.py` | 新增（路线A 回补脚本） |
| 2 | `data/dsde200/backfill_report.md` | 新增（回补前后非空率 + J1/J2 + fp_diff + 六步留痕） |
| 3 | `虚拟团队/流转/交付-DS-DE-200-复权因子回补执行-数据工程.md` | 新增（交付报告） |

---

## §六 交付后流程

1. 数据工程交付 → PM 粗评（**PM 亲查生产库非空率验证，不只读交付件**）
2. PM 粗评 PASS → PM 派测试 R11（DS-QA-XXX）
3. 测试复核到账 → PM 采信结案

---

## §七 硬边界

- ❌ 不碰 `data/fusiontrader.db` 以外的任何库
- ❌ 不判 gate、不触 OOS、不升 admission、不起子代理
- ❌ 不得用 baostock 值覆盖/修正 TDX（backAdjustFactor 仅月度抽查、不入库）
- ❌ foreAdjustFactor 永久禁用
- ❌ 不改既有清单/规范/裁定原文（R7）

---

*PM 派单 · 2026-11-26 · DS-DE-200*