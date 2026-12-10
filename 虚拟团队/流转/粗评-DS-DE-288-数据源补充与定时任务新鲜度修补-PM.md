# 粗评（核收）· DS-DE-288 · UI 数据源补充 + 定时任务与新鲜度修补

**单号**：DS-DE-288｜**索引**：#603｜**PM 回合**：PM-1188｜**性质**：PM 受理检查 + 粗评（**PM 自查，非独立复核**，独立复核=R11 归测试质量）
**对象交付件**：`虚拟团队/流转/交付-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md`
**派单**：`虚拟团队/流转/派单-DS-DE-288-数据源补充与定时任务新鲜度修补-数据工程.md`（判据 E1~E6 + 反例 R1~R4）
**验收口径**：按 PM-1186 强化口径（数据侧逐页对照原型数据形态/口径 + 亲测实测，结构抽取仅作辅助证据）

---

## §一 结论（先说结论）

**结论：PARTIAL（未通过入库）**。

- E1 / E2 / E5 / E6 **通过**；R1、R4 **通过**。
- E3 **未全过**（repo 补丁到位，但已安装 systemd 未更新、未 daemon-reload、未跑生产全链）；E4 **未过**（新鲜度未恢复，PM 亲查库内日期未推进）。
- 反例 R2（定时任务异常未在 live 修复）、R3（新鲜度问题以「数据层状态/非本单范围」登记而非处置完成）**未拒**。
- 依据 §三-B「任一未验 = 交付不完整，PM 不予入库」+ §四「部分通过 → 如实列出未过项」→ **不予入库，转返工**（派单见 §六）。

---

## §二 PM 独立实测（不采信自述，命令 + 实际输出）

### 2.1 取证与红线

| 项 | 命令 | 实际输出（PM 亲跑，2026-12-09） | 判定 |
|---|---|---|---|
| 取证件数 | `ls data/dsde288/ \| wc -l` | **49**（交付件称 46，**只增不减**，新增为 J6 口径补件） | ✅ 非缩减 |
| 0 字节件 | `find data/dsde288 -type f -size 0 \| wc -l` | **0** | ✅ |
| 生产库 md5 | `md5sum data/fusiontrader.db data/fusiontrader_sim.db` | `faa0997371be679d04a043febb7b5a98` / `56214649246bbfba84bf72c0304226b1` | ✅ 与交付件 §E5 前后一致，本轮未写生产库 |
| 单测 | `pytest -q tests/test_dsde288_sources.py tests/test_dsde288_scheduled.py` | **11 passed**, 2 warnings in 5.20s | ✅ 与交付件 §E5 一致 |

### 2.2 E1/E2 五实例接口实测（PM 亲跑 curl 线上 8788）

| 实例 | 路由 | PM 实测 | 判定 |
|---|---|---|---|
| `dash:sec:quad` | `GET /api/sector/quad` | 200；`asof=2026-12-08`、`base_date=2026-12-01`、`fund_flow_asof=2026-12-08`、`count=31`；电子 `ret_5d=-0.01760…`、`x=-1.7601`（%）、`fund_flow=12879663582.0`、`y/fund_flow_yi=128.7966` | ✅ 真实数据、无 mock、x/y 单位已归一为原型口径 |
| `live:attr:piebox` | `GET /api/attr/piebox` | 200；`asof=2026-10-30`、`count=17`；医药生物 value=3434.0、n=3、pct=0.1540 | ⚠️ 源已接（sim 快照），**但快照本身过期**（见 2.3） |
| `bt:perf:curve` | `GET /api/backtest/equity?run_id=s3_threshold` | 200；`n_points=483`、first `2024-11-04 equity=100000.0`、last `2026-10-30 equity=110945.7957`、`partial=false`、`original_backtest_equity=false`、`verification_status=未验证 · 仅供研究参考` | ⚠️ 全曲线真实生成（非 partial 重建），但**不是原始生产 `backtest_equity`**，已显式标注，不冒充 |
| `bt:perf:mheat` | 复用 equity_curve | 交付件 `n_months=24`、`n_ret=23`、首月 null | ✅ 纯计算、未造数（随 curve 同源） |
| `bt:perf:pheat` | `GET /api/backtest/parameter-grid` | 200；20 格全负年化（`topN=5/stop=-4%` → `-35.8262%` … `topN=20/-8%` → `-11.5977%`）、`value=annual_return_pct`、`value_unit=percent`、`stop_loss_mode=daily_close` | ✅ 形状/口径与原型一致（原型 L554 note「topN × 止损线 → 年化%」）；负值是真实回测结果，**不是伪造** |

