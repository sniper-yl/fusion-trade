# 派单：SL-QA-167 · 独立复核 SL-DEV-069 SL-2 panel 检验管线组装（段 1+2+4 返工 .3）· 测试质量

> **单号**：SL-QA-167（#5101，策略线）｜**台账回合**：SL-490（本回合立单并派发）｜**立单时间**：2026-12-31
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **被复核单**：SL-DEV-069（#5099，开发交付 `.3`，SL-483 返工）｜**守门人粗评**：PASS（`粗评-SL-DEV-069-SL2-panel检验管线组装-守门人.md`，SL-490）
> **R11 依据**：SL-DEV-069 派单 §八「粗评 PASS 后另取 `SL-QA-*` 派 R11 独立复核」。

```yaml
conflict:
  writes_tables: []
  reads_tables: ["stock_daily", "stock_tradability", "universe_snapshot_pit", "universe_tradable_pit", "stock_industry", "concept_membership", "stock_st_history", "trade_calendar", "factor_validation_results", "custom_factor_registry", "factor_pool_scale"]
  external_source: ""
  workspace_paths: [".worktrees/SL-QA-167"]
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2026-12-31 20:35 起）

| 项 | 结果 |
|---|---|
| 索引三源一致 | #5099 SL-DEV-069 索引「执行中」/ 台账 SL-490 粗评 PASS / 交付 `.3` + 粗评件 + `_evidence/SL-DEV-069/` 在流转根与 outbox `SL-DEV-069.3` |
| 粗评 | PASS（SL-490；SL-483 五项返工闭合，段 3 A2 按 SL-483 口径另开） |
| 卡与票 | `sign r11` → 卡 `tasks/test/SL-DEV-069.json`，`state/todo/R11_SL-DEV-069.md`；本复核单另票 `SL-QA-167.1`（qa/check/P0/attempt=1） |
| 派单件前置机检 | `pre_dispatch_check.sh SL-QA-167` rc=0；`fingerprint_check.py verify-dispatch --tid SL-QA-167` G-4 6/6 |
| 台账水位 | 末回合 PM-1804 / SL-489；本回合 SL-490 |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-167`（票 `_queue/inbox/SL-QA-167.1.md`，领票后核对 attempt）；
2. **角色**：QA（测试/质量），票 role=qa / stage=check；
3. **指针**：本文件；
4. **交付物目录**：`虚拟团队/流转/_queue/outbox/SL-QA-167.1/`（复核报告 + DONE + `_evidence/SL-QA-167/`）；
5. **盖章**：`seal`（机械体检 fail-closed）。

## §二 取件指纹（G-4，机出，禁止手抄）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DEV-069-SL2-panel检验管线组装-开发.md` | 26968 | 1798703824 | `8070106ea78908f5be548002de3c713d` |
| `虚拟团队/流转/粗评-SL-DEV-069-SL2-panel检验管线组装-守门人.md` | 5826 | 1798721098 | `a4e4900c00ead7ac33b2d36fd9680552` |
| `虚拟团队/流转/交付-SL-DEV-069-SL2-panel检验管线组装-开发.md` | 10537 | 1798720874 | `1d8581b67b9c1c1e7e9eb383313e94d2` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-069.3/交付-SL-DEV-069-SL2-panel检验管线组装-开发.md` | 10590 | 1798720055 | `82847feea4c133254a345655928b6f28` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-069.3/patch-SL-DEV-069-SL2-panel检验管线组装.patch` | 63499 | 1798719995 | `27dd4896fc4f6df80319ae71c87d716a` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-069.3/DONE_SL-DEV-069.md` | 251 | 1798720101 | `545580de140f010ec2b2a0afa2c92414` |

> 说明：流转根交付件与 outbox 封章件的唯一差异＝受理人就地补齐 `解释器` 行（纯形式项，SL-490 登记，MD5 `82847fee…`→`1d8581b6…`），实质内容与证据一字未改。

## §三 写作用域

只读：不写生产库、不改源码、不写 `data/`、不跑回测/OOS；可建 `.worktrees/SL-QA-167` 独立复跑（基于 clean HEAD `0eadbbba`）；禁止 `npm run build`、禁改 `web/dist`；生产库只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`（`writes_tables: []`）。

## §四 必核项（C1–C12，逐条给 PASS/FAIL + 证据）

