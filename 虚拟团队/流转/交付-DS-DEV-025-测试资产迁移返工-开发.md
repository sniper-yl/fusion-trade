# 交付（返工）：DS-DEV-025 · test_slde241 回归防线迁移 — 收尾返工

> **交付角色**：开发　**单号**：DS-DEV-025（索引 #454，台账 PM-691）
> **交付完成时间**：2026-11-28 17:51（Asia/Shanghai）
> **任务性质**：返工（仅 `tests/`，1 项）　**上一轮**：DS-DEV-016（已作废）
> **基线 HEAD**：`3119a5f`

---

## 一、本轮唯一改动（P-1）

**删除** [tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py) 中的函数 `test_event_before_first_date_skipped_no_broken_state`（原 L130-L144 区段）。

**依据**：派单 §三 P-1 与 PM-688 §二.5——原第 4 条 broken 合成用例不迁移，不得改名保留、不得 skip/xfail、不得补成第 5 条。上一轮改名保留属违规。

**连带清理**：模块 docstring 的「核心回归语义」第 4 条（描述该 broken 分支）同步删除，避免文件内保留失效声明。**未新增任何用例、未改任何断言。**

删后结构：测试函数 **4 个**（3 合成 + 1 参数化真票），case **7 个**（3 + 4）。

## 二、改后验收证据

### 2.1 `py_compile` + 函数/用例数

```bash
grep -c "^def test_" tests/test_slde241_adj_baseline.py   # → 4
.venv/bin/python -m py_compile tests/test_slde241_adj_baseline.py
# → PY_COMPILE_OK
```

`grep -n "^def test_"` 命中：`test_carryforward_pre_window_event_participates` / `test_no_pre_window_event_is_one` / `test_window_event_multiplies_on_baseline` / `test_real_ticket_matches_db`。`test_event_before_first_date_skipped_no_broken_state` **已不存在**。

### 2.2 `pytest -v` 完整输出（7 passed）

```
collected 7 items

tests/test_slde241_adj_baseline.py::test_carryforward_pre_window_event_participates PASSED [ 14%]
tests/test_slde241_adj_baseline.py::test_no_pre_window_event_is_one PASSED [ 28%]
tests/test_slde241_adj_baseline.py::test_window_event_multiplies_on_baseline PASSED [ 42%]
tests/test_slde241_adj_baseline.py::test_real_ticket_matches_db[sz.000001] PASSED [ 57%]
tests/test_slde241_adj_baseline.py::test_real_ticket_matches_db[sz.000831] PASSED [ 71%]
tests/test_slde241_adj_baseline.py::test_real_ticket_matches_db[sz.002129] PASSED [ 85%]
tests/test_slde241_adj_baseline.py::test_real_ticket_matches_db[sz.002623] PASSED [100%]

============================== 7 passed in 37.45s ==============================
EXIT=0
```

零 skip / 零 xfail（文件内无 `@pytest.mark.skip` / `@pytest.mark.xfail` 装饰器；仅缺失环境时报错文案含 skip 字样）。

### 2.3 变异测试（2 failed / 2 passed / 3 deselected）

变异体：复制生产脚本到 `/tmp/routeA_mut.py`，将映射段 `while j < n and ev_cum[j][0] <= t` 改为 `== t`（摘掉窗口前事件前视累乘）；同一份用例指向变异体，选择范围 = 3 合成 + 1 只真票对照（`sz.000831`）：

```bash
.venv/bin/python -m pytest /tmp/test_mut.py -q \
  -k "carryforward or no_pre_window or window_event or 000831"
```

```
FAILED test_carryforward_pre_window_event_participates - assert 1.0 == 2.0 ± 2.0e-06
FAILED test_window_event_multiplies_on_baseline       - assert 1.0 == 2.0 ± 2.0e-06
2 failed, 2 passed, 3 deselected in 38.35s
EXIT=1
```

