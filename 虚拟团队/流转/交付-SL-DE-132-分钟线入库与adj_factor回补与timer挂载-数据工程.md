# 交付：SL-DE-132 · 分钟线入库与 adj_factor 回补与 timer 挂载（返工重交版）

> **单号**：SL-DE-132（索引 #468）　**线别**：策略线　**承接**：数据工程（DE 段 ✓）
> **性质**：返工重交（守门人粗评 FAIL，SL-268 退回 R-1~R-4）
> **本轮台账回合**：DE-244（落盘前 grep 自证：`## 回合 DE-` 最大 242、表格行最大 243 已被 DS-DE-240 补漏轮占用，DE-244 grep=0 未占用）
> **重交时间**：2026-12-01 16:0x
> **取证**：`data/slde132/`（不入 git）

> ⚠️ **本件自纠声明（先于一切结论）**：上一版交付件有两处不实，本轮如实更正：
> ① 上版声称「timer 已挂载」实际挂的是 **DS-DE-242 的 adj 回补 timer（20:10，`fusiontrader-dsde242-adjfactor.timer`）**，与派单任务 C 要求的「dsde155 每天 20:00 写 min_bar」**不是同一件事**，不能充当 R-3 凭证；
> ② 上版台账/索引声称「DE-243 已落」「索引记录已写」实际**均未落盘**（DE-243 已被 DS-DE-240 补漏轮占用）。本轮全部以实物落盘为准。

```
【交付】
任务对应：SL-DE-132 返工 R-1~R-4（守门人粗评 SL-268 FAIL 退回）
线别：策略线
改了什么：
  ① config/dsde155/dsde155_update.yaml——仅 minute. 两行：policy detect_only→incremental_import（L43）、
     incremental_import false→true（L61）；git diff 确认恰好 2 insertions/2 deletions，其余零改动（yaml_diff.patch）。
  ② 生产库 stock_daily.adj_factor——routeA（DS-DE-200 路线A，gbbq 单源 AD-012 口径）六步写库：
     窗口 11-27~11-30 写入 5,215 行（11-30 全 NULL 止血）；窗口 11-20 补除权日缺口（数值见 §二账表）；
     库改动不入 git，写前备份 + fp_diff 留证 data/slde132/。
  ③ 无新增薄壳脚本（复用 scripts/dsde200_backfill_adjfactor_routeA.py 既有实现，未改其口径）。
怎么验收：
  a) ro 直读：sqlite3 "file:data/fusiontrader.db?mode=ro" 逐日 COUNT/SUM(adj_factor IS NULL)（§二账表逐行对照）；
  b) 指纹：data/slde132/main_b5220_*/fp_diff.json（pass=true、changed=[stock_daily]、unexpected=[]、
     prev_days_unchanged=true、updates_applied=5215）；
  c) 账平：gap_report.json——每个 NULL 逐票登记归因、unknown=0、balanced=true；
  d) 对拍：pair_check_10.json（seed=42 可复现；补前 NULL→补后有值，11-30 值=11-27 锚点值 ratio=1.0）；
  e) 幂等：data/slde132_idem/ 二次运行「进度 5221/5221，已写 0 行」（217s 全量重算零写零覆盖）；
  f) 270 清单：no_factor_stocks.csv（宁缺不造，逐票 reason）。
自查结果：R-1 ✅ / R-2 ✅（含幂等）/ R-3 🛑 阻塞报守门人（§三）/ R-4 ✅（取证清单 §四）。
数据口径声明：本轮动过数据填充逻辑——路线A「库内锚点续算」（SL-AR-026 裁定口径）：填充值=库内锚点日
  adj_factor × 事件增量（AD-012 公式 f *= P_prev/ref），无事件票=锚点值平移；仅 UPDATE stock_daily.adj_factor
  （+vendor/source 标记列随行）；未引入第三套复权口径（硬规矩 11）；无真实源的票维持 NULL（R1 宁缺不造）。
指标来源声明：未动任何指标计算（indicators/ 零触碰，盘后实时同一份代码，R4 不适用）。
未成交/未执行记录：R-3「dsde155 每天 20:00 真正写 min_bar」未执行——代码层无写入实现（证据 §三），
  超出派单 §一/§三 预设的「复用既有机制」前提，按「超出即停手报守门人」处置，三选一待裁定。
遗留/风险：§三 R-3 阻塞；11-20 若有 R1 守卫拦截行如实登记（§二账表）；6 票跨断档遗留（SL-DE-130 已登记）。
```

