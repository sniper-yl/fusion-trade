# 交付：DS-DE-258 · 停更数据取数自动化收编进 daily_chain（消灭手动更新）

- 线别：系统线 · 角色：数据工程 · 索引 #537 · 派单 PM-910 · 前置核查通过（256 路径登记首批交付已实证）
- 执行范围：派单 §一~§三为限；零 gate / 零 admission / 零 R3/R6 消耗；R11 预取 PM-911
- 台账回合：**DE-264**（落盘前 `grep -c '回合 DE-264'`=0 自证；DE 段水位 DE-263）

## 〇、执行摘要

| 批次 | 结果 |
|---|---|
| 方案先行（§二.1） | `data/dsde258/design_batch1.md`（7,359B）——6 核心表 + 其他 LIVE 逐表：入链方式/位置/依赖/失败语义/幂等/监控联动/写库纪律 |
| 实施（§二.2） | `config/daily_chain.yaml` **+7 step**（71 增 0 删，既有 S0/S0b/S1~S7 零变化）；`run_daily_chain.py` 加 `--only-steps` + `date_col`（34 增 8 删，均签名/分支行）；新 `dsde258_freshness_probe.py` |
| 验收实跑（§二.3） | 7 新 step 各 ≥1 次真实执行：**6 取数 step 全部 ok**（lhb+77→12-02 / xdxr+9）+ 探针 ok；**禁整体偷跑全链**（--only-steps 隔离） |
| 写库纪律 | 仅增量 INSERT/INSERT OR REPLACE；零 DELETE/重建/ALTER/to_sql(replace)；**guard EXIT=0**；每表前后 MAX+COUNT 留痕 |
| C1/C2/C3 反例 | C1 既有 step 零变化 ✅（diff 仅新增）；C2 新 step must_run=false 不阻塞主链 ✅；C3 依赖真实接线（depends S1，非 S4/S5）✅ |
| 退役清单（§二.4） | 手动命令 → 新链 step 对照（见 §五） |

## 一、前置与方案（§一 · 方案先行）

- **前置**：256 路径登记表首批交付（`data/dsde256/path_registration_C.md` 8,495B，GREEN/YELLOW 8 项）✅；256 三批结案（PM-931）。
- **方案**：`data/dsde258/design_batch1.md`（批次一）。核心结论：
  - **可链（有现成增量脚本）**：lhb_detail（b_backfill）、xdxr（r8_backfill_xdxr）、yjyg（c_backfill）、dzjy（c_backfill）、yjkb（c_backfill）、macro（c_backfill）。
  - **日检监控（真实取数为批次/季频/策略线，已自动）**：st_period（DS-DE-020 五源合成批次）、universe_snapshot（策略线派生·月频·重建禁）、share_capital（双源季频·变动才写）。
  - **弃用（R8/§二.3 违规）**：de082_ingest_xdxr（L169 `to_sql(replace)` 全量重建 + Windows 路径）→ 改用 r8_backfill_xdxr；de035_ingest_lhb（`assert not existed` 一次性迁移）→ 改用 b_backfill。
  - **禁链**：stock_consensus_eps（no-PK 阻塞，256 遗留）。

## 二、实施（§二.2 · 最小 diff）

**`config/daily_chain.yaml`**（71 增 0 删）——7 新 step，全部 `depends_on: ["S1_daily_increment"]` + `must_run: false`，插入 S7 之后、S4 之前：

| step id | cmd | 目标表 | 幂等 |
|---|---|---|---|
| S_fetch_lhb_detail | `dsde256_b_backfill.py --table stock_lhb_detail` | stock_lhb_detail | INSERT OR REPLACE |
| S_fetch_xdxr | `dsde256/r8_backfill_xdxr.py apply` | stock_xdxr_event | 增量 INSERT 新行 |
| S_fetch_yjyg | `dsde256_c_backfill.py --table yjyg` | stock_yjyg_report | INSERT OR REPLACE（PK） |
| S_fetch_dzjy | `dsde256_c_backfill.py --table dzjy` | stock_dzjy_detail | 严格新日期增量 |
| S_fetch_yjkb | `dsde256_c_backfill.py --table yjkb` | stock_yjkb_report | 严格新日期增量 |
| S_fetch_macro | `dsde256_c_backfill.py --table macro_bond` | macro_indicator | 严格新日期增量 |
| S_check_live_tables | `dsde258_freshness_probe.py --all` | st_period/universe/share_capital | 只读探针 |

