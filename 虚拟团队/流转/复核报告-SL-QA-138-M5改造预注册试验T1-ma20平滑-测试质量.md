# 复核报告：SL-QA-138 · SL-DEV-058 M-5 改造预注册试验 T1（ma20 平滑）· R11 独立复核

> **单号**：SL-QA-138（#5045，策略线）｜**被复核单**：SL-DEV-058（#5044，索引「待复核」）
> **复核单**：无独立 `派单-SL-QA-138-*` 文件（流转目录无此件）；判据按索引 #5045「必核五项」+ 原始派单 `派单-SL-DEV-058` §一预注册 + 交付件 + 粗评 AR-128 §三 R11 必核项重建（C-1）
> **产出会话**：测试/质量（真独立 R11 会话，非守门人/PM/开发/架构代跑）
> **被复核件**：`交付-SL-DEV-058-M5改造预注册试验T1-ma20平滑-开发.md`（18,212B / mtime 2026-12-23 09:31:58）+ `patch-SL-DEV-058-sldev058_m5_ma20_is.patch`（14,906B）+ `scripts/sldev058_m5_ma20_is.py`（291 行）+ `data/sldev058/is_matrix_20261223_072033.json/.csv`
> **派单基线**：`16f8049`（AR-126）｜**交付自述实跑 HEAD**：`d510019`｜**复核复跑 HEAD**：`8f54640`（PM/守门人并发推进，文件域零交集）
> **复核性质**：纯文档+只读数据复核（不写库、不改码、不判 gate、不签字、不 commit/push、不碰 SL-* 判定、不消耗 R3）
> **总评**：**PASS_WITH_CAVEAT**（预注册合规/ma20 独立重算/原 M-5 对照/零写库与 R3/patch 与 MD5/判定树 全过；CAVEAT = C-1 无独立复核单文件 + C-2 交付件 mtime 口径差，均不阻断结案链）

## §〇 三必答声明（R11 独立性）

| 必答 | 声明 |
|---|---|
| 独立产出 | 本报告由测试/质量角色独立会话产出，未采信开发自述、未采信守门人粗评（AR-128 PASS_WITH_CAVEAT）作为判定依据 |
| 数据口径声明 | 本单为策略线 IS 诊断（M-5 ma20 预注册改造试验），引用数据 = `universe_snapshot_pit`（PIT 全名册 756,951 行/204 期）、`sys_margin_stock_daily_hist`（两融 4,019 日期 2010-04-20~2026-11-06）、`daily_market_cap.circulating_mv`、`stock_daily`（HFQ 前向收益）；未触碰 `data/store_str_minute_history.db`；未写库、未建表、未改码 |
| 指标来源声明 | 全部 IC/RankIC/ICIR/t/decay/corr/换手由复核方独立复跑 `scripts/sldev058_m5_ma20_is.py --out-dir /tmp/slqa138` 产出；门控布尔由复核方用 `scipy.stats.t.sf(df=n−1)` 从交付 CSV 独立复算；ma20 每期 n 由复核方自写只读 SQL 手算（4 期）；不采信开发自述与守门人转述数字 |
| 不采信自述 | 交付件 §〇/§二/§三/§七 全部数字经独立复跑不引用即复现；原 M-5 对照经独立读 057 JSON 逐字段对拍 |
| 未成交声明 | 本单复核 IS 诊断，不涉及任何交易/成交数据；无未成交项；禁 `--official`/`--confirm-execute`，R3 未消耗 |

---

## §一 判据逐条独立核验（必核五项 + C-1~C-3）

### 必核 1 · 预注册合规（单变体、无窗口搜索、判定树按预声明执行）

- **独立读派单 §一**：唯一变体 `m5b_rzrq_ratio_ma20 = mean(rzrq_ratio, 最近 20 个两融交易日)`；禁 ma5/ma10/ma40/ma60 窗口变体、禁换 forward 期限、禁 2020+ 单独重算当主口径、禁多阈值择优；判定树预声明 ①过 G1+G2+G3+G7 全过→候选保留进池 / ②G2 或 G6 fail→M-5 线终止。
- **独立读脚本**：`grep -n 'ma5\|ma10\|ma40\|ma60\|for w in\|window' scripts/sldev058_m5_ma20_is.py` 仅命中 `:56 "forbidden": "禁 ma5/ma10/ma40/ma60 等窗口变体…"`（禁止事项声明，非实现）；`grep -n 'm5b\|m5c\|variant'` 仅 `m5b_rzrq_ratio_ma20` 单变体，无 `m5c`/窗口循环。
- **独立读交付 JSON `prereg`**：`variant` 与派单逐字相同；`forbidden` 与派单逐字相同；`r3: "路径 (b) 预注册试验；未跑 --official、未消耗 R3、未经新样本外验证"`。
- **判定树执行**：交付 JSON `verdict` = `② M-5 线终止：G1/G3/G7 过但 G2<0.5 或 G6 decay<0.5（预声明判定树 ②）`；复核方独立复算门控确认 G2=False、G6=False → 分支②，按预声明执行，未改判定树。
- **判**：✅ PASS（单变体无窗口搜索、判定树按预声明 ② 执行、禁事项全守）