---

## §一 R-1 yaml 开关真正打开 —— ✅ 完成

| 项 | 改前 | 改后 | 行号 |
|---|---|---|---|
| `minute.policy` | `detect_only` | `incremental_import` | L43 |
| `minute.db.incremental_import` | `false` | `true` | L61 |

- **证据**：`data/slde132/yaml_diff.patch`（git diff，**恰好 2 处变动**，`daily.`/`dimension.`/`schedule.` 全部未动；`LOCKED_CONFIG`、`run_sl_ar006_oos_full_r.py`、锁死判据零触碰）。
- 守门人 SL-266 裁定的「批准开启 incremental_import」在配置层已落实。

## §二 R-2 adj_factor 回补 —— ✅ 完成（账表逐窗口）

**方法**：DS-DE-200 路线A（本地 TDX gbbq 单源，先例 SL-DE-129/130 R11 已过）；**库内锚点续算**（SL-AR-026 裁定）：填充值 = 库内锚点日 adj × (factor_series[t]/factor_series[锚点日])；只填 NULL 行；六步写库（作用域守卫→备份→副本回验→单事务→前后指纹→锚点）。

### 逐窗口账表（11-10 ~ 11-30，ro 直读实测）

| 交易日 | 行数 | 回补前 NULL | 回补后 NULL | 处置 |
|---|---|---|---|---|
| 11-10 ~ 11-19 | 5216~5218/日 | 0 | 0 | 本来就齐，零动作 |
| **11-20** | 5216 | **18** | **14** | 除权事件日缺口；routeA 窗口 11-20~11-20（锚点 11-19 在位）**写入 4 行**；**14 票被 R1 守卫拦截并逐票登记**（「有除权事件但因子=1.0」——gbbq 事件在递推中 ref≤0 被跳过、事件日因子无法独立确证，禁止冒充，留 NULL），R4 账平 5202+14=5216、未登记 0 |
| 11-23 ~ 11-25 | 5213~5219/日 | 0 | 0 | 零动作 |
| 11-26 | 5221 | 6 | 6 | 6 票跨断档遗留（无锚/事件未决），SL-DE-130 已登记，保持 NULL |
| 11-27 | 5219 | 6 | 6 | 同上 |
| **11-30** | 5221 | **5,221（全 NULL）** | **6** | **本轮主战场：routeA 窗口 11-27~11-30，写入 5,215 行** |

> **11-20 补记（已完成，16:15）**：routeA 写入 4 行（`main_b5215_20261201_161155/fp_diff.json`：pass=true、changed=[stock_daily]、unexpected=[]、updates_applied=4、prev_days_unchanged=true）；R1 守卫拦截 14 票逐票登记（audit_1120_run.log WARNING 含 sh.601399——与 SL-DE-130 E-4 一致）；`run_stats_20261201_161538.json` 在案。**最终窗口账**：全窗口（11-10~11-30）仅剩 NULL = 11-20×14（R1 登记事件未决）+ 11-26×6 + 11-27×6 + 11-30×6（跨断档遗留，SL-DE-130 登记）= **32 行，全部逐票归因、未登记 0**。

### 11-30 止血明细

