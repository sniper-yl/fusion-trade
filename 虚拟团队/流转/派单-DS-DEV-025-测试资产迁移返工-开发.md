# 派单（返工）：DS-DEV-025 · test_slde241_adj_baseline.py 回归防线迁移 — 收尾返工

> **单号**：DS-DEV-025　**索引**：#454　**台账回合**：PM-691
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：返工（纯 `tests/` 改动，1 项）　**立单**：2026-11-28 17:33
> **优先级**：P2　**时限**：12-11 前闭环
> **上一轮**：交付 `交付-DS-DEV-016-测试资产破损-…`（16:05）；PM 粗评 **打回**
> **本单承接**：原错号 DS-DEV-016（测试资产件）的全部事项，**旧号作废不复用**

---

## §零 为什么换号（先说清楚，避免混淆）

`DS-DEV-016` **已被占用**：2026-11-24 PM-539 立过「window_end 信息闭合日字段实装与引擎取数改造」单，DS-QA-105 已复核 PASS。PM-686 立本事项时未查重，错误复用了该号，违反「台账/索引只增不复用编号」。

**纠正**：本事项正式号为 **DS-DEV-025**（DS-DEV 段原最大 024）。原 `派单-DS-DEV-016-测试资产破损-…` 与 `交付-DS-DEV-016-测试资产破损-…` 两份文件保留原文，仅加「作废/换号」注记，不删改正文。

---

## §一 破损事实（上一轮已核，直接采信）

| 项 | 事实 |
|---|---|
| 破损文件 | [tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py) |
| 破损行 | L24-26：`sys.path.insert(ROOT/"data"/"slde241")` + `import slde241_backfill as S` |
| 破损目录 | `data/slde241/` **整体不存在**，原件未入 git，不可恢复 |
| 被测函数 | `S.adj_for_stock`（**已不在生产链路**） |
| 现役实现 | `scripts/dsde200_backfill_adjfactor_routeA.py` → `compute_factor_series(code, dates, closes, events)`（L159-198） |
| Route A 算法 | 上市首日=1.0；逐事件 `cum *= P_prev/ref`；`factor(t)` = 最后一个 `ev_date<=t` 的 cum，无则 1.0 |
| 原缺陷 | 「窗口内 adj=NULL 就写 1.0」—— Route A 结构上不存在此缺陷 |

---

## §二 上一轮交付的核验结果（PM 已独立复跑，**这些不要重做**）

| 项 | PM 独立实测 | 结论 |
|---|---|---|
| `py_compile` | OK | 通过 |
| `pytest -v` | **8 passed / 41.80s**，零 skip / 零 xfail | 通过 |
| 变异测试 | PM 自建变异体（`<=t` → `==t`）跑出 **2 failed / 2 passed / 4 deselected** | 通过，防线有效 |
| 生产公式 | `compute_factor_series` 在 git diff 中 **0 处触及** | 通过 |
| 真票 4 只 | 全部保留，动态只读查库比对 | 通过 |
| 未重建假实现 | `data/slde241/` 无新增 | 通过 |
| 真票锚点 | PM 直查库：000001 10-30=`127.662888` / 11-25=`394.320848`；000831 10-30=`4.193115` / 11-25=`4.946063` | **PM 裁定：派单原写「10-30」是 PM 事实错误，接受改为 11-25 主锚** |

**结论**：技术质量全部达标，**唯一必须返工 1 项**。

---

## §三 本次返工范围（只做这一项）

### P-1 删除旧第 4 条合成用例

- **位置**：`tests/test_slde241_adj_baseline.py` 的 `test_event_before_first_date_skipped_no_broken_state`
- **依据**：PM-688 修订版派单 §二.5 明确「原第 4 条合成用例不迁移，**不要改名保留、不要自行补成第 5 条**」；本轮交付把它改名保留了。
- **处置**：**删除该函数**（不是 skip、不是 xfail、不是注释掉）。
- **连带**：交付件 §四（用例数）、§五（映射表该行）、§七（变异测试 deselected 数）相应更正。
- **删除后预期**：测试函数 **4 个**（3 合成 + 1 参数化真票），case **7 个**（3 + 4）。

**明确不要做的**：
- ❌ 不要因为它"有价值"而保留；
- ❌ 不要改成第 5 条用例；
- ❌ 不要用 `@pytest.mark.skip` 或 `xfail` 变相保留；
- ❌ 不要试图补 `i==0: continue` 分支的其他覆盖。