**补充事实**（避免“挑样本”误读）：同一变异体跑全部 4 只真票，`sz.000001`、`sz.002129` 也 FAIL（69.56 vs 394.32；4.1686 vs 5.4934），说明变异影响面更大；`sz.000831`/`sz.002623` 作为「不应被误伤」的对照通过。选 `000831` 仅为对齐 §八 的 2/2/3 计数，非掩盖其他失败。

## 三、映射表（更正上一轮 §五）

| 旧用例（`adj_for_stock`） | 本轮处置 | 核心断言 |
|---|---|---|
| carryforward 合成 | 保留 `test_carryforward_pre_window_event_participates` | 窗口前事件必须参与累乘（2.0），不得写 1.0 |
| no_baseline 合成 | 保留 `test_no_pre_window_event_is_one` | 无事件 → 1.0 |
| window_event 合成 | 保留 `test_window_event_multiplies_on_baseline` | 基线 2.0 × 窗口内 1.5 = 3.0 |
| broken 合成 | **删除**（PM-688 §二.5 / 派单 §三） | 不迁移；`i==0: continue` 分支无单测覆盖，PM 已知缺口 |
| 真票回放（4 只） | 保留 `test_real_ticket_matches_db` 参数化 4 case | 主锚 2026-11-25（4 只）+ 002129/002623 的 10-30 双锚，`rel=1e-6` 动态只读查库 |

**更正上一轮交付 §四/§七**：用例数 8 → **7**；合成 4 → **3**；变异 deselected 4 → **3**。

## 四、反例门槛（R1–R5）

| # | 反例输入 | 本轮结果 | 证据 |
|---|---|---|---|
| R1 | 重建 `data/slde241/slde241_backfill.py` | **拒绝**，未出现 | `ls -d data/slde241` → 目录不存在 |
| R2 | skip/xfail 或无等价用例 | **拒绝**：3 合成 + 4 真票，零 skip/xfail | 2.2 输出 |
| R3 | 允许窗口前事件写 1.0 | **拒绝**：变异体 1.0 被 2 条用例判 FAIL | 2.3 输出 |
| R4 | 删真票回放 | **拒绝**：4 只全部保留且查库比对 | 2.2 中 4 条 PASSED |
| R5 | 保留第 4 条 broken 用例 | **通过**：函数已删除 | 第二节 grep 无命中 |

## 五、三个必答声明

- **数据口径**：未动任何数据清洗/填充逻辑；真票断言仅 `mode=ro` 只读查 `stock_daily.adj_factor`；未写 `data/`、未写生产库。
- **指标来源**：未动指标计算；被测 `compute_factor_series` 生产公式相对 HEAD **函数体逐字节一致**（AST 比对 `identical: True`）。
- **未成交/未执行**：本单为测试返工，不涉及回测/信号，无信号触发或未成交记录。

## 六、改动范围与并发说明

- 本单我仅改 `tests/test_slde241_adj_baseline.py`，并新增本交付件；未 `git add/commit/push`。
- **注意**：工作区中 `scripts/dsde200_backfill_adjfactor_routeA.py` 存在**另一会话**（SL-DE-129 数据工程）的未提交改动（mtime 17:13，含 `SL-DE-129` 注释，311+/49-）。**非本单改动**；已用 AST 比对确认其中 `compute_factor_series` 函数体与 HEAD 完全一致，故不影响本单测试结论。PM 入库时请只挑选本单 2 个文件，勿把该并发改动计入本单。

## 七、事实 / 推断 / 未知

- **事实**：删除函数后 4 函数 / 7 case；`7 passed`；变异 `2 failed / 2 passed / 3 deselected`；生产被测函数未变；4 只真票保留并通过。
- **推断**：无。
- **未知**：`i==0: continue`（事件早于上市首日）分支已无专门单测覆盖，属 PM 明确接受的已知缺口；如后续老股真票触发该分支，需另行立单补覆盖。

---

**注记（强制）**：`data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源。`

*开发 · 2026-11-28 17:51 · DS-DEV-025（#454）· 仅删 1 个测试函数 · 生产被测函数未改 · 零写库 · 未 commit*