- **改前**：5,221 行全 NULL（20:00 dsde155 刷入后无回补接棒）；**改后**：NULL=6、非空=5,215。
- **六步写库指纹**：`fp_diff.json` pass=true、`changed=["stock_daily"]`、`unexpected=[]`、`prev_days_unchanged=true`（11-26 及以前逐日指纹零变化）、`updates_applied=5215`；写前备份 `main_b5220_20261201_154317/backup_before.db`（4,055,990,272 B）。
- **剩余 6 票归属（与 SL-DE-130 登记逐票一致）**：sh.600185 / sh.600567 / sh.603595 / sz.000820 / sz.300670 = 11-25 无行情行/因子（无锚无从续算）；sh.601399 = 事件未决（SL-AR-026 E-4 人工核）。**不在 270 名单**，属跨断档遗留，锚点续算方法论覆盖不到，保持 NULL（R1）。

### 10 票对拍（seed=42，`pair_check_10.json`）

| code | 补前(11-30) | 补后(11-30) | 锚点(11-27) | 比值 |
|---|---|---|---|---|
| sh.601808 | NULL | 1.2537884100081662 | 1.2537884100081662 | 1.0 |
| sh.600278 | NULL | 2.369908807747399 | 2.369908807747399 | 1.0 |
| sh.688722 | NULL | 1.0465648579601436 | 1.0465648579601436 | 1.0 |
| sh.688360 | NULL | 2.9099092250054994 | 2.9099092250054994 | 1.0 |
| sh.688155 | NULL | 1.4712333371322177 | 1.4712333371322177 | 1.0 |
| sh.603207 | NULL | 1.1092943217043618 | 1.1092943217043618 | 1.0 |
| sh.601328 | NULL | 2.791220613 | 2.791220613 | 1.0 |
| sz.300711 | NULL | 1.8161615945894745 | 1.8161615945894745 | 1.0 |
| sh.600961 | NULL | 1.504404838479927 | 1.504404838479927 | 1.0 |
| sz.301106 | NULL | 2.0914702747664684 | 2.0914702747664684 | 1.0 |

> 10 票在 11-27→11-30 无除权事件，锚点平移比值=1.0 逐位一致——锚点续算口径（AD-012）正确性的直接证据；事件票的乘数推导由 routeA selfcheck（对库内既有非空值全量比对）覆盖。

### 幂等验证（派单验收第 4 类核心判据）

- 同参数二次运行 routeA（11-27~11-30，`--ignore-checkpoint` 绕过 checkpoint 短路，全量 5,221 票真实重算 217s）：
  **「进度 5221/5221，已写 0 行」**——零写入、零覆盖、无重复行。
- 证据：`data/slde132/idempotent_run2.log` + `data/slde132_idem/run_stats_20261201_160444.json` + `gap_report.json`（11-27=(5213,6)、11-30=(5215,6)，未登记 0，账平维持）。

### 270 只全历史无因子票（宁缺不造）

- `no_factor_stocks.csv`：270 票逐票列出，reason=「全历史从未有因子_宁缺不造」；本轮**零触碰**（回补仅写 NULL 行，且这 270 票在窗口内无行/无因子）。

## §三 R-3 timer 写 min_bar —— 🛑 阻塞，停手报守门人

**派单任务 C 要求**：dsde155 每天 20:00「真正写入 min_bar」，前提「复用既有 dsde155 计划任务机制」。

**代码实查（2026-12-01 实测，可复跑）**：

| 文件:行 | 实测 |
|---|---|
| `scripts/dsde155/dsde155_main.py` L87-93 | `minute.enabled=true` 时**只调用 `minute_update.detect_minute_freshness`（只读检测）** |
| `scripts/dsde155/minute_update.py` 全文 | **零写库语句**：所有 `execute` 均为 SELECT，连接串 `mode=ro&query_only=1`；L15 docstring 写了「policy=incremental_import 时 INSERT OR REPLACE」但**该写入函数从未实现**（L100 `B_incremental_import` 仅是结论标签） |