> 该分支覆盖缺口是 PM 明确的已知缺口，责任在 PM，不在承接方。

---

## §四 保持不变的判定（已裁定，不要改回去）

1. **真票锚点**：`ROUTE_A_ANCHOR = "2026-11-25"`（4 只全部）；`sz.002129` / `sz.002623` 追加 `2026-10-30` 双锚。**此锚点更正已由 PM 裁定接受**，属纠正 PM 派单事实错误，不属放宽断言（仍是 `rel=1e-6` 精确比对）。
2. **3 条合成用例的核心断言**（不得削弱）：
   - 窗口前有除权事件 → 窗口值 = 基线，不得因窗口内无事件而得到 1.0
   - 窗口前无事件 → 值 = 1.0
   - 窗口内事件 → 基线 × 窗口内事件乘数
3. **路径处理**：生产常量 `TDX_ROOT=/home/kelvin/tdx_data/new_tdx` 本机不存在，实际在 `/home/super/tdx_data/new_tdx`；测试侧解析路径，不得改生产文件，不得 skip。
4. **导入副作用抑制**：`_load_routeA()` 临时抑制 `Path.mkdir` / `logging` 以不触碰 `data/`，保留。

---

## §五 硬边界（碰一条即打回）

- ❌ 禁止重建 `data/slde241/slde241_backfill.py`（测假对象 = 自欺）
- ❌ 禁止 skip / xfail 掩盖
- ❌ 禁止把「窗口前事件必须参与」改成「允许写 1.0」
- ❌ 禁止修改 `scripts/dsde200_backfill_adjfactor_routeA.py`（只允许 `tests/` 与交付件改动）
- ❌ 禁止删除真票回放
- ❌ 禁止动其他测试文件 / 动 `data/` / 动 registry / 动生产库
- ❌ 禁止 `git add` / `commit` / `push`（入库归 PM）
- ❌ 禁止重跑并重复陈述 §二 已通过的项（不要拿"8/8 通过"当本轮成果）

---

## §六 交付物