### 必核 2 · ma20 因子独立重算（≥3 期手算 + 全量复跑）

- **全量复跑**：`.venv/bin/python scripts/sldev058_m5_ma20_is.py --out-dir /tmp/slqa138` → EXIT=0（223.4s）。
  - CSV MD5 `e14568a628ed3204e7582e286c014df0` = 交付 `data/sldev058/is_matrix_20261223_072033.csv` **逐字节相等**。
  - JSON 深层 diff 仅 3 个 `meta` 运行态字段（`generated_at`/`elapsed_s`/`head_commit_at_run`）；**196 期全部 per_period_n、gates、segments、sensitivity、original_m5、verdict 零差异**。
- **4 期手算**（自写 `/tmp/slqa138/ma20_handcalc.py`，只读 SQL `AVG(rzrqye*1.0/circulating_mv)` 20 日窗口 GROUP BY code，与 dev 脚本零代码复用）：

  | 期 | 窗口 | 手算 n20 | dev `period_n` | 匹配 |
  |---|---|---|---|---|
  | 2019-06-28 | 2019-05-31~06-28 | 931 | 931 | ✅ |
  | 2021-06-30 | 2021-06-02~06-30 | 1,960 | 1,960 | ✅ |
  | 2024-12-31 | 2024-12-04~12-31 | 3,375 | 3,375 | ✅ |
  | 2025-06-30 | 2025-06-03~06-30 | 3,392 | 3,392 | ✅ |

- **门控独立复算**（`.venv/bin/python` + `scipy.stats.t.sf(df=n−1)` 对交付 CSV 2 行）：
  - `m5b_rzrq_ratio_ma20`：n=196, ic=0.036357, rankic=0.038951, icir=0.264840, t=3.707757, p_calc=0.0002724815；G1/G2/G3/G4 布尔与 CSV 全等（G1=True, G2=False, G3=True, G4=True）；G5=True, G6=False, G7=True；bonf9=True, bonf454=False。
  - `M-5_rzrq_ratio(原)`：n=197, ic=0.034838, icir=0.255205, t=3.581975, p_calc=0.0004301242；门控与 CSV 全等。
  - T1（G1+G2+G3+G7 全过）= **False** → 分支②，与交付 `verdict` 一致。
- **判**：✅ PASS（4 期手算 n20 全等 + 全量复跑 CSV 逐字节相等 + 门控独立复算一致）

### 必核 3 · 原 M-5 对照表真实性

- 交付 JSON `original_m5_source` = `data/sldev057/is_matrix_20261222_230521.json`（057 交付 JSON）。
- 复核方独立读 057 JSON `factors.M-5_rzrq_ratio` 与 058 `original_m5` 逐字段对拍：ic `0.034838075937568866`、rankic `0.037259202528237306`、icir `0.2552051642385601`、t_value `3.581975173454445`、valid_periods `197`、gates（G1=T/G2=F/G3=T/G4=T/G5=T/G6=F/G7=T）—— **六项逐字段相等**。
- **判**：✅ PASS（原 M-5 对照为读取 057 JSON，非重算、非改写，逐字段相等）

### 必核 4 · 零写库与 R3 未消耗

- 脚本两处连接：主库 `mode=ro&query_only=ON` + `PRAGMA query_only=ON`；两融库 `ATTACH 'file:...?mode=ro&immutable=1' AS fm`（`:70`）。
- `grep -nE 'UPDATE |INSERT |DELETE |CREATE |DROP |--official|confirm_execute'` 仅命中 `:12`/`:63` 注释文本，无执行代码。
- 库与脚本 mtime（复跑后）：`data/fusiontrader.db` 2026-12-22T23:32:44、`data/store_sys_margin.db` 2026-11-27T10:24:35、`scripts/sldev058_m5_ma20_is.py` 2026-12-23T07:17:17、`src/factors/validation.py` 2026-11-26T22:53:08 —— 全未变（复跑零写）。
- `factor_validation_results`：total 1944 / is_latest=1 676 / passed=1 3 / AUDIT 3 —— 与 DS-DE-299 写库后态一致，本单未动。
- R3 标签：交付 JSON `grep -c '未经新样本外验证'`=5、交付件=2；`--official` 0 处。
- **判**：✅ PASS（零写库、R3 未消耗、路径 (b) 标签齐）

### 必核 5 · patch/MD5

- 4 件 MD5（复核方独立 `md5sum`）：脚本 `4e86cde9c85b468a486d91924bfda35f`、patch `85beee167ccf25cce06cba1fe058aa5e`、JSON `e30ac6be5a7116cfeda210316b990448`、CSV `e14568a628ed3204e7582e286c014df0` —— 与交付 §七 逐一相等。
- patch apply：baseline `16f8049` 干净 worktree `/tmp/slqa138_wt` `git apply --check` rc=0 → `git apply` 解出脚本 291 行 MD5 `4e86cde9…` = 工作区脚本 → `git apply -R --check` rc=0（APPLY_REVERSE_OK）。
- **判**：✅ PASS（4 件 MD5 全等 + patch apply/reverse 双向 rc=0）

