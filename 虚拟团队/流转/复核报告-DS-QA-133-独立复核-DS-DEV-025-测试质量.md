# 复核报告：DS-QA-133 · 独立复核 DS-DEV-025（test_slde241 回归防线迁移 — 收尾返工）

> **产出会话**：测试/质量（**独立会话**，非 PM、非开发代写）
> **复核单**：`流转/复核单-DS-QA-133-独立复核-DS-DEV-025-测试质量.md`（索引 #454-1，PM-693，2026-11-28 18:29:48，6821B）
> **复核对象**：`流转/交付-DS-DEV-025-测试资产迁移返工-开发.md`（mtime 2026-11-28 17:52:00，6837B；交付自述 17:51）
> **被复核交付物**：[tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py)（mtime 17:47:25，7725B）
> **复核时间**：2026-11-28 18:39（Asia/Shanghai）
> **基线**：交付件声明 `3119a5f`；实测当前 HEAD = `119cdb9`（`3119a5f` 为祖先，见 §六.2）

## 结论

**PASS_WITH_CAVEAT。**

E1–E7 全过；E8 缺「改前 ImportError 原文」一项文档要件（我已独立复现该原文，见 §2.8），列为 CV-1，不影响回归防线有效性；红线 R1–R6 **零触碰**；反例 C1–C5 全部按预期。

| # | 必验项 | 判定 | 一句话依据 |
|---|---|---|---|
| E1 | 函数数 4 / 被删函数 0 命中 | **PASS** | `grep -c '^def test_'` = 4；被删函数名命中 0 |
| E2 | 7 passed、零 skip/xfail | **PASS** | 独立重跑 7 passed / 39.29s / EXIT=0；无 skip/xfail 装饰器 |
| E3 | 变异体核心两条 FAIL | **PASS** | `<=t`→`==t` 后 carryforward、window_event 均 FAIL（1.0 vs 2.0） |
| E4 | `compute_factor_series` 与 HEAD 一致 | **PASS** | 生产文件 diff 命中 0；AST 抽取函数体 sha256 相同 |
| E5 | 真票主锚 11-25 + 双锚、rel=1e-6、只读查库 | **PASS** | 4 只 11-25 rel=0；002129/002623 10-30 rel=0；均 `mode=ro` |
| E6 | `data/slde241/` 不存在、无假实现引用 | **PASS**（附注） | 目录不存在、无 import；仅 docstring 1 处历史说明（CV-2） |
| E7 | 核心断言语义 2.0 / 1.0 / 3.0 | **PASS** | 源码断言 + C2/C3 交叉验证 |
| E8 | 交付件五要件齐全 | **PARTIAL** | 映射表/pytest 输出/变异证据/永久缺失注记齐全；**缺改前 ImportError 原文** |

---

## 一、取证方式声明

- 全程**只读**：未改仓库源码与交付件、未写库（sqlite `mode=ro`）、未 `git add/commit/push`、未装包、未启停服务。
- 临时产物全部在 `/tmp/dsqa133/`，未污染 `data/`：
  - `routeA_mut.py`（变异体）、`test_mut.py`（指向变异体的用例副本）、`test_c2.py`（断言放宽反例）、`test_c4.py`（删真票反例）、`test_orig_head.py`（HEAD 版测试副本，用于复现改前 ImportError）；
  - `e5_recompute.log`、`e3_mut_full.log`（可复跑证据）。
- 用例副本仅把 `ROOT` 指向仓库、`SCRIPT` 指向 `/tmp` 变异体，其余断言逐字未改。

---

## 二、E1–E8 逐条取证（命令 + 输出）

### 2.1 E1 函数数与删除项

```bash
grep -c '^def test_' tests/test_slde241_adj_baseline.py            # → 4
grep -n '^def test_' tests/test_slde241_adj_baseline.py
# 83:def test_carryforward_pre_window_event_participates():
# 101:def test_no_pre_window_event_is_one():
# 108:def test_window_event_multiplies_on_baseline():
# 171:def test_real_ticket_matches_db(code, routeA_env):
grep -c 'test_event_before_first_date_skipped_no_broken_state' tests/test_slde241_adj_baseline.py
# → 0（grep 退出码 1）
```

`pytest` 收集数 = **7**（3 合成 + 1 参数化真票 ×4），与「4 函数 / 7 case」一致。

### 2.2 E2 独立重跑

```bash
.venv/bin/python -m pytest tests/test_slde241_adj_baseline.py -v
```