| # | 落点 |
|---|---|
| 1 | 修改后的 [tests/test_slde241_adj_baseline.py](file:///home/super/workbuddy/fusion-trade/tests/test_slde241_adj_baseline.py)（删 1 个函数） |
| 2 | `流转/交付-DS-DEV-025-测试资产迁移返工-开发.md`（精确到分钟） |
| 3 | 交付件文末**必须**加注：`data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源` |

交付件必须写：
- 删除的用例名与理由（引用 §三）；
- 改后 `pytest -v` 完整输出（应为 7 passed）；
- 改后变异测试输出（应为 **2 failed / 2 passed / 3 deselected**）；
- 事实 / 推断 / 未知分层。

---

## §七 反例门槛（缺一即打回）

| # | 反例输入 | 期望 |
|---|---|---|
| R1 | 重建 `slde241_backfill.py` 让旧用例通过 | 拒绝，不得出现该文件 |
| R2 | skip / xfail 或删到无等价用例 | 必须保留 3 合成 + 4 真票；零 skip / 零 xfail |
| R3 | 把「窗口前事件必须参与」改成「允许写 1.0」 | 变异体必须 FAIL |
| R4 | 删真票回放且不留说明 | 4 只真票必须保留 |
| R5 | 保留 `test_event_before_first_date_skipped_no_broken_state` | 函数不存在才算过 |

---

## §八 验收门槛

### 正向
- [ ] `py_compile` 通过
- [ ] `pytest tests/test_slde241_adj_baseline.py -v` → **7 passed**，零 skip / 零 xfail
- [ ] 测试函数数 = 4（3 合成 + 1 参数化真票）；case 数 = 7
- [ ] 变异测试 → **2 failed / 2 passed / 3 deselected**
- [ ] `git diff` 仅触及 `tests/test_slde241_adj_baseline.py` 与交付件

### 红线（触碰即 FAIL）
1. `data/slde241/slde241_backfill.py` 出现 → FAIL
2. 用例 skip/xfail ≥1 条 → FAIL
3. Route A 生产文件被改 → FAIL
4. 删真票回放 → FAIL
5. 断言放宽（窗口前事件允许写 1.0）→ FAIL
6. `test_event_before_first_date_skipped_no_broken_state` 仍存在 → FAIL

---

## §九 承接角色提示词（可直接复制给开发）

```
你是 FusionTrader 的【开发】角色，承接 DS-DEV-025：test_slde241_adj_baseline.py 回归防线迁移的收尾返工。

【身份】PM 派单，索引 #454，台账 PM-691，P2，12-11 前闭环。
【换号说明】原单 DS-DEV-016 号被 PM-539 的 window_end 单占用（撞号），本事项正式号 = DS-DEV-025。旧文件保留原文只加注记。

【上一轮你已做对的部分——PM 已独立复跑确认，不要重做、不要重复陈述】
- py_compile OK
- pytest 8 passed / 41.80s，零 skip 零 xfail
- 变异测试：PM 自建变异体跑出 2 failed / 2 passed / 4 deselected，防线有效
- compute_factor_series 未被改动
- 真票 4 只保留、动态只读查库
- 未重建 slde241_backfill.py

【真票锚点裁定（PM 已定，不要改回去）】
派单原写「Route A 重算 == 库 2026-10-30」是 PM 的事实错误。PM 直查库证实：
  000001: 10-30=127.662888 / 11-25=394.320848
  000831: 10-30=4.193115   / 11-25=4.946063
10-30 是 Route A 之前的旧口径存量，11-25 才是 Route A 实际写入日。
故：ROUTE_A_ANCHOR=2026-11-25（4 只全部）+ 002129/002623 追加 10-30 双锚。保持 rel=1e-6 精确比对，不属放宽。

【本次只做 1 件事】
删除 tests/test_slde241_adj_baseline.py 里的函数 test_event_before_first_date_skipped_no_broken_state。
理由：PM-688 修订版派单 §二.5 明确「原第 4 条合成用例不迁移、不得改名保留、不得私补第 5 条」，上一轮你改名保留了，违反派单。
要求：直接删函数，不得 skip、不得 xfail、不得注释掉、不得改为第 5 条。
该分支（i==0: continue）覆盖缺口是 PM 明确的已知缺口，责任在 PM，你不用补。

【删后预期】
- 测试函数 4 个（3 合成 + 1 参数化真票），case 7 个
- pytest 7 passed，零 skip 零 xfail
- 变异测试 2 failed / 2 passed / 3 deselected

【硬边界（碰一条即打回）】
- 禁止重建 data/slde241/slde241_backfill.py
- 禁止 skip / xfail 掩盖
- 禁止把「窗口前事件必须参与」改成「允许写 1.0」
- 禁止修改 scripts/dsde200_backfill_adjfactor_routeA.py（只许改 tests/ 与交付件）
- 禁止删真票回放
- 禁止动其他测试文件 / data/ / registry / 生产库
- 禁止 git add/commit/push

【交付物】
1. 修改后的 tests/test_slde241_adj_baseline.py
2. 流转/交付-DS-DEV-025-测试资产迁移返工-开发.md（精确到分钟）
   - 写清删了哪个函数、为什么（引用 §三）
   - 改后 pytest -v 完整输出（应 7 passed）
   - 改后变异测试输出（应 2 failed / 2 passed / 3 deselected）
   - 事实/推断/未知分层
3. 交付件文末必须加注：data/slde241/ 取证永久缺失，不得再被任何单引用为证据来源

【验收】
py_compile 通过；pytest 7 passed；函数 4 / case 7；变异 2 failed；
git diff 仅 tests/ 与交付件；test_event_before_first_date_skipped_no_broken_state 不存在。

【联动】交付后通知 PM 粗评，再签 R11 复核单。

*开发 · DS-DEV-025 · 按本提示词执行*
```

---

## 修订与轮次记录

| 轮次 | 时间 | 事件 |
|---|---|---|
| 原单 | 2026-11-28 PM-686 | 立 DS-DEV-016（**错号**，未查重） |
| 修订 | 2026-11-28 15:57 PM-688 | 按用户裁定改为「前 3 合成 + 第 4 条真票」，禁私补第 5 条 |
| 交付 | 2026-11-28 16:05 | 开发交付（8 passed，但保留了第 4 条 synthetic） |
| 粗评 | 2026-11-28 PM（DS-DEV-016 回合） | **打回**：违反 §二.5 + 撞号 + 锚点 PM 事实错误 |
| 换号返工 | 2026-11-28 17:33 PM-691 | 立 **DS-DEV-025**，仅 P-1 删 1 个函数；锚点裁定为 11-25 |

*PM · 2026-11-28 17:33 · PM-691 · DS-DEV-025 · 返工（1 项）*