**原型口径逐实例核对（PM-1186 J6 数据侧口径）**：原型 L385（`横=5日涨幅 纵=资金流`）、L489（`仓位结构 · 行业集中度`）、L543（`净值曲线 · 基准：中证1000`）、L547（`月度收益热力图（%）`）、L553-554（`参数敏感性 · topN × 止损线 → 年化%`）——交付件 `prototype_correspondence.md` 对 5 实例的**数据形态 + 口径**声明与原型卡片/JS 逐字吻合（x=5 日涨幅百分数、y=资金流亿元、value=annual_return_pct）。前端渲染/着色归 DS-DEV-086 返工单，本单不评渲染。

### 2.3 E3 定时任务（PM 亲测：repo 补丁 ≠ 生产已修）

| 项 | 事实 | 判定 |
|---|---|---|
| repo 补丁 | `dsde231_postclose_refresh.py` 等待改 1200s 轮询（`ADJ_READY_MIN=5000` 未降）；`run_daily_chain.py` core step 失败/skipped 返 1；`de080_derive_limit_marks.py` 去硬编码 `2026-12-01` 改滚动 45 天；`de080_ingest_limit_marks.py` 修 no-missing NameError；两个 systemd unit 加 `After/Wants=fusiontrader-dsde242-adjfactor`、StartLimit 移 `[Unit]`；新增 `S_refresh_position_snapshot`（fail-closed） | ✅ repo 侧已修 |
| **已安装 unit** | `grep -n "After=\|Wants=\|StartLimit" /etc/systemd/system/fusiontrader-daily-chain.service` → **仅 14-15 行 `StartLimitIntervalSec/Burst` 仍在 [Service]，无 After/Wants** | ❌ **未安装、未 daemon-reload** |
| **生产全链** | 交付件自述：未跑 `S1→S2→S2b` 生产全链 | ❌ E3 未全过 |

### 2.4 E4 新鲜度（PM 亲查库内日期，只读 URI）

| 项 | 库内实测（`select max(...)`） | 交付件声明 | 判定 |
|---|---|---|---|
| `stock_daily` | **2026-12-08** | 最新 2026-12-08 | ✅ |
| `stock_limit_up` | **2026-12-04** | 最新 2026-12-04 | ❌ **未推进** |
| `stock_lianban` | **2026-12-04** | 最新 2026-12-04 | ❌ 未推进 |
| `market_snapshot` | **2026-12-04** | 最新 2026-12-04 | ❌ 未推进 |
| `position_snapshot`（prod） | **2026-11-03**（1 行） | 交付件 §一.1/§E4 称 `asof=2026-10-30` | ⚠️ 与 sim 库（`2026-10-30`，30 行）不一致；`/api/attr/piebox` asof=2026-10-30 取自 sim。**新鲜度仍未恢复**，且 prod/sim 两库口径差异需说明 |
| monitor 通过项 | 交付件称当前扫描 **4/25**；派单 §一 称 **5/27** | 交付件已如实披露差异 | ⚠️ 口径差异需给可复跑命令 |

---

## §三 逐条判据核对（§三-A / §三-B）