### C-1 · 无独立复核单文件（形态登记，不阻断）

- 流转目录无 `派单-SL-QA-138-*`/`复核单-SL-QA-138-*`；索引 #5045 备注列已写明必核五项与报告名 `复核报告-SL-QA-138-*`。判据按索引 #5045 + 原始派单 + 交付件 + 粗评 AR-128 §三重建覆盖（与 DS-QA-330/SL-QA-137 同形态）。**登记 C-1，不阻断**。

### C-2 · 交付件 mtime 与粗评头注口径差（文档级）

- 交付件实测 mtime **2026-12-23 09:31:58**；粗评 AR-128 头注写「18,212B / 12-23 07:24」（交付自述 §一亦写 07:2x）。大小 18,212B 一致，仅 mtime 口径差（交付后可能被并行会话 touch/重导出）。R11.1 时序仍成立：本报告 ＞ 交付 09:31:58 ＞ 派单 01:07。**登记 C-2，不阻断**。

### C-3 · 判定树分支②措辞确认

- 交付 `verdict` 写「G2<0.5 或 G6 decay<0.5」；实际 G2=ICIR 0.2648<0.5、G6=decay 0.2539<0.5，两条件均真，分支②成立，与派单预声明判定树②一致。**登记 C-3（无实质偏差）**。

---

## §二 边界与越权声明

- 本单复核**未改**交付件/派单/粗评任何内容、未写库、未建表、未改代码、未改 `agents.yaml`、未改索引状态列（#5044/#5045 维持原状态）、未判 gate、未签字、未 commit/push。
- 未碰 `SL-*` 判定（仅只读复核 SL-DEV-058 交付件）；未消耗 R3；未跑 `--official`。
- 临时产物仅 `/tmp/slqa138/`（复跑 JSON/CSV、手算脚本、门控复算、零写库探针）；核验 worktree `/tmp/slqa138_wt` 已 `git worktree remove --force`。
- 复核对象 = SL-DEV-058 交付件一致性与预注册合规，不重做架构决策、不替代守门人粗评结论。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `.venv/bin/python scripts/sldev058_m5_ma20_is.py --out-dir /tmp/slqa138` | 全量复跑 EXIT=0（223.4s）；CSV MD5 与交付逐字节相等；JSON 深层 diff 仅 3 meta 字段 | `/tmp/slqa138/rerun.log` | 2026-12-23 09:59:00 | 1639 | `531d1789e4c6f83f5f801d029aa896a1` |
| E2 | `python3 -I /tmp/slqa138/ma20_handcalc.py` | 4 期手算 n20 = 931/1960/3375/3392 与 dev `period_n` 全等 | `/tmp/slqa138/ma20_handcalc.txt` | 2026-12-23 10:03:30 | 1319 | `f7e0a40ed46d829d0c83f3f1a6f35530` |
| E3 | `.venv/bin/python -I` 门控复算（`scipy.stats.t.sf(df=n−1)` 对交付 CSV） | G1–G4 布尔全等；p_calc 与交付一致；T1 全过=False → 分支② | `/tmp/slqa138/gate_recompute.txt` | 2026-12-23 10:07:46 | 847 | `4d476aeaa340a7836fa31fc3427de405` |
| E4 | `md5sum` 4 件 + baseline `16f8049` worktree `git apply`/`-R --check` | 4 件 MD5 全等；apply/reverse rc=0（291 行） | 命令内联，无落盘产物 | — | — | — |
| E5 | 零写库/R3 探针（mtime + `fv` 行数 + 脚本 write-scan + R3 标签 grep） | 库/脚本 mtime 全未变；fv 1944/676/3/3；write-scan 仅注释；R3 标签 JSON=5/交付=2 | `/tmp/slqa138/zero_write_r3.txt` | 2026-12-23 10:06:20 | 634 | `fa5f4a291b0eec931659753def3bb503` |

---

## §三 R11.1 与边界自查

- **R11.1 时序**：本报告 mtime ＞ 交付件 2026-12-23 09:31:58 ＞ 派单 2026-12-23 01:07 ＞ 粗评 09:41，满足「复核产出晚于被复核交付件与派单」。
- **只读/零越权**：全程 `python3 -I`/`.venv/bin/python -I` + `mode=ro`/`mode=ro&immutable=1`/`query_only=ON`；零写库、零代码改动、零 commit/push、零 `--official`、零 R3；未改索引状态列、未判 gate、未签字、未碰 SL-* 判定。

*测试/质量（真独立会话） · 2026-12-23 · SL-QA-138 · R11 独立复核 SL-DEV-058 · PASS_WITH_CAVEAT*