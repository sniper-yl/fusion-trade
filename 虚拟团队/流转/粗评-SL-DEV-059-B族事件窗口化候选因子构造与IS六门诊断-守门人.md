# 粗评：SL-DEV-059 · B 族事件窗口化候选因子构造与 IS 六门诊断 · 守门人

> **单号**：SL-DEV-059（#5046）｜**粗评回合**：AR-131（2026-12-23）
> **被评交付**：`交付-SL-DEV-059-B族事件窗口化候选因子构造与IS六门诊断-开发.md`（21,731B / 14:32，重做版）+ 脚本 + patch + JSON/CSV 诊断产物
> **背景**：首轮交付为假交付（占位 MD5 / 错 patch / 退化 JSON）被判未交付退回；本粗评只针对重做交付。
> **结论**：**PASS_WITH_CAVEAT（C-1~C-4，均不阻断）→ 转待复核，放行 SL-QA-139（#5047）R11**

---

## 一、亲核清单（守门人实测，不采信交付自述）

| # | 核项 | 守门人独立实测 | 判 |
|---|---|---|---|
| 1 | 五件 MD5（E1–E5） | 交付件 21,731B/14:32；脚本 447 行 MD5 `282e523b14dec746f28d8afebe671b4d`；patch 20,834B MD5 `6894d2ae…`；JSON `56fa85a3eec56b6ab8b37330132935f6`；CSV `6140567c6b1f3ae042df4d3c4bba65e5` —— 与交付 §七逐字一致 | ✅ |
| 2 | patch 等价性 | 基线 `f0811ad` 干净 worktree `git apply --check` rc=0；单 new-file patch；解出物 MD5 = 脚本 MD5；patch 域不含台账/索引域 | ✅ |
| 3 | JSON↔§二 六因子矩阵 | 逐项核对：dzjy_disc ic −0.0144/rankic −0.0092/icir −0.1753/t −2.504/p 0.01306；dzjy_amt 0.0159/0.0173/0.1796/2.565；lhb_net −0.0073/−0.0223/−0.1112/−1.588；lhb_freq −0.0074/−0.0232/−0.0644/−0.919；zt_first −0.0137/−0.0303/−0.1508/−2.153；zt_height 0.0337/−0.0046/0.2777/3.966/p 1.013e-4 —— 门判定 G1–G7 全部与 JSON 相符（6/6 至少一门不过→全淘汰） | ✅ |
| 4 | 预注册合规 | 6 因子定义与派单 §二逐条相等（脚本 definitions 实读）；无窗口搜索/阈值择优；Bonferroni m=6（实测仅 zt_height bonf6=True）；R3 未消耗、未跑 --official | ✅ |
| 5 | 30 日 as-of 窗口与 PIT | WIN_DAYS=30（`BETWEEN rb-29d AND rb`）；lhb 一律 `as_of` 入窗、禁 trade_date；大宗/涨停 trade_date≤rb；universe=`universe_snapshot_pit`（included=1 仅敏感性）；禁用表（stock_lianban/stock_dzjy_factor/席位）零引用 | ✅ |
| 6 | 零写库 | grep UPDATE/INSERT/DELETE/CREATE/to_sql/--official = 0（命中仅注释行）；只读 URI | ✅ |
| 7 | 禁改 sldev057 | `scripts/sldev057_pead_margin_is.py` MD5 `476cd4f0…` 未变；059 脚本 import 复用未改 | ✅ |
| 8 | 守门人独立复跑 | `/tmp/sldev059_ar131/` 全量重跑：**CSV 逐字节相等**（MD5 同 `6140567c…`）；JSON 深层相等（仅 generated_at/elapsed_s/head_commit_at_run 三运行态字段不同） | ✅ |
| 9 | 分段/敏感性 | segment 键实测：dzjy_disc pre2020 ic −0.0186/t −2.512、2020+ −0.0082/−0.912；zt_height pre2020 +0.0600/t 4.855、2020+ −0.0039/−0.419；dzjy_disc included 0.00077、ex_adj −0.0140；zt_height included 0.00387、ex_adj 0.03367/t 3.961 —— 与交付 §六逐项一致 | ✅ |
| 10 | hfq 面板统计 | codes_loaded 5,489 / code_load_failed 72 / no_bar_at_reb 35,160 / fwd_window_insufficient 65 / adj_jump_fwd_window 1,804 与 §七.1 一致 | ✅ |
| 11 | 单期手算抽核 | `lhb_net_mv_30d` @rb=2025-01-27：PIT universe 内按 (code,as_of) 手工 SQL 去重求和得 534 码，量级与分布同脚本同向（per_period_n 中位 444 一致） | ✅ |
| 12 | zt_height 伪信号判定 | ic_decay −1.0（G6=False，decay_valid_n=204）；ic +0.0337 vs rankic −0.0046 **符号翻转**；2020+ IC 转负；included=1 塌向 0.0039 → 唯一过 Bonferroni(6) 仍判「极值驱动伪强信号」——判定合理，采信 | ✅ |

## 二、CAVEAT（不阻断转复核；R11 须同核数字口径）

- **C-1（§1.3 数字口径错标）**：交付 §1.3「2024 年 18,666 行 / 15,869 组」实测系按 `trade_date` 统计（按 `as_of` 应为 18,668 / 15,871）；「2024 年 17,681 组 net_buy_amt>1」实为**全历史**值（2024 年实际 1,548）。定性结论「同 (code,as_of) 多行、分子逐行求和、分母去重」经脚本实读成立；数字口径错标不改变判定，但后续引用须按正确口径。
- **C-2（§七.2 样本量口径不一致）**：§七.2 dzjy「中位 369 / 最薄 39」与 §二 注（JSON 实测 366.5 / 38）不符；lhb「中位 507」与 JSON 444 不符，疑为载体级 vs 过滤后口径混用；不改变任何门判定。
- **C-3（§七.1 分母笔误）**：「占 35,365 的 5.1%」中 35,365 在 JSON 无对应（实测 no_bar_at_reb=35,160）；1,804 本身实测一致。
- **C-4（结论边界）**：6/6 淘汰、零候选送验；zt_height_30d 唯一过 Bonferroni(6) 亦判伪信号。全部结论标注「未经新样本外验证」；窗口重叠 t 膨胀 ≤1.114（交付 §三）已知悉，不构成淘汰结论的反证。

## 三、结论与放行

1. 重做交付**四件齐**（交付件 / patch / 脚本 / JSON+CSV）+ 台账 DEV-105 回合 → **构成有效交付**。
2. 判定 **6/6 淘汰**成立：事件族线第 11~16 次试验全部消耗，**IS 仍零可用因子**；B 族 30 日窗口化路线与本批结果一并收口（不宜再做窗口化变体）。
3. #5046 → **待复核**；放行 **SL-QA-139（#5047）** R11 独立复核（判据 = 独立派单件 §一 六项 + 本粗评 C-1~C-3 数字口径同核；报告落 `虚拟团队/流转/复核报告-SL-QA-139-…-测试质量.md`，复跑隔离 `/tmp/slqa139r/`）。

---

*策略线守门人 · 2026-12-23 · AR-131 · SL-DEV-059 粗评（PASS_WITH_CAVEAT，放行 SL-QA-139）*