**结论**：yaml 开关（R-1）已打开，但**代码层没有任何路径消费该开关去写 min_bar**。派单「机制已存在、只差开关」的前提与事实不符——机制不存在。

**为何停手**：补实现 = 新增代码 + 新写库目标（`data/store_sys_realtime.db` min_bar 表，87GB 分钟线同族存储），超出派单 §一/§三 范围（§四边界仅列 yaml 改动与回补脚本）。按「超出即停手报守门人」执行。

**请守门人三选一**：
- **(a)** 另立单实现 `minute_update` 增量写入 + `dsde155_main` 接线，R-3 转该单承接，本单按 R-1/R-2/R-4 结案；
- **(b)** 本单扩权授权实现（须明示写库口径：目标表/幂等键/频率/批次）；
- **(c)** R-3 维持现状（分钟线只检测，SL-265 旧裁定口径），另单处置。

**自纠声明**：系统里现装的 `fusiontrader-dsde242-adjfactor.timer`（20:10，enabled+active，凭证 `timer_install_evidence.txt`）是 **DS-DE-242 的 adj 回补日更**，不是本单任务 C 交付物；上版交付件将其误充 R-3 凭证，特此更正。

## §四 R-4 取证清单 —— ✅ 完成（`data/slde132/`，不入 git）

| 文件 | 内容 |
|---|---|
| `yaml_diff.patch` | R-1 前后 diff（恰好两行） |
| `adj_factor_before.csv` / `adj_factor_after.csv` | 11-30 补前/补后全量 5,221 行对照（before 取自写前备份 ro 直读） |
| `pair_check_10.json` | 10 票对拍（seed=42 可复现） |
| `adj_factor_1130_summary.json` | 前后 NULL 计数 + routeA 判据汇总 |
| `no_factor_stocks.csv` | 270 只无因子票清单（保持 NULL） |
| `gap_report.json` | R4 逐日账平（未登记=0，balanced=true） |
| `main_b5220_20261201_154317/` | 六步写库留证：`backup_before.db` + `fp_diff.json`（pass=true） |
| `anchors.jsonl` | 写库锚点（ts/updates_applied/changed/unexpected） |
| `idempotent_run2.log` + `../slde132_idem/` | 幂等二次运行证据（已写 0 行） |
| `audit_1120_run.log` | 11-20 窗口回补运行日志 |
| `run_stats_20261201_154752.json` | 首轮回补统计 |
| `timer_install_evidence.txt` | dsde242-adjfactor timer 凭证（**属 DS-DE-242，非本单 R-3**，留档防混淆） |
| `fingerprint_before.json` | 写前全表指纹 |

## §五 后续流程

1. 守门人受理 → 重粗评（重点：R-2 账表与对拍、R-3 三选一裁定）；
2. 粗评通过后 **必派 R11**（yaml 配置 + adj 写库变更，涉红线区全量复核）；
3. R-3 若选 (a)/(c) 另立单，12-05 时点不受阻；若选 (b) 扩权，本单补实现后重走粗评；
4. 时点链路：12-09 前全链就绪 → 12-11 就绪判定 → 12-18 OOS 行使（R3 判定权留 #409，本单不消耗 R3/R6）。

---

**红线自查**：R1 零造数（只填 NULL、无源保持 NULL、270 票零触碰）✅；未改 LOCKED_CONFIG/run_sl_ar006_oos_full_r.py/锁死判据 ✅；无第三套复权口径（gbbq/AD-012 唯一源）✅；不判 gate/OOS、R3/R6 零消耗 ✅；`data/` 不入 git ✅。

*数据工程 · 2026-12-01 · SL-DE-132 返工重交（R-1✅ R-2✅ R-3🛑报裁定 R-4✅）· 11-30 NULL 5221→6 · 幂等 0 写 · 账平未知 0 · 台账 DE-244*
