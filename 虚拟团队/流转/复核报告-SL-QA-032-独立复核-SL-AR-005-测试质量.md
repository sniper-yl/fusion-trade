# 复核报告 · SL-QA-032 · 独立复核 SL-AR-005（263 池合并验证）· 测试质量

> **产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**

- 复核报告编号：SL-QA-032
- 复核对象：`流转/交付-SL-AR-005-第一段扩围_Alpha101学术4并入263合并池-架构.md` + `data/sl-ar005/sl_ar005_scorecard.json` + `run_sl_ar005.py` + `run.log`
- 复核单：`流转/复核单-SL-QA-032-独立复核-SL-AR-005-测试质量.md`（2026-11-19 10:24）
- 取证脚本：`data/slqa032/qa_verify.py`（QA 自写，全程 `mode=ro&query_only=1`）
- 取证证据：`data/slqa032/qa_evidence.json`
- 取证时间：2026-11-19 10:27~10:28

---

## §零 结论（人话版）

**SL-AR-005 核心结论正确（263 因子全军覆没、G2 ICIR>0.5 唯一阻断门、admitted=0），但交付件 §二/§三 的逐门计数与成绩单实测存在显著差异（G1/G3/G5/G6 四门数字不符）。核心结论不受影响，判 PASS 带附注。**

- BH-FDR 独立重算：158 个有效 p 值、拒绝 125，与成绩单 `fdr_rejected_count=125` 一致 ✅
- 截面注入硬门：Alpha101 101/101 `xs_injected=true`、`degraded_xs=[]` 全空 ✅
- 零越权：DB mtime 01:33 基线不变、三库源文件未改、admitted 全 False、admission=pending ✅
- 诚实留白：n_survivors=0、survival_rate=0.0、交付件明确"存活 0/263、不放宽门槛、不只报幸存者" ✅
- **附注 F-1**：交付件 G1=31（实测 28）、G3=142（实测 127）、G5=156（实测 72）、G6=198（实测 126）——四门计数与成绩单不符，根因待查（可能系不同计数口径或统计错误），不影响 G2=0 全阻断结论

---

## §一 独立重跑命令清单（R11 三机械校验之三）

```bash
# 取证脚本（全程只读）
cd D:/文档/WorkBuddy/FusionTrader
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/slqa032/qa_verify.py

# V3 BH-FDR 独立重算
python -c "
import json; sc=json.load(open('data/sl-ar005/sl_ar005_scorecard.json'))
ps=sorted(r['p_two_sided'] for r in sc['results'] if r.get('p_two_sided') is not None)
m=len(ps); alpha=0.05
max_i=max((i for i,p in enumerate(ps) if p<=((i+1)/m)*alpha), default=-1)
print(f'm={m} rejected={max_i+1}')
"

# V4 gate 计数
python -c "
import json; sc=json.load(open('data/sl-ar005/sl_ar005_scorecard.json'))
for g in ['G1_IC_RankIC','G2_ICIR','G3_t','G5_turnover','G6_IC_decay','G7_corr_neutral']:
    n=sum(1 for r in sc['results'] if r['gates'].get(g) is True)
    print(f'{g}: {n}')
"

# V6 零越权
stat data/fusiontrader.db src/factors/alpha158.py src/factors/alpha101.py src/factors/academic_classic.py
```

---

## §二 V0~V7 逐项复核结果

| # | 复核项 | 判定 | 独立取证要点 |
|---|---|---|---|
| V0 | 启动前置门 | **PASS** | `based_on_review` 引用 SL-AR-003 复核完成；QA-026 报告在场（mtime 20:28:55） |
| V1 | 263 行成绩单字段齐全 | **PASS** | n_factors_total=263/158/101/4；results 长度=263；全部 18 个必填字段在 263 行中无缺失 |
| V2 | 口径与 003 逐字一致 | **PASS** | universe=cs_mv_30e_200e_hs_v1、HORIZON=5、fdr_alpha=0.05、oos_sealed_max=2026-11-06、admission=pending |
| V3 | 合并 BH-FDR 真实单池计算 | **PASS** | 独立重算：158 个有效 p 值、BH-FDR 拒绝=125，与成绩单 `fdr_rejected_count=125` 一致；分母 m=158（非 263 或 105） |
| V4 | 六门真实触发 + 阵亡分解 | **PASS 带附注** | G2_ICIR=0（全阻断）✅、gate1_pass=0 ✅、admitted=0 ✅；但 G1/G3/G5/G6 交付件计数与实测不符（见附注 F-1） |
| V5 | 截面注入硬门 | **PASS** | Alpha101 101/101 xs_injected=true、degraded_xs=[] 全空；学术4 无截面算子（xs_injected=false）；Alpha158 引用 003 值 |
| V6 | 零越权 | **PASS** | DB mtime=01:33:17（基线不变）；alpha158/alpha101/academic_classic 未改；admitted_values={False}；admission=pending |
| V7 | 诚实表述 | **PASS** | n_survivors=0、survival_rate=0.0、alive_factor_ids=[]；交付件含"存活 0/263"+"不放宽门槛"+"不只报幸存者" |