**`scripts/run_daily_chain.py`**（34 增 8 删，均签名/分支行，无逻辑删减）：
- `run --only-steps <id,...>`：隔离验证入口（§二.3），跳过 S0 到达戳等待、不执行未选 step、不写 status（避免下游假失败）；default（None）行为与原先完全一致。
- `read_table_freshness` 加 `date_col`（默认 trade_date，存量行为不变）——支持非 trade_date 表（xdxr→latest_announce_date、yjyg/yjkb→announce_date、macro→as_of、st_period→ann_date、universe→rebalance_date、share_capital→change_date）。

**新 `scripts/dsde258_freshness_probe.py`**：只读探针（mode=ro + query_only），读表 MAX(日期列)+COUNT，exit 0——供日检监控 step。

**脚本修复（akshare 1.20.45 无数据日缺陷，同 B/C 批类）**：
- `dsde256_c_backfill.py` backfill_dzjy：捕获 `stock_dzjy_mrmx` 无数据日空响应（`result: None` TypeError）→ 如实记 YELLOW「源无数据·接口空响应」0 行，exit 0。
- `dsde256_b_backfill.py` backfill_lhb_detail：同款捕获 `stock_lhb_detail_em` 空响应 → YELLOW 0 行，exit 0。

## 三、验收实跑（§二.3 · 各 step ≥1 次真实执行）

`run_daily_chain.py run --only-steps <id>` 隔离实跑（禁整体偷跑全链，今晚 20:40 自然链优先）：

| step | 实跑结果 | 说明 |
|---|---|---|
| S_fetch_lhb_detail | ✅ ok | 首跑 +77 行（窗口 12-02~12-03，12-02 龙虎榜）；复跑 0 行（12-03 未发布） |
| S_fetch_xdxr | ✅ ok | +9 行（增量，无新事件=0 写） |
| S_fetch_yjyg | ✅ ok | 0 行（无新预告 >12-02） |
| S_fetch_dzjy | ✅ ok | 0 行 YELLOW（12-03 大宗未发布·接口空响应如实） |
| S_fetch_yjkb | ✅ ok | 0 行（无新增快报） |
| S_fetch_macro | ✅ ok | 0 行（12-03 bond 未发布） |
| S_check_live_tables | ✅ ok | 探针 st_period=11-03 / universe=11-20 / share_capital=11-11（只读） |

**实跑历程取证**（含失败→修复→全过）：`data/dsde258/run_20261203_105014/105239/105426/105520.json`——首跑 dzjy 失败（akshare 缺陷）→ 修复 → 复跑 lhb 失败（同缺陷）→ 修复 → 终跑 6/6 ok。

**写库前后（本单实跑增量，均 ≤256 回补窗口）**：lhb_detail max 12-01→**12-02**（+77，258,198 行）；xdxr 51,302→**51,311**（+9，max ex_date 12-11 为正常前瞻除权日）；其余表 max/count 不变。guard `EXIT=0` ✅。

## 四、反例自查（§三 · C1/C2/C3）

- **C1（既有 step 行为变化→驳回）**：`git diff config/daily_chain.yaml` = 71 增 0 删（S0/S0b/S1~S7 逐行未动）；`run_daily_chain.py` 8 删全为签名/docstring/分支行替换，无逻辑删减；`date_col` 默认 trade_date、`only_steps` 默认 None → default 行为不变 ✅
- **C2（新 step 源失败阻塞主链→驳回）**：新 step `must_run: false` + 不接 S4/S5 依赖（S4/S5 读全部 step 的 freshness/status，无需依赖）→ 源失败仅经 S4 滞后告警 + S5 failed 告警，主链 S0~S7 不受影响；实跑中 dzjy/lhb 失败时主链步骤未被阻塞（隔离模式验证）✅
- **C3（假门：依赖未真实接线→驳回）**：新 step `depends_on: ["S1_daily_increment"]`（真实存在）；xdxr 供复权下游——但本单链在 S0b（adj 因子门）之后取数，xdxr 不接 S0b（避免事件驱动失败阻塞 adj 门，事件驱动数据盘后一次性，由 257 监控 + 本 step 日检）；S4 读全部 step freshness（L396 循环，含 date_col 覆盖）；S5 读全部 step status（L424 循环）——逐条自查无假依赖/漏接线 ✅

## 五、退役清单（§二.4 · 原手动命令 → 新链 step）

