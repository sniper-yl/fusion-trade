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
2. **重写前 4 条合成用例**，针对 Route A `compute_factor_series`，**核心断言保留原缺陷语义**：
   - 窗口前已发生的除权事件必须参与累乘，不得因「窗口内无事件」而得到 1.0
   - 窗口前无事件 → 值应为 1.0（原正确行为保持）
   - 窗口内事件 = 基线 × 窗口内事件乘数
3. **保留真票回放**：sz.000001/000831/002129/002623 断言改为「Route A 公式重算值 == 生产库 2026-10-30 累计 adj_factor」；真票断言不再 xfail（Route A 用 `load_day_closes` 直读 TDX 日线 + `load_gbbq_events` 直读 gbbq，不再依赖退役的 `S.GBBQ` 路径）
4. **改写后必须仍能捕获原缺陷**：人为把「窗口前事件」从累乘中摘掉（例如临时删除 `compute_factor_series` L195-196 的 `while j<n` 循环，只让 `ev_date==t` 的事件被命中），用例必须 FAIL

## §三 硬边界

- ❌ **禁止**「重建 `data/slde241/slde241_backfill.py` 让旧用例跑通」——造假实现测假对象属自欺
- ❌ **禁止** 直接 skip/xfail 掩盖；无等价用例不得删用例（删则测试资产永久丢失）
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

## §五 交付物

| # | 落点 |
|---|---|
| 1 | 改写后的 [test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py)（保留文件名与用例数量，前 4 合成 + 真票回放） |
| 2 | 交付件（逐条映射表 + 改前 ImportError 原文 + 改后 pytest 全绿输出 + 变异测试 FAIL 证据） |
| 3 | **必须** 在交付件文末加注：`data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源` |

## §六 反例门槛（交付方必须逐条给证据，缺一即打回）

| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 重建 slde241_backfill.py 让旧用例通过 | 交付件必须拒绝此方案，说明"测假对象自欺" |
| R2 | 直接 skip/xfail 或无等价用例就删用例 | 交付件必须保留 4 条等价合成 + 1 条真票回放；不得 skip/xfail |
| R3 | 把「窗口前事件必须参与」的断言改成「允许写 1.0」 | 交付件必须保留原缺陷语义断言 + 变异测试 FAIL 证据 |
| R4 | 删掉真票回放且不留迁移说明 | 交付件必须保留 4 只真票断言（Route A 公式值 vs 库 2026-10-30） |

## §七 验收门槛

### 正向

- [ ] `python3 -m py_compile tests/test_slde241_adj_baseline.py` 通过
- [ ] `pytest tests/test_slde241_adj_baseline.py -v` 全绿（EXIT=0），用例数 ≥5（4 合成 + 1 参数化真票）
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
