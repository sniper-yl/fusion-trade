# 交付补注记 · SL-DE-116 · DA-CMN-06 抽查源改 NeoData MCP（返工 v2）

- **单号**：SL-DE-116（策略线，守门人派发）· 返工
- **资产**：DA-CMN-06 流通市值（派生）
- **执行**：数据工程（真独立会话）
- **日期**：2026-11-21
- **证据**：`data/slde116/spotcheck/spotcheck_v2_neodata_20261121_200303.json`；脚本 `scripts/slde116_spotcheck_v2_neodata.py`

> 本补注记为 SL-DE-116 **返工 v2**，按守门人 19:36 核实要求，将抽查对比源由腾讯财经改为 **mcp__neodata__market_cap**，口径改为**直接比 NeoData `circulating_shares` vs 本地反推流通股本**。

---

## 一、返工改动

| 项 | 首版（2026-11-20） | 返工 v2（本次） |
|---|---|---|
| 抽查对比源 | 腾讯财经 qt.gtimg.cn | **mcp__neodata__market_cap**（SL-214 R1 改源） |
| 对比口径 | 两边各自 市值÷现价 反推股本 | **直接比 NeoData circulating_shares vs 本地 daily_market_cap.circulating_mv÷close** |
| 独立性标注 | external_tencent_quote | neodata_mcp_market_cap（裁定 Q2：**疑同源/仅 B 类可用性**，非 A 类独立） |

选样：当期 universe_snapshot（2026-10-30）流通市值升序三等分各档等距取 **12 只**（确定性非随机，禁造数）。主源 as-of 2026-11-19。阈值 0.1% 硬编码未放宽。

## 二、抽查结果（12 只，2 AUDIT 如实）

| 代码 | 档 | 本地流通股本 | NeoData 流通股本 | rel | 状态 |
|---|---|---|---|---|---|
| sz.001400 | small | 0.3221 亿 | 0.3221 亿 | 0.00% | COMPARED |
| sz.300421 | small | 2.3340 亿 | 2.3340 亿 | 0.00% | COMPARED |
| sh.603035 | small | 3.6635 亿 | 3.6635 亿 | 0.00% | COMPARED |
| sz.002540 | small | 8.5820 亿 | 8.5820 亿 | 0.00% | COMPARED |
| **sh.688237** | mid | 0.8968 亿 | 0.8996 亿 | **0.31%** | **AUDIT** |
| sz.002951 | mid | 4.0112 亿 | 4.0112 亿 | 0.00% | COMPARED |
| sz.300997 | mid | 3.9459 亿 | 3.9459 亿 | 0.00% | COMPARED |
| sh.600780 | mid | 11.4650 亿 | 11.4650 亿 | 0.00% | COMPARED |
| **sz.002881** | large | 2.2387 亿 | 1.8363 亿 | **17.97%** | **AUDIT** |
| sz.002975 | large | 1.3824 亿 | 1.3824 亿 | 0.00% | COMPARED |
| sh.603118 | large | 7.8728 亿 | 7.8728 亿 | 0.00% | COMPARED |
| sz.300738 | large | 9.8493 亿 | 9.8493 亿 | 0.00% | COMPARED |

- **summary**：compared 10 / **audit 2** / not_run 0 / errors 0
- **AUDIT 2 项**：sz.002881（rel 17.97%）、sh.688237（rel 0.31%）——与 SL-DE-116 首跑、SL-DE-118 独立源验证**三方一致**
- 复核方向：限售扣除口径分歧（本地/东财宽口径 vs NeoData/腾讯/iFinD 严口径），对照巨潮/公司解禁公告核实，**本单不裁决**

## 三、结论（如实）

1. **抽查源已按返工改为 NeoData MCP**，口径改为直接比流通股本，重跑 ≥10 只（实际 12 只）
2. **2 项 AUDIT 如实留痕**，与已知差异吻合，证明抽查机制对真实口径分歧有判别力
3. **10 只 0 差异的原因（如实）**：本地 daily_market_cap 与 NeoData 在多数票上流通股本口径一致（同源自 akshare/东财系），故恒等；差异仅在限售扣除口径不同的票（002881/688237）暴露——这与裁定 Q2"NeoData 疑同源/仅 B 类"一致，**NeoData 作抽查源对"同源票"判别力有限，但对"口径分歧票"仍能检出**
4. **本单为东财主源 + NeoData 独立源抽查，非双源互验，不写"双源交叉验证通过"**（PM-088）

## 四、零越权声明

mode=ro 读（生产库 mtime 未变）；未写生产库业务表（daily_market_cap/share_capital 未动）；未改 src/；未判 gate1（仍 0/23）；未触 OOS；未起子代理；未创建 `复核报告-*.md`（R11）；无造数（R1，NeoData 未返回如实 NOT_RUN，本次 0 例）；未碰 status/admission/health（DA-CMN-06 已 admitted，DE-135，本单不升不降）。

**依据**：SL-214 R1（NeoData 改源）；返工单；裁定 SL-AR-021 Q2（NeoData B 类疑同源）；SL-DE-118 独立源验证；PM-088；R1/R5/R7/R11。
