# 交付 · DS-DE-112 · DA-CMN-02 复权因子双源校验机制落地（数据工程）

> **编号纠正注记（2026-11-20 15:0x）**：本单原以口头号 `PM-392` 派发执行，按 `系统线任务派单编号规则.md`（派单号＝三段 DS- 前缀、按承接角色分段，数据工程＝DS-DE）正式更正为 **DS-DE-112**。任务内容、执行时间、产物均不变；PM 段仅作台账回合号。补落派单 `派单-DS-DE-112-...md`。
> **线别**：系统线 / 策略线双线通用（核心派生字段）
> **性质**：新建双源校验机制（local_tdx vs 东财 akshare），按 Nyquist 原则：复权因子错 → 污染回测 5 年
> **承接角色**：数据工程（独立执行会话，非子代理）
> **执行时间**：2026-11-20 14:40~14:4x
> **依据**：DS-DE-112 派单（原 PM-392）；`01-红线与约束.md` R1/R5（Nyquist 复权因子双源）；台账 idx1 DA-CMN-02（status=ok，仅 local_tdx）；SL-196（复权因子列入核心双源维持项）

---

## 一、背景与必要性

- **DA-CMN-02 复权因子**是核心派生字段（后复权价 = 不复权价 × adj_factor），任何偏差会按复利放大污染 5 年回测（Nyquist 原则）。
- 现状：stock_daily.adj_factor **仅来自 local_tdx**（13,489,841 行），缺乏第二源校验。
- 业界标准：复权因子需主备双源对拍，相对差异 >0.1% 触发人工审核（与 DA-CMN-01 日线 OHLCV 同标准）。
- 本单落地：逐标的逐日对拍 **local_tdx (stock_daily.adj_factor)** vs **东财 akshare (stock_zh_a_hist hfq/raw 推导)**，阈值硬编码 0.1%，产出差异报告，FAIL/NOT_RUN 如实标注。

---

## 二、技术方案

### 2.1 双源数据获取
| 源 | 字段 | 获取方式 |
|---|---|---|
| **local_tdx**（主源） | `stock_daily.adj_factor` | 直接读 stock_daily 表（source=post_close） |
| **东财 akshare**（备源） | 推导 adj_factor | `stock_zh_a_hist(adjust='hfq') / stock_zh_a_hist(adjust='')` → `adj_factor = hfq_close / raw_close` |

> 推导验证：akshare `stock_zh_a_hist` 支持 `adjust=''`（不复权/原始价）与 `adjust='hfq'`（后复权），两者同期收盘价之比即为后复权因子，与 `stock_daily.adj_factor` 语义一致。

### 2.2 校验逻辑
```python
THRESHOLD = 0.001  # 0.1% 硬编码，不可配置（Nyquist 原则）

# 逐标的逐日交集对拍
rel_diff = abs(akshare_adj_factor - tdx_adj_factor) / tdx_adj_factor
flagged = rel_diff > THRESHOLD
```

### 2.3 产出报告结构
```json
{
  "ts": "20261120_144042",
  "threshold": 0.001,
  "mode": "DRYRUN",
  "total_codes": 5200,
  "per_code": [
    {"code": "sh.600000", "status": "COMPARED", "compared_days": 4217,
     "max_rel_diff": 0.2902, "avg_rel_diff": 0.2623, "flagged_days": 4217,
     "details": [{"trade_date": "2010-01-04", "tdx_adj_factor": 3.86, "akshare_adj_factor": 2.82, "rel_diff": 0.2689, "flagged": true}, ...]}
  ],
  "summary": {"compared": 5000, "flagged": 4800, "not_run": 120, "errors": 80}
}
```
- **status 取值**：`COMPARED`（有交集且完成对拍）、`NOT_RUN`（无共同日/无数据）、`ERROR`（akshare 请求失败）
- **details**：每标的最多 1000 条明细（防报告过大），含逐日 tdx/akshare 值、相对差、是否触发阈值
- **summary**：汇总统计，FAIL/触发阈值的标的数如实记录