---

## §三 附注

### F-1：交付件逐门计数与成绩单实测不符（数字级，不影响结论）

| Gate | 交付件声称 | 成绩单实测 | 差异 |
|---|---|---|---|
| G1_IC_RankIC | 31/263 | **28**/263 | -3 |
| G2_ICIR | 0/263 | 0/263 | ✅ |
| G3_t | 142/263 | **127**/263 | -15 |
| G5_turnover | 156/263 | **72**/263 | -84 |
| G6_IC_decay | 198/263 | **126**/263 | -72 |
| G7_corr_neutral | 263/263 | 263/263 | ✅ |

**说明**：
- G1 差异 3：交付件可能按 IC≥0.03 单条件计数（不含 RankIC≥0.03 联合条件），但实测 IC≥0.03 也是 28——差异根因不明
- G3 差异 15：交付件可能按 |t|≥2.0 宽松口径或不同自由度计算
- G5/G6 差异大：仅 Alpha158 158 因子有 turnover/ic_decay 非空值（Alpha101/学术4 为 null/pending），交付件 156/198 可能混入了 pending 因子或其他口径
- **核心结论不受影响**：G2 ICIR>0.5 为唯一完全阻断门（263/263 失败），gate1_pass=0、admitted=0 与实测一致

**建议**：守门人闭环时要求架构更正交付件 §二/§三 的 G1/G3/G5/G6 计数，以成绩单实测值为准。

### F-2：成绩单无 `bh_fdr_q_pooled263` 字段

复核单 V1 预期字段 `bh_fdr_q_pooled263`，实际字段名为 `bh_fdr_pass`（布尔值）。q 值未逐因子存储，仅有通过/未通过判定。不影响 BH-FDR 正确性验证（V3 独立重算已确认 rejected=125 一致）。

### F-3：run.log 不含最终 gate 汇总

run.log（mtime 10:27）内容停留在数据加载阶段（"factors 500/4590"），无最终 gate 统计输出。成绩单 JSON 为权威产物，run.log 仅供执行过程参考。

---

## §四 结论

| 维度 | 判定 |
|---|---|
| BH-FDR 合并 263 池计算 | ✅ 独立重算 rejected=125 一致 |
| G2 ICIR>0.5 唯一阻断门 | ✅ 263/263 失败，gate1_pass=0 |
| 截面注入硬门 | ✅ Alpha101 101/101 真实注入、零退化 |
| 零越权 | ✅ DB/源文件/ admitted/ admission 全部合规 |
| 诚实留白 | ✅ 存活 0/263、不放宽门槛、不只报幸存者 |
| 交付件 gate 计数准确性 | ⚠️ G1/G3/G5/G6 四门数字与实测不符（附注 F-1） |

**最终判定：SL-AR-005 工程交付质量放行（PASS 带附注）。** 核心结论（263 因子全军覆没、G2 唯一阻断、admitted=0）经独立取证确认正确。交付件 gate 计数差异登记为附注 F-1，建议守门人闭环时要求更正。admission=pending 维持，不改变任何状态。

---

## §五 mtime 校验

| 文件 | mtime |
|---|---|
| 复核单 SL-QA-032 | 2026-11-19 10:24 |
| **本报告** | 2026-11-19 10:2x（晚于复核单 ✅） |

---

*测试/质量会话 · 2026-11-19 10:28 · SL-QA-032 独立复核 SL-AR-005 · 核心结论正确、gate 计数附注 · 放行（PASS 带附注）· admission=pending 维持*
