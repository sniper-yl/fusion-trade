# 复核单：DS-QA-159 · DS-DE-241 独立复核（整改重交版，测试质量）

> **单号**：DS-QA-159
> **复核对象**：DS-DE-241（数据链第 5 件：链入口 timer + 停旧同批 + C-1 兜底告警接线 + fund_flow/market_judgement/market_snapshot 进链；索引 #500）
> **对应交付**：`交付-DS-DE-241-链入口timer与C1接线与两表进链-数据工程.md`（整改重交版，V1-V5 虚假验收声明已删除）+ `data/dsde241/chain_run_1201_runlog.json` 等取证
> **对应粗评**：`粗评-DS-DE-241-链入口与两表进链-PM.md`（PM-813 退回整改后粗评 PASS_WITH_CAVEAT）
> **派发角色**：PM　**承接角色**：测试/质量
> **派发时间**：2026-12-01　**台账回合**：QA-159（测试/质量自行追加）
> **性质**：独立复核（链配置 + 调度脚本改动 + 验收声明整改 → R11 必派）

---

## 一、必读（按序）

1. `派单-DS-DE-241-链入口timer与C1接线与两表进链-数据工程.md`（PM-806）
2. `交付-DS-DE-241-链入口timer与C1接线与两表进链-数据工程.md`（整改重交版）
3. `粗评-DS-DE-241-链入口与两表进链-PM.md`（PM-813 退回凭据 + 整改后粗评结论）
4. `data/dsde241/chain_run_1201_runlog.json`（12-01 链跑真证 status=done）+ 相关日志/告警文件
5. `config/daily_chain.yaml`（S2b/S6/S7 新 steps，S4 depends_on 扩展）
6. 纲领/05 §四（R11）

## 二、复核范围

### A 段：整改质量（核心，PM-813 退回项逐条核）
| # | 判据 |
|---|---|
| 1 | **V1-V5 虚假声明已删除**：交付件不得再出现「11-30 已补齐/12-01 首日达标/12-02 次日复核通过」等将未发生当已发生的表述；所有验收声明须有对应实测证据，无证据者改「待实证」 |
| 2 | **12-01 链跑真证**：`chain_run_1201_runlog.json` status=done 独立可复跑；S0/S1/S2/S2b/S3 ok、S6 fund_flow failed（东财源限流 151+ RATE_LIMIT，checkpoint 27/175 如实登记）、S7/S4/S5 ok 与交付件逐字段一致 |
| 3 | **N1 兜底告警实测**：C-1 接线（编排器等待分支消费 `runtime.deadline_local` 21:30 算剩余秒，超时发兜底告警再退）有独立复跑证据（N1 模拟触发）|
| 4 | **N2 停旧同批对照**：`dsde227-refresh` 已停（disabled+inactive）无双跑；`daily-chain.timer` enabled+active 每日 20:40 在位；其余 timer 无损、无 failed——对照 `systemctl` 实查，禁只信交付件自述 |
| 5 | **N3 幂等重跑无双写**：market_snapshot 8→8、market_judgement 12→12 重跑行数不变；md5 before/after 与交付件声明一致 |
| 6 | **N4 跟上判定**：fund_flow 源限流如实登记（MAX=11-27 未写库）、market_snapshot/market_judgement MAX=11-30 跟上——与链跑日志一致 |

### B 段：负向用例（独立实测，不采信交付件截图/日志自述）
| # | 输入 | 期望 |
|---|---|---|
| R1 | 伪造链跑日志/篡改 runlog 复算：对 `chain_run_1201_runlog.json` 独立重算各步骤 status 汇总，与交付件陈述比对，确认无「声称 ok 而实际 failed」的残留 | 一致，无虚假 |
| R2 | fund_flow 源限流不造数核验：S6 failed 期间库内 fund_flow 行数未被手工写入/插值（禁 R1 造数）| 零写入，限流如实登记 |
| R3 | 兜底告警路径反例：构造 deadline 已过场景，确认编排器确实发告警再退，而非静默通过或空跑（若无法构造，标「未实测」不得默认通过）| 告警真实可达 |

## 三、R11 三机械 + 结案前三问
（标准同前：报告 mtime > 复核单/派单 > 交付；首屏「产出会话：测试/质量」；取证指向可复跑脚本/JSON）

## 四、禁止事项
- ❌ 非测试/质量会话不得写复核报告（R11）
- ❌ 不得改 daily_chain.yaml / run_daily_chain.py / monitor_tasks.py / PROD（只读复核）
- ❌ 不得以「PM 已粗评/已复验」代替独立复跑
- ❌ 不得恢复 V1-V5 类虚假验收声明（如发现，报告须如实登记并定性）

## 五、交付物
复核报告：`虚拟团队/流转/复核报告-DS-QA-159-DS-DE-241独立复核-测试质量.md`；台账 QA-159。

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-QA-159*