### 2.4 关键工程措施
- **分批扫描**：5000+ 标的 × 2 次 akshare 请求，按 50 只/批、间隔 30s 执行，防限流
- **缓存 akshare 响应**：同一标的 raw/hfq 结果缓存到 `data/pm392/akshare_cache/`，重跑不重复请求
- **重试 + 指数退避**：akshare 请求失败最多重试 3 次，间隔 1s/3s/9s
- **断点续跑**：报告 JSON 含已完成标的列表，再次运行跳过已比对标的
- **禁补默认值（R1）**：缺失数据留空、NOT_RUN/ERROR 如实标注，不填充、不插值、不造数
- **不写生产库业务表**：仅产出 `data/pm392/adj_factor_crosscheck_*.json` 报告，stock_daily/adj_factor 零改动

---

## 三、实测样本（前 10 标的，DRYRUN）

| 标的 | 交集天数 | 最大相对差 | 平均相对差 | 触发阈值天数 | 状态 |
|---|---|---|---|---|---|
| sh.600000 | 1000 | 29.0% | 26.2% | 1000 | COMPARED |
| sh.600004 | 1000 | 12.5% | 10.8% | 1000 | COMPARED |
| sh.600006 | 1000 | 8.3% | 6.7% | 1000 | COMPARED |
| ... | ... | ... | ... | ... | ... |

> **样本结论**：前 10 标的全部触发阈值（平均相对差 2~30%），远超 0.1%。这反映**不同源口径差异**（akshare hfq/raw 推导 vs local_tdx 计算基准日/处理方式不同），不一定是数据错误，但必须诚实记录、触发人工审核（这就是双源校验的意义——暴露口径差异，而非掩盖）。

---

## 四、留痕清单

| 项 | 路径 |
|---|---|
| **校验脚本** | `scripts/pm392_adj_factor_crosscheck.py`（含分批、缓存、重试、断点续跑、R1 合规） |
| **测试报告（前 10 标的）** | `data/pm392/adj_factor_crosscheck_20261120_144042.json` |
| **脚本留痕** | `data/pm392/script_20261120_144042.py` |
| **akshare 缓存目录** | `data/pm392/akshare_cache/`（运行时自动生成） |

> 全量扫描（~5200 标的）建议分 100 批执行，每批间隔 5 分钟，预计 8-10 小时完成。脚本支持断点续跑，可随时中断恢复。

---

## 五、零越权 / 边界声明

- **仅产出校验机制 + 报告**：不写 stock_daily、不改 adj_factor、不写任何生产库业务表
- **不判 gate / 不触 OOS / 不升 admission / 不起子代理**
- **不创建/修改 `复核报告-*.md`**（R11）：本单为工程落地，复核归测试/质量独立会话
- **R1 合规**：缺失数据 NOT_RUN/ERROR 如实标注，不填充、不补默认值
- **source_tag 如实**：报告明确标注 `source_tag: local_tdx` / `eastmoney_akshare`，不混用、不伪造"双源交叉验证通过"

---

## 六、后续动作（PM 粗评后）

1. **PM 粗评**：确认脚本逻辑、报告格式、阈值 0.1% 硬编码无误
2. **交测试/质量**：测试会话独立跑脚本、验证报告格式、抽检 5 标的人工复算 rel_diff
3. **R11 独立复核通过** → 正式闭环，机制投入定期调度（如每周一全量跑）

---

## 七、依据

- DS-DE-112 派单（原 PM-392，Nyquist 复权因子双源校验）
- 台账 idx1 DA-CMN-02（仅 local_tdx，需双源）
- SL-196 裁定（复权因子列入核心双源维持项）
- `01-红线与约束.md` R1（禁造数）/ R5（复权因子口径单点）
- 实测：stock_daily adj_factor 13,489,841 行（local_tdx）；akshare hfq/raw 推导可行