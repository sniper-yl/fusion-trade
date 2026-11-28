> ⚠️ **本单号作废（2026-11-28 17:33 · PM-691）**：`DS-DEV-016` 已被 PM-539（2026-11-24）「window_end 信息闭合日字段实装」单占用并经 DS-QA-105 复核通过，本单属**撞号误用**，违反「只增不复用编号」。
> **本事项正式号 = DS-DEV-025**，后续一切执行/复核以 `派单-DS-DEV-025-测试资产迁移返工-开发.md` 为准。本文件正文保留原样仅作留痕，不得作为派单依据。

# 派单：DS-DEV-016 · 测试资产破损处置 —— test_slde241_adj_baseline.py 回归防线迁移

> **单号**：DS-DEV-016　**索引**：#453　**台账回合**：PM-686
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：测试侧适配（纯 tests/ 改动）
> **优先级**：P2　**时限**：12-11 前闭环
> **依据**：守门人核实；SL-AR-025 取证永久缺失

---

## §一 破损事实（守门人已核，直接采信）

| 项 | 事实 |
|---|---|
| 破损文件 | [tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py) |
| 破损行 | L24-26：`sys.path.insert(ROOT/"data"/"slde241")` + `import slde241_backfill as S` |
| 破损目录 | `data/slde241/` **整体不存在**，原件未入 git，不可恢复 |
| 当前报错 | `ModuleNotFoundError: No module named 'slde241_backfill'` |
| 被测函数 | `S.adj_for_stock`（**已不在生产链路**；历史更正为 SL-DE-126-C，前生产管道已退役） |
| 现役实现 | `scripts/dsde200_backfill_adjfactor_routeA.py` → `compute_factor_series(code, dates, closes, events)` （L159-198） |
| Route A 算法 | 上市首日=1.0；逐事件 `cum *= P_prev/ref`；`factor(t)` = 最后一个 `ev_date<=t` 的 cum |
| 原缺陷 | 「窗口内 adj=NULL 就写 1.0」—— Route A 结构上不存在此缺陷（L197 逐事件累乘自动覆盖窗口前事件） |

## §二 目标

**不是修复旧测试，是迁移回归防线到现役实现。**

1. **删除 L24-26** 的 `sys.path` 注入与 `import slde241_backfill`
2. **改写前 3 条合成用例**（`test_carryforward_baseline_from_pre_window_event` / `test_no_baseline_is_one` / `test_window_event_multiplies_on_baseline`），针对 Route A `compute_factor_series`，**核心断言保留原缺陷语义**：
   - 窗口前已发生的除权事件必须参与累乘，不得因「窗口内无事件」而得到 1.0
   - 窗口前无事件 → 值应为 1.0（原正确行为保持）
   - 窗口内事件 = 基线 × 窗口内事件乘数
3. **第 4 条 = 真票回放**：sz.000001/000831/002129/002623 断言改为「Route A 公式重算值 == 生产库 2026-10-30 累计 adj_factor」；真票断言不再 xfail（Route A 用 `load_day_closes` 直读 TDX 日线 + `load_gbbq_events` 直读 gbbq，不再依赖退役的 `S.GBBQ` 路径）
4. **改写后必须仍能捕获原缺陷**：人为把「窗口前事件」从累乘中摘掉（例如临时删除 `compute_factor_series` L195-196 的 `while j<n` 循环，只让 `ev_date==t` 的事件被命中），用例必须 FAIL
5. **原第 4 条合成用例 `test_broken_when_pre_event_before_tdx_start` 不迁移**（PM-688 裁定：按用户提示词字面，第 4 条位置为真票回放）。**已知覆盖缺口**：Route A「事件早于上市首日 → `if i==0: continue` 静默跳过」分支将无单测覆盖，PM 明确接受该缺口；承接方**不得**自行补加为第 5 条、不得改名保留、不得以其他形式夹带。如后续确需覆盖，由 PM 另立单。

## §三 硬边界