| 判据 | 判定 | 依据 |
|---|---|---|
| E1 五实例逐项处置 | ✅ 通过 | 每实例给真实表/库表/计算脚本 + 接口路径；原型数据形态/口径逐实例声明；无敷衍 |
| E2 接口返回真实数据 | ✅ 通过 | PM 亲跑 4 路由全 200，实测字段与交付件 summary 一致；无 mock 字段 |
| E3 定时任务排查与修复 | ❌ **未全过** | 见 2.3：repo 补丁到位，但已安装 unit 未更新、未 reload、未跑生产全链 → R2 未拒 |
| E4 新鲜度三项处置 | ❌ **未过** | 见 2.4：limit_up/lianban/market_snapshot 仍 2026-12-04，position_snapshot 仍 2026-10-30/2026-11-03 → R3 未拒 |
| E5 取证齐全 | ✅ 通过 | 49 件 0 空、wc_c.txt、md5 前后对照、pytest 输出；46→49 只增 |
| E6 不动红线 | ✅ 通过 | 生产库 md5 前后一致；无写库；无 mock；`ADJ_READY_MIN=5000` 未降；`stop_loss` 显式参数且默认 None |
| R1 禁造数 | ✅ 拒 | 未造数（fund_flow null 不填 0、value null、mheat 首月 null、pheat 负值如实） |
| R2 异常任务只登记不修 | ❌ **未拒** | live 层未修（未装/未 reload/未跑链） |
| R3 新鲜度搪塞 | ❌ **未拒** | 以「数据层状态/非本单范围/需下轮调度」登记，未处置完成 |
| R4 污染既有数据 | ✅ 拒 | md5 对照通过；临时 backup 已删；无覆盖写入 |

---

## §四 产品视角评审（PM 兼产品职责）

1. **原型口径一致性**：`sector_quad` 用 **equal_weight_by_stock**（非市值加权）计算行业 5 日涨幅——与原型 note「横=5日涨幅 纵=资金流」的**口径**一致，属【适配】（无市值权重源支撑时如实降格，未伪造市值加权），可接受；返工件须显式保留该口径声明，不得因「更像业界」改成市值加权而改口径。
2. **attr:piebox 的 value 基准**：取 `snapshot_date` 当日 `close_price` 而非现价，`value_basis` 明示——**这是正确选择**（用现价会伪造「当前持仓价值」），保留。
3. **perf:curve 的诚实度**：`partial=false` 但 `original_backtest_equity=false` + `verification_status=未验证 · 仅供研究参考` 明示，未冒充原始 `backtest_equity`——诚实，但**用户看到的净值曲线来自生成回测**，返工件须在页面上有可见标注路径（前端标注归 DS-DEV-086 返工，本单保留 `verification_status` 字段即可）。
4. **易用性风险**：pheat 20 格全负年化——若页面不做说明，用户会误读为「策略整体失效」。数据侧保留真实值是正确的（禁造正数）；「负值说明」的展示口径归前端，不在本单。

---

## §五 挂账项（不擅改、不补数）

- `bt:perf:curve` 原始 `backtest_equity` 为空 → 原始曲线不可复现，本轮用真实生成回测替代并已标注。
- prod/sim 两库 `position_snapshot` 日期不一致（2026-11-03 / 2026-10-30）→ 归 E4 返工件说明。
- 未通过 monitor 项（`daily_market_cap`/`factor_validation_results`/`macro_indicator`/`market_judgement`/`market_snapshot`/`share_capital`/`stock_*factor`/`stock_lhb*`/`stock_xdxr_event`/`stock_yjkb_report`/`stock_yjyg_report`/`universe_snapshot` 等）→ 逐项归 E4 返工件处置或说明归属。

---

## §六 返工派单

`虚拟团队/流转/派单-DS-DE-288-返工-生产调度落地与新鲜度实测-数据工程.md`（单号沿用 DS-DE-288，#603 状态 已派发→执行中；R11 适用，预取 **DS-QA-252**（DS-QA-249 已被 QA-249 占用、DS-QA-250 已被 QA-250 占用）；结案预取 **PM-1193**（PM-1186/1187/1189/1190/1191 已被占用，PM-1188 为本核收回合，**PM-1192 已被 DS-DEV-087 预取**，故 PM-1193 为下一可用结案号，再之后从 PM-1194 顺延））。

**结案门（不变）**：本单返工 PASS + R11 DS-QA-252 PASS + DS-DEV-086 返工（已复核通过）+ **用户逐页视觉确认 8788 且说「一致」** 才结案。

*项目经理（PM） · 2026-12-09 · PM-1188 · DS-DE-288 核收 PARTIAL 未通过入库 · 返工派单*