| # | 判据 | 方法 |
|---|---|---|
| C1 | 封章件形式与指纹独立复算 | outbox `SL-DEV-069.3` 三件 + `_evidence/SL-DEV-069/` 10 件 MD5 复算；流转根交付件与 outbox 差异仅解释器行；DONE front-matter 与票面一致 |
| C2 | patch 对 clean HEAD 独立复跑 | `git worktree add --detach .worktrees/SL-QA-167 HEAD` + `git apply --check` + `git apply` + `git diff --stat`；12 文件（`scripts/sldev069_panel_screen.py`、`src/factors/{panel_engine,testing,validation,deflated_sharpe,cost_model,pit_filters}.py`、`tests/test_sl2_{pipeline,sl1_wiring,copy_gate}.py`、`web/server.py`、`DashboardView.tsx`）；入口命名偏差 `sldev069_panel_screen.py` 已由守门人确认 |
| C3 | 交付件形式与 Evidence Matrix | 首行 `# 交付：SL-DEV-069`、三必答声明、`## Evidence Matrix` 七列含 `解释器` 行（受理人补齐后 `interpreter_version_check` PASS 3.14.10）；E1–E10 路径/size/mtime/MD5 逐行复算；命令均为 `.venv/bin/python` |
| C4 | SL-483 ① 段 2 检验/校正接线 | 读 `src/factors/testing.py`（`resolve_m`）与 `deflated_sharpe.py`（`resolve_m_total`）：`m_cum=170` 读自 `data/trials_ledger.json` `r6_ledger.trial_cells`，`m=m_cum+m_batch`、`α_Bonf=0.05/m`；缺账本/`m_batch=None`/超冻结格数 fail-closed；独立跑 `sldev069_panel_screen.py` 对应校验或 pytest 复算 E9 三种 raise + 正常值 `m=176, alpha=0.05/176` |
| C5 | SL-483 ② A1 SL-1 回归算例 | 复跑 `sl1-regression`：F-1 `0.0357/0.0729` 过、F-6 `0.0316/0.0527` 过、limit_streak `IC +0.0361 / RankIC −0.0011` 被 G1 否决且 `flip_allowed=false`；预期值读自 SL-1 锁定原件 `data/sldev061/is_matrix_20261224_085521.json`（463 期），未改预期/门槛 |
| C6 | A4 截面日期对齐 | `align_entry_exit` / `compute_exec_returns`：t 收盘定稿→t+1 开盘入→t+1+H 开盘出；不可成交顺延 ≤2 交易日、逾期弃单留痕；统计标签（收盘窗口）与可执行收益分列；复跑 `align-a4`（真实日历/停牌/行情只读）`pass=true` |
| C7 | A5 PIT/可交易性 + A6 成本 | 双表取交（`universe_snapshot_pit`∩`universe_tradable_pit`）+ 默认排除北交所 + `stock_tradability` 过滤 + `stock_st_history`（`sz.000078` caveat 保留）+ `adj_factor` 单一复权口径；成本参数万 2.5/最低 5 元/卖 5bp 印花/双边 0.1bp 过户/滑点 10·20bp；G5 货币净收益；最低佣金临界 `notional=20,000` 对拍（E3 10 passed） |
| C8 | A7 多重校正 m 口径 | `m` 唯一来自 `data/trials_ledger.json`（`trial_cells=170`）+ 预注册冻结 `m_batch`，`α=0.05/m`；Bonferroni 主判、Holm/BH 诊断；缺账本拒跑（E9）；本轮 `m_batch` 未冻结故 `screen` rc=2 fail-closed（E8），**不属缺陷** |
| C9 | A8 Dashboard 旧文案清理 | `web/src/components/DashboardView.tsx` 已 import/使用 `UNVERIFIED`（`../copy`）、`web/server.py` 文档串同步；`grep -rn "未验证 · 仅供研究参考" src web/server.py web/src` 0 命中；`git status --short web/dist` 空；copy gate 4 passed；未执行 `npm run build` |
| C10 | A3 可复跑 + R1–R6 反例 | `repro` run1_md5=run2_md5（`b28f7bd4…`）`identical=true`；`counter` R1–R5 全过（未来快照拒绝/异号禁翻/缺账本与超格 raise/写语句 0 命中/停牌顺延与弃单留痕）；R6 copy gate；pytest 三文件 23 passed |
| C11 | 范围与段 3 边界（零写库） | patch 12 文件未越 §十④ 边界（命名偏差已确认）；段 3 A2 全量过筛按 SL-483 口径「待返工验收+R11 后另开」，本轮仅复核段 1+2+4；`writes_tables: []`，代码连接只读，未触 82G 历史库、未触 OOS |
| C12 | 独立性与结论 | 未采信 dev 自证；结论口径 PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）；文末独立性声明 |

## §五 交付物与验收

- `复核报告-SL-QA-167-R11独立复核-SL-DEV-069-SL2-panel检验管线组装-测试质量.md`（含 C1–C12 逐条证据 + Evidence Matrix + 结论 + 独立性声明，首屏真独立署名）；
- `DONE_SL-QA-167.md` + `_evidence/SL-QA-167/`（落 outbox `SL-QA-167.1/` 并同批导出流转根 `虚拟团队/流转/`）；
- 结论口径：PASS / PASS_WITH_CAVEAT（列 CAVEAT）/ FAIL（列阻塞项）。