- ❌ **禁止**「重建 `data/slde241/slde241_backfill.py` 让旧用例跑通」——造假实现测假对象属自欺
- ❌ **禁止** 直接 skip/xfail 掩盖；无等价用例不得删用例（例外：§二.5 已明确裁定的原第 4 条 broken 合成用例）
- ❌ **禁止** 把「窗口前事件必须参与」的断言改成「允许写 1.0」（放宽断言 = 放弃回归防线）
- ❌ **禁止** 修改 `scripts/dsde200_backfill_adjfactor_routeA.py` 的生产公式与判据；**只允许 tests/ 改动**
- ❌ **禁止** 删除真票回放且不留迁移说明
- ❌ **禁止** 动其他测试文件 / 动 data/ / 动 registry / 动生产库

## §四 具体改写指引（函数签名差异）

旧：`S.adj_for_stock(code: str, window: list[str], events: dict[str, list], anyrec: set) → (vals: dict[str, float|None], status: str, info: dict)`
新：`compute_factor_series(code: str, dates: list[int], closes: list[float], events: list[tuple]) → dict[int, float]`

| 差异 | 旧 | 新 |
|---|---|---|
| events 格式 | `dict[code] = [(date_str, (D, P_prev_float, song, pei))]`，P_prev 提前算好传 | `list[(ev_date_int, D, pei_price, song, pei)]`，P_prev 由 dates/closes 自动算 |
| 返回 | `(vals, status, info)` 三元组 | 单个 `{trade_date_int: factor}` dict |
| 窗口前 P_prev 缺 | 返回 `status='broken'` | 事件被 `if i==0: continue` 静默跳过 |
| 无窗口前事件 | `info['has_baseline']=False, baseline=1.0` | 无 `ev_cum` 时 `result[t]=1.0`（L197 else 分支） |

→ 合成用例改写：monkeypatch 目标从 `S.read_tdx_daily` 改为调用者的 `load_day_closes` / 直接构造 dates/closes；不再有 status/info 断言，改为对 Route A 返回 dict 逐 key 断言。

> **路径前置（PM-688 实测，避免交付被打回）**：生产脚本常量 `TDX_ROOT=/home/kelvin/tdx_data/new_tdx` 在**本机不存在**；实际数据在 `/home/super/tdx_data/new_tdx`（`T0002/hq_cache/gbbq` 5.65MB、4 只真票 `vipdoc/sz/lday/*.day` 均在位）。测试侧须 monkeypatch 模块级 `TDX_ROOT` / `GBBQ_PATH`，或直接构造 `dates/closes` 与 `events`；**不得改生产文件**。真票回放不得因路径缺失而 skip（§三 第 2 禁）。

## §五 交付物

| # | 落点 |
|---|---|
| 1 | 改写后的 [test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py)（保留文件名；3 条等价合成 + 第 4 条真票回放） |
| 2 | 交付件（逐条映射表 + 改前 ImportError 原文 + 改后 pytest 全绿输出 + 变异测试 FAIL 证据） |
| 3 | **必须** 在交付件文末加注：`data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源` |

## §六 反例门槛（交付方必须逐条给证据，缺一即打回）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 重建 slde241_backfill.py 让旧用例通过 | 交付件必须拒绝此方案，说明"测假对象自欺" |
| R2 | 直接 skip/xfail 或无等价用例就删用例 | 交付件必须保留 3 条等价合成 + 第 4 条真票回放（4 只参数化）；不得 skip/xfail |
| R3 | 把「窗口前事件必须参与」的断言改成「允许写 1.0」 | 交付件必须保留原缺陷语义断言 + 变异测试 FAIL 证据 |
| R4 | 删掉真票回放且不留迁移说明 | 交付件必须保留 4 只真票断言（Route A 公式值 vs 库 2026-10-30） |

## §七 验收门槛

### 正向