```
platform linux -- Python 3.14.10, pytest-9.2.0, pluggy-1.7.0
collected 7 items
test_carryforward_pre_window_event_participates PASSED [ 14%]
test_no_pre_window_event_is_one PASSED [ 28%]
test_window_event_multiplies_on_baseline PASSED [ 42%]
test_real_ticket_matches_db[sz.000001] PASSED [ 57%]
test_real_ticket_matches_db[sz.000831] PASSED [ 71%]
test_real_ticket_matches_db[sz.002129] PASSED [ 85%]
test_real_ticket_matches_db[sz.002623] PASSED [100%]
============================== 7 passed in 39.29s ==============================
PYTEST_EXIT=0
```

零 skipped / 零 xfailed。`grep -nE '@pytest\.mark\.(skip|xfail)|pytest\.skip\(|pytest\.xfail\('` → 无命中（退出码 1）。文件内 `pytest.fail("…禁止 skip 掩盖")` 仅为缺失环境时的报错文案，不构成 skip 标记（符合复核单 §三 R2 的排除口径）。

### 2.3 E3 自建变异体（`/tmp`，未动仓库）

```bash
# 变异点：scripts/dsde200_backfill_adjfactor_routeA.py L199
#   while j < n and ev_cum[j][0] <= t:   →   ... == t:
.venv/bin/python -m pytest /tmp/dsqa133/test_mut.py -q -rf
```

```
FAILED test_carryforward_pre_window_event_participates - assert 1.0 == 2.0 ± 2.0e-06
FAILED test_window_event_multiplies_on_baseline       - assert 1.0 == 2.0 ± 2.0e-06
FAILED test_real_ticket_matches_db[sz.000001] - assert 69.55966653643767 == 394.3208479722221
FAILED test_real_ticket_matches_db[sz.002129] - assert 4.1686021987754405 == 5.493403211100892
4 failed, 3 passed in 38.82s   EXIT=1
```

核心两条（carryforward / window_event）**均 FAIL**，满足 E3。另按交付件同口径复跑：

```bash
.venv/bin/python -m pytest /tmp/dsqa133/test_mut.py -q \
  -k "carryforward or no_pre_window or window_event or 000831"
# → 2 failed, 2 passed, 3 deselected in 44.85s   EXIT=1
```

与交付件 §2.3 的 `2 failed / 2 passed / 3 deselected` **完全一致**。全量结果（4 failed / 3 passed）也与交付件 §2.3「补充事实」一致：000001/002129 亦 FAIL，000831/002623 通过，非挑样本掩盖。

### 2.4 E4 生产公式未改

```bash
git diff -U0 | grep -c 'compute_factor_series'                              # → 6
git diff -U0 -- scripts/dsde200_backfill_adjfactor_routeA.py | grep -c ...  # → 0
git diff -U0 -- tests/ | grep -c 'compute_factor_series'                    # → 6
```

全量 diff 的 6 处**全部落在 `tests/`**（用例对被测函数的调用），生产文件 diff 命中 **0**。再以 AST 抽取函数体逐字节比对：

```
HEAD_func_found: True   WT_func_found: True
HEAD_sha256: 347bc1894e448a11e7ce193ac0ced489142b26754f75ea83b0bcd01e342741dd
WT_sha256  : 347bc1894e448a11e7ce193ac0ced489142b26754f75ea83b0bcd01e342741dd
byte_identical: True    （各 40 行）
```

生产文件整体确有他线改动（311+/49-，见 §五），但 `compute_factor_series` 与 HEAD 逐字节一致，**R3 不触碰**。

### 2.5 E5 真票锚点（只读查库 + 独立重算）

```bash
sqlite3: file:data/fusiontrader.db?mode=ro   # 只读连接
SELECT code, trade_date, adj_factor FROM stock_daily WHERE code IN (4 只) AND trade_date IN ('2026-11-25','2026-10-30');
```

库值实测：

| 代码 | 2026-10-30 库值 | 2026-11-25 库值 |
|---|---|---|
| sz.000001 | 127.662888 | **394.3208479722221** |
| sz.000831 | 4.193114773841698 | **4.946062760976181** |
| sz.002129 | 5.493403211100892 | **5.493403211100892** |
| sz.002623 | 1.120100670590974 | **1.120100670590974** |

独立重算（本地 gbbq + TDX 日线，`compute_factor_series`）并与库值比对（`/tmp/dsqa133/e5_recompute.log`）：

```
sz.000001 2026-11-25: calc=394.3208479722221 db=394.3208479722221 rel=0.000e+00 PASS
sz.000831 2026-11-25: calc=4.946062760976181 db=4.946062760976181 rel=0.000e+00 PASS
sz.002129 2026-11-25: calc=5.493403211100892 db=5.493403211100892 rel=0.000e+00 PASS
sz.002129 2026-10-30: calc=5.493403211100892 db=5.493403211100892 rel=0.000e+00 PASS
sz.002623 2026-11-25: calc=1.120100670590974 db=1.120100670590974 rel=0.000e+00 PASS
sz.002623 2026-10-30: calc=1.120100670590974 db=1.120100670590974 rel=0.000e+00 PASS
# 反证（不应作为锚）：000001 10-30 calc=394.3208 vs db=127.6629（rel=2.089）
#                     000831 10-30 calc=4.9461 vs db=4.1931（rel=0.1796）
```