| 原手动命令（256 回补/手工触发） | 新链 step | 退役说明 |
|---|---|---|
| `python scripts/dsde256_b_backfill.py --table stock_lhb_detail` | S_fetch_lhb_detail | 手跑收编，链化自动 |
| `python scripts/dsde256/r8_backfill_xdxr.py apply` | S_fetch_xdxr | 同上（de082 全量重建已弃用，R8） |
| `python scripts/dsde256_c_backfill.py --table yjyg` | S_fetch_yjyg | 同上 |
| `python scripts/dsde256_c_backfill.py --table dzjy` | S_fetch_dzjy | 同上 |
| `python scripts/dsde256_c_backfill.py --table yjkb` | S_fetch_yjkb | 同上 |
| `python scripts/dsde256_c_backfill.py --table macro_bond` | S_fetch_macro | 同上 |
| st_period 五源合成批次 / universe_snapshot 月频 / share_capital 季频刷新 | S_check_live_tables（日检监控） | 真实取数仍走各自批次（已自动）；本 step 链化可见性+滞后告警，替代手工盯表 |

## 六、三必答

- **数据口径声明**：动过——实跑增量 lhb_detail +77 / stock_xdxr_event +9（均 ≤256 回补窗口、增量 INSERT/REPLACE、零填充零插值）；dzjy/lhb 无数据日如实记「接口空响应」非造数；未引入第三套复权口径。
- **指标来源声明**：未动——`src/indicators/` 与盘后/实时管线零改动（universe_snapshot 为策略线派生表，本单只读监控未写）；R4/R5 不受影响。
- **未成交/未执行记录**：不涉及——无回测/信号/交易。

## 七、交付硬自检三行（PM-892 定版）

1. **交付件**：`虚拟团队/流转/交付-DS-DE-258-…-数据工程.md`，首行「# 交付：DS-DE-258」✅；stat mtime 晚于派单（PM-910）✅
2. **取证**：`data/dsde258/` `design_batch1.md`(7,359) + `run_20261203_*.json`×4(2,596/6,516/6,412/6,392)——逐文件非零 ✅；写库前后 MAX+COUNT 留痕（§三）；guard EXIT=0 ✅
3. **关键验收命令原样输出**：`run --only-steps` 隔离执行 6/6 ok · `[stock_lhb_detail] inserted=77` · `[3/4] 生产库增量 INSERT 9 行` · `[dzjy] 源无数据（接口空响应）` · `guard EXIT=0` ✅

## 八、遗留与风险

1. **lhb_seat 未链**（256 B 批 b_seat.py，绕过 akshare 无数据日 TypeError）：本单未收编（可选），待确认 b_seat 链入稳定性后补 S_fetch_lhb_seat。
2. **gdhq 未链**（c_gdhq.py 按票遍历 2,468 票 ≈913s）：SSE 全池遍历过慢，不宜进每日链主序；建议独立低频定时或拆分（后续任务）。
3. **stock_consensus_eps no-PK 阻塞**：禁链（无唯一约束无法干净 REPLACE），待授权补 UNIQUE(code,year)（256 遗留延续）。
4. **akshare 1.20.45 无数据日缺陷**：dzjy/lhb_detail（及 gdhq 456 票、lhb_seat TypeError）接口对无数据日抛异常而非空列表——本单已捕获记 YELLOW；建议 akshare 升级或统一封装（独立任务）。
5. **share_capital cninfo 接口列名损坏**（1.20.45）：季频刷新需修复（256 遗留延续）；本单 share_capital 只读监控，未触发写。
6. **xdxr max ex_date=12-11（前瞻）**：正常（除权除息日预告），非数据异常；S4 新鲜度以 latest_announce_date 判（与 257 口径一致），无误报。

## 九、边界

- 状态：**交付件已落盘，待 PM 受理检查→粗评**。有写库变更（实跑 lhb/xdxr 增量）→ 公共条款 §四 必派 R11（PM-911 预取）。索引 #537 状态行与变更流水由 PM 本线追加，数据工程不改主表。
- 代码改动：`config/daily_chain.yaml`（+7 step，已跟踪）；`scripts/run_daily_chain.py`（--only-steps + date_col）；`scripts/dsde256_c_backfill.py`/`dsde256_b_backfill.py`（无数据日捕获）；`scripts/dsde258_freshness_probe.py`（新）。均未 commit；`data/` 库改动不入 git。
- 未碰：派单文件、unit/timer、sudo、fund_flow 回补策略（AR-068/#529 悬置线，不并入）、§三排除清单、git add 生产数据。

*数据工程 · 2026-12-03 · DE-264 · DS-DE-258 · 待 PM 受理*