- [ ] `python3 -m py_compile tests/test_slde241_adj_baseline.py` 通过
- [ ] `pytest tests/test_slde241_adj_baseline.py -v` 全绿（EXIT=0），测试函数数 = 4（3 合成 + 第 4 条参数化真票），case 数 = 3 + 4 = 7
- [ ] 核心断言语义保留：窗口前事件累乘、基线 carry-forward、无基线=1.0、窗口内事件乘数
- [ ] 变异测试（摘掉窗口前事件）必须 FAIL

### 红线（触碰即 FAIL）

1. `data/slde241/slde241_backfill.py` 出现 → FAIL
2. 用例 skip/xfail ≥1 条 → FAIL
3. Route A 生产文件被改 → FAIL
4. 删真票回放 → FAIL
5. 断言放宽（如窗口前事件允许写 1.0）→ FAIL

### 后续

交付 → PM 粗评 → 签 R11 DS-QA-133 → QA 复核 → 采信 / 打回。

---

*PM 派单 · 2026-11-28 · PM-686 · P2 · 测试资产破损处置 · Route A 回归防线迁移*

---

## 派单修订记录

> **修订 1 · 2026-11-28 15:57 · PM-688**：按用户裁定「按提示词字面执行，把第 4 条当真票处理」修订。
> - §二.2 由「前 4 条合成用例改写」改为「前 **3** 条合成用例改写」；
> - §二.3 真票回放定位为「**第 4 条**」；
> - 新增 §二.5：原第 4 条合成用例 `test_broken_when_pre_event_before_tdx_start` **不迁移**，Route A「`i==0: continue` 静默跳过」分支无单测覆盖，PM 明确接受该缺口；
> - 连带修订：§三 第 2 禁加例外、§五 第 1 项用例构成、§六 R2、§七 正向验收（函数数 4 / case 数 7）。
> - **未修订**：红线 5 条、反例 R1/R3/R4、§一 事实、禁改生产公式边界，均保持原样。
> - 上述修订为用户裁定结果，承接方与 R11 复核方**不得**以此前版本或「覆盖缺口」为由打回，亦不得擅自补加第 5 条用例。
>
> **补充 · 2026-11-28 · PM-688（实测新增前置，不构成新要求）**：§四 增加「路径前置」说明——生产常量 `/home/kelvin/tdx_data/new_tdx` 本机不存在，实际数据在 `/home/super/tdx_data/new_tdx`；测试侧 monkeypatch 路径或直接构造入参，真票回放不得 skip。

---

## §八 承接角色提示词（可直接复制给开发）

> 下面是给开发角色的执行提示词，与 §二–§七 配套使用；两者冲突时以 **§三 硬边界** 为准。