源码确认：`ROUTE_A_ANCHOR = "2026-11-25"`（4 只全部）、`ROUTE_A_1030 = {"sz.002129","sz.002623"}` 追加双锚、`pytest.approx(..., rel=1e-6)` 精确比对、`_db_adj()` 以 `mode=ro` 动态查库（非硬编码）。**R4 不触碰**。

### 2.6 E6 假实现未重建

```bash
ls -d data/slde241            # → 没有那个文件或目录（退出码 2）
grep -rn 'slde241_backfill' --include='*.py' .   # 唯一命中：tests/…:5 docstring 历史说明
```

`git status` 无 `data/slde241*` 新增，无 `slde241_backfill.py`。测试文件无 `import slde241_backfill`、无 `sys.path.insert(.../slde241)`。docstring 第 5 行仍文字提及旧文件路径（说明迁移背景），属文档性历史说明而非可执行引用，记为 CV-2，不触碰 R1。

### 2.7 E7 核心断言语义

源码逐条核对（[tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py#L83-L145)）：

- 窗口前事件参与累乘：`assert series[20261110] == pytest.approx(2.0)` —— **不是 1.0**；
- 无事件：`assert series[20261110] == pytest.approx(1.0)`；
- 窗口内事件：`assert series[20261111] == pytest.approx(3.0)`（= 2.0 × 1.5）。

交叉验证：变异摘掉前视累乘 → 两条变 1.0 被 FAIL（§2.3）；人为把核心断言写成 1.0 → 正确实现下 FAIL（§四 C2）。语义未被削弱，**R5 不触碰**。

### 2.8 E8 交付件合规

| 要件 | 结果 | 位置/说明 |
|---|---|---|
| 旧用例→新用例逐条映射表 | 有 | §三（含 broken 行「删除」处置与计数更正） |
| 改前 ImportError **原文** | **缺** | §一仅一句「`import slde241_backfill` → `ModuleNotFoundError`」，未贴 traceback 原文 |
| 改后 `pytest -v` 输出 | 有 | §2.2（7 passed 全文 + EXIT=0） |
| 变异 FAIL 证据 | 有 | §2.3（2/2/3 输出 + 补充事实） |
| 永久缺失注记 | 有 | 文末「`data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源。`」 |

缺失项已由本复核独立补齐（`/tmp/dsqa133/test_orig_head.py` = `git show HEAD:tests/…` 副本）：

```
ERROR collecting test_orig_head.py
/tmp/dsqa133/test_orig_head.py:26: in <module>
    import slde241_backfill as S  # noqa: E402
E   ModuleNotFoundError: No module named 'slde241_backfill'
!!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!!
1 error in 0.18s   EXIT=2
```

---

## 三、红线 R1–R6

| # | 红线 | 判定 | 证据 |
|---|---|---|---|
| R1 | 出现 `data/slde241/slde241_backfill.py` | 未触碰 | 目录不存在；`git status` 无该路径 |
| R2 | 用例 skip / xfail ≥1 | 未触碰 | 装饰器 grep 0 命中；7 passed 零 skip/xfail |
| R3 | Route A 生产公式被改 | 未触碰 | 生产 diff 命中 0；函数体 sha256 与 HEAD 相同 |
| R4 | 删真票回放 | 未触碰 | 4 只参数化全在且 PASSED |
| R5 | 断言放宽（前视事件允许 1.0） | 未触碰 | 断言 2.0 保留；变异/C2 双向验证 |
| R6 | 被删函数复活 | 未触碰 | 函数名命中 0 |

---

## 四、反例 C1–C5

| # | 反例 | 实测 | 结论 |
|---|---|---|---|
| C1 | 重建 `slde241_backfill.py` 让旧用例通过 | 目录不存在、无该文件、测试无该 import | 未重建，符合预期 |
| C2 | 核心断言改成 `== 1.0` | `/tmp/dsqa133/test_c2.py`：`assert 2.0 == 1.0 ± 1.0e-06` → **1 failed**（0.57s） | 断言非空洞，符合预期 |
| C3 | 变异摘掉窗口前事件累乘 | 核心两条 FAIL（1.0 vs 2.0）；全量 4 failed / 3 passed | 防线有效，符合预期 |
| C4 | 删除真票回放 | `/tmp/dsqa133/test_c4.py --collect-only` → **3 tests collected** | 可被识别，符合预期 |
| C5 | 锚点改回 10-30 | 000001 `394.3208 vs 127.6629`（rel=2.089）、000831 `4.9461 vs 4.1931`（rel=0.1796）→ 必然 FAIL | **PM 裁定改 11-25 的原因，非交付缺陷** |

---

## 五、环境隔离核对

`git status --short`：

```
 M scripts/dsde200_backfill_adjfactor_routeA.py      ← SL-DE-129（diff 中 "SL-DE-129" 6 处）
 M scripts/systemd/install_all_units.sh              ← DS-DE-218（diff 仅 fundflow-daily 两条 + slde094 日更）
 M tests/test_slde241_adj_baseline.py                ← 本单唯一代码改动（181+/120-）
?? scripts/dsde218/、scripts/slde094_daily_ingest.py、fundflow-daily.{service,timer}   ← DS-DE-218
?? 虚拟团队/流转/ 下 DS-DE-218 / SL-DE-129 / SL-AR-025 交付与派单件             ← 他线
?? 虚拟团队/流转/交付-DS-DEV-025-…-开发.md                                     ← 本单交付件
```

本单归属仅 2 项：`tests/test_slde241_adj_baseline.py`（M）+ 交付件（未跟踪）；本报告为新增加的文件。其余均他线，未计入判定。

`git diff --stat -- tests/` = **181 insertions, 120 deletions**，与复核单 §五「本单只应改 1 个文件」相符。测试文件 diff 显示旧名用例（`test_carryforward_baseline_from_pre_window_event` 等，含 `test_broken_when_pre_event_before_tdx_start`）整体替换为新名 4 条，无「改名保留第 4 条」。

---

## 六、R11 三机械自证

1. **mtime 时序**：本报告落盘时间 **2026-11-28 18:39** 之后 → > 复核单 **18:29:48** > 交付件 **17:52:00**（`stat -c '%y %s %n'` 实测）。
2. **首屏真独立署名**：首屏已写明「产出会话：测试/质量（独立会话，非 PM、非开发代写）」+ 复核单号 + 复核对象。
3. **取证可复跑**：§2 全部命令可在仓库根目录原样执行；变异/反例副本保留于 `/tmp/dsqa133/`（`routeA_mut.py`、`test_mut.py`、`test_c2.py`、`test_c4.py`、`test_orig_head.py`、`e3_mut_full.log`、`e5_recompute.log`），未改仓库源码制造证据。

补充说明（非缺陷）：交付件声明基线 `3119a5f`，实测当前 HEAD `119cdb9`（`3119a5f` 为祖先，`git log` 可见）。E4 已按当前 HEAD 重新比对，结论不受影响。

---

## 七、缺陷与 CAVEAT

**功能缺陷：0 项。**

**CAVEAT（不阻断，建议下轮补）**：

- **CV-1（文档）**：交付件缺「改前 ImportError 原文」traceback。复核单 E8 明确要求该要件；建议在交付件 §一补 3–4 行原文（本报告 §2.8 已给出可复用文本）。不影响测试有效性与回归防线。
- **CV-2（措辞）**：测试文件 docstring 第 5 行仍文字提及 `data/slde241/slde241_backfill.py`（迁移背景说明，无 import/路径注入）。若严格按 E6「无引用」字面，可改写为「旧实现（已永久缺失）」；不建议为此重开工单。

**已知缺口（PM 已接受，不据此打回）**：Route A `if i == 0: continue`（事件早于上市首日）分支无专门单测覆盖，责任在 PM（复核单 §七）。

---

## 八、事实 / 推断 / 未知

- **事实**：4 函数 / 7 case；7 passed 零 skip/xfail；被删函数 0 命中；`data/slde241/` 不存在；生产函数与 HEAD 逐字节一致；4 只真票 11-25 rel=0，002129/002623 10-30 rel=0；变异后核心两条 FAIL；红线 0 触碰；本单代码改动仅 1 个测试文件。
- **推断**：无（未以推断支撑任何判定）。
- **未知**：`i==0: continue` 分支的实际覆盖风险（PM 已知缺口）；000001/000831 的 10-30 旧口径差异成因不属本单范围，仅作 C5 对照。

## 九、边界

只读复核：未改源码/交付件、未写库（`mode=ro`）、未 `git add/commit/push`、未装包、未启停服务；临时证据仅落 `/tmp/dsqa133/`。本报告落点 `流转/复核报告-DS-QA-133-独立复核-DS-DEV-025-测试质量.md`，台账回合 QA-126，索引末尾追加变更记录，不改主表。

*测试/质量（独立会话） · 2026-11-28 18:39 · DS-QA-133 · 索引 #454-1 · PASS_WITH_CAVEAT · 红线 0 · E1–E7 全过 · E8 缺改前 ImportError 原文（CV-1）*