```
你是 FusionTrader 的【开发】角色，承接 DS-DEV-016：测试资产破损处置 —— test_slde241_adj_baseline.py 回归防线迁移。

【身份】PM 派单，持 DS-* 单号；索引 #453；台账 PM-686/PM-688；时限 12-11 前闭环。

【背景事实（PM 已核，直接采信，无需再验）】
1. tests/test_slde241_adj_baseline.py 当前 ImportError：L24-26 的 sys.path.insert(ROOT/"data"/"slde241") + import slde241_backfill
2. data/slde241/ 目录整体不存在，原件未入 git、不可恢复
3. 被测函数 slde241_backfill.adj_for_stock 已不在生产链路
4. 现役实现：scripts/dsde200_backfill_adjfactor_routeA.py 的 compute_factor_series(code, dates, closes, events) → dict[int,float]（L159-198）
5. Route A 算法：上市首日=1.0；逐事件 cum *= P_prev/ref，ref=(P_prev-D+pei_price*pei)/(1+song+pei)；factor(t)=最后一个 ev_date<=t 的 cum，无则 1.0
6. 结构上不存在「窗口内 adj 为 NULL 就写 1.0」缺陷

【任务范围（照做，不多不少）】
1. 删 L24-26 的 sys.path 注入与 import slde241_backfill
2. 前 3 条合成用例改写为 Route A 等价用例，核心断言保留：
   a. 窗口前有除权事件 → 窗口值=基线，不得因窗口内无事件而得到 1.0
   b. 窗口前无事件 → 值为 1.0
   c. 窗口内事件 → 基线 × 窗口内事件乘数
3. 第 4 条 = 真票回放 sz.000001 / sz.000831 / sz.002129 / sz.002623，
   断言改为「Route A 重算值 == 生产库 2026-10-30 累计 adj_factor」（库值见交付物或直接查库）
4. 改写后仍须能捕获原缺陷：人为摘掉「窗口前事件」的累乘（如临时删除 L195-196 的 while j<n 循环，
   只让 ev_date==t 的事件命中），用例必须 FAIL；这条要留变异测试证据
5. 原第 4 条合成用例 test_broken_when_pre_event_before_tdx_start 不迁移，**不要**改名保留、
   **不要**自行补成第 5 条用例。Route A 的「事件早于上市首日 → i==0: continue 静默跳过」分支
   本次无专门覆盖，是 PM 明确的已知缺口，不要试图补。

【路径前置】
生产常量 TDX_ROOT=/home/kelvin/tdx_data/new_tdx 在本机不存在。实际数据在
/home/super/tdx_data/new_tdx（gbbq 在 T0002/hq_cache/gbbq，日线在 vipdoc/sz/lday/）。
测试侧 monkeypatch 模块级 TDX_ROOT/GBBQ_PATH，或直接构造 dates/closes 与 events；不得改生产文件。
真票回放不得因路径缺失而 skip。

【硬边界（碰一条即打回）】
- 禁止重建 data/slde241/slde241_backfill.py 让旧用例跑通（测假对象=自欺）
- 禁止 skip / xfail 掩盖
- 禁止把「窗口前事件必须参与」的断言改成「允许写 1.0」
- 禁止修改 scripts/dsde200_backfill_adjfactor_routeA.py 的生产公式与判据（只许改 tests/）
- 禁止删真票回放且不留迁移说明
- 禁止动其他测试文件、动 data/、动 registry、动生产库

【函数签名差异，改写时注意】
旧：S.adj_for_stock(code, window: list[str], events: dict[str,list], anyrec: set) → (vals, status, info)
     events 形如 dict[code]=[(date_str,(D,P_prev_float,song,pei))]，P_prev 提前算好传
新：compute_factor_series(code, dates: list[int], closes: list[float], events: list[tuple]) → dict[int,float]
     events 形如 [(ev_date_int, D, pei_price, song, pei)]，P_prev 由 dates/closes 内部算
差异：无 status/info，无 broken 状态；P_prev 缺失时是 continue 静默跳过，不是 broken

【交付物】
1. 改写后的 tests/test_slde241_adj_baseline.py（保留文件名；3 条合成 + 第 4 条真票回放）
2. 交付件，写清：原→新用例逐条映射、改前 ImportError 原文、改后 pytest 输出、变异测试 FAIL 证据
3. 交付件文末**必须**加注：data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源

【验收】
- python3 -m py_compile 通过
- pytest -v 全绿 EXIT=0；测试函数数=4（3 合成+第 4 条参数化真票），case 数=7
- 变异测试 FAIL 证据齐全

【红线】
1. data/slde241/slde241_backfill.py 出现 → FAIL
2. 用例 skip/xfail ≥1 条 → FAIL
3. Route A 生产文件被改 → FAIL
4. 删真票回放 → FAIL
5. 断言放宽（窗口前事件允许写 1.0）→ FAIL

【时点与联动】
不阻塞 12-18 OOS 行使，但须 12-11 前闭环。交付后通知 PM，由 PM 粗评并签 DS-QA-133 走 R11。
若真票重算值 ≠ 库值：停手，直接上报 PM，不要改断言、不要 xfail、不要换基准日。

*开发 · DS-DEV-016 · 按本提示词执行*
```

*修订 · 2026-11-28 15:57 · PM-688 · 按提示词字面 · 第 4 条 = 真票回放*
