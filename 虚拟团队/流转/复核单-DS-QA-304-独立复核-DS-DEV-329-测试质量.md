# 派单：DS-QA-304 · 独立复核 DS-DEV-329（writeback.py `_atomic_write` 路由 `guard_write` 加固）

**派单方**：项目经理（PM）　**执行方**：测试/质量（QA）
**单号**：DS-QA-304（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（写路径守卫加固，涉及白名单权威文件内容校验；不改核心、不写实盘）
**上游**：DS-DEV-329（#654，PM-1376 派单；交付 PASS 2026-12-14 17:21:39）
**PM 粗评结论**：PASS（`流转/粗评-DS-DEV-329-writeback-atomic-write-guard-write-加固-PM.md`，PM 独立复跑，§三-A 五项 ☑、§三-B 反例实测通过）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-329-writeback-atomic-write-guard-write-加固-开发.md`（mtime 17:21:39）+ `流转/DS-DEV-329.patch`（4283 B / MD5 `0eb6aa8c965f354ee6aa61aa81ffb4df` / mtime 17:06:40）+ 取证件 `data/dsdev329/`
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**；自行在独立 worktree（基线 `125f7e3`）apply patch，独立复跑 E1–E8 + R1–R6，独立核查文件边界 MD5/patch 内容。
- **R11.1 独立性**：报告首屏三要素（复核单号 / 被复核单号 / 复核人角色）齐全；复核报告 mtime 晚于交付件 mtime；PM 粗评报告仅作线索，不采信其结论。
- **白名单任务**：本单涉及索引/流水写路径，属白名单；QA 复核前须三读一核（索引 #654 / 台账 PM-1376 / 交付件 mtime）。

---

## 二、改动实质（供复核定位，非采信依据）

DS-DEV-328 在 `safeio.py` 新增 `guard_write()` 内容校验（文件名 + 操作 + 内容变换三重校验），但 `writeback.py:_atomic_write` 写索引/流水时只调本地 `_guard(path)`，使白名单校验对 writeback 路径形同虚设。

本单改动：
```diff
-def _violation(target: Path, reason: str) -> None:        # 删：拒绝留痕（已无调用）
-def _guard(target: Path) -> None:                         # 删：DONE_*/台账守卫
 def _atomic_write(path: Path, content: str) -> None:
-    _guard(path)
+    safeio.guard_write(str(path), op="write", content=content)
```
`guard_write` 继承 `_guard` 两项拦截（`DONE_*`→`safeio.py:137`、台账→`FORBIDDEN_PATHS`），SL 拒绝由 `writeback_close` 自身保留（`_SL_TID.match(tid)`）。调用方 `orchestrator.py:755` 基线已捕获 `safeio.SafeWriteError`（属 `80df087` / PM-1358 / DS-DEV-320，非本次新增）。

**预期改动文件**：`orchestrator/v1/writeback.py`、`orchestrator/v1/tests/test_writeback.py`。`state/violations.jsonl` 的 +5 行是运行时记录，**不得入库**。

---

## 三、PM 粗评已识别的两项偏差（QA 须独立复核，不得默认）

### 偏差 1：派单 §六 预期"不改 `_guard`"，开发实际删除 `_guard`/`_violation`

PM 核实结论为"删除安全"，但 QA 须独立确认：
- `guard_write` 对 `DONE_*` 的拦截语义与 `_guard` 是否完全覆盖（`_guard` 抛 `WriteBackError`，`guard_write` 抛 `SafeWriteError`——异常类型不同；须确认 `orchestrator.py:755` 的捕获子句同时覆盖两者，且无其他调用方只捕获 `WriteBackError`）。
- `writeback_close` 的 SL 拒绝是否确实保留（`_SL_TID` 匹配 + `WriteBackError`），未随 `_guard` 一起被删除。

### 偏差 2：`test_r3_ledger_target_rejected` 断言退化
```diff
-        with self.assertRaises(writeback.WriteBackError):
+        from safeio import SafeWriteError
+        with self.assertRaises(SafeWriteError):
```
QA 须确认：原断言的三层语义（①抛异常 ②台账零改动 ③违规留痕含"台账"）中，②③ 保留、①的异常类型改为 `SafeWriteError`。这是否构成覆盖退化——`writeback_close` 自身仍抛 `WriteBackError`，该语义由谁覆盖？QA 给出独立判定。

---

## 四、PM 独立复跑发现的基线问题（QA 须区分，不得归为本单）

`SignCloseIntegration` 两个集成测试（`test_sign_close_end_to_end` 及同组）在**基线与 worktree 均报错**：
```
AttributeError: <module 'orchestrator' (namespace) from ['/home/super/.../orchestrator']> does not have the attribute 'V1_ROOT'
```
这是 worktree 命名空间解析的基线固有缺陷，**非本次改动引入**。QA 复跑时若遇到，应单独注明"基线固有，与本单无关"，不得因此判本单失败，也不得误报为新增失败。

---

## 五、复核门槛

### 正向（全☑）

| # | 判据 | 否决项 |
|---|---|---|
| 1 | `_atomic_write` 路由 `guard_write`，`_guard`/`_violation` 无残余引用 | ❌ 必须 grep 确认零引用 |
| 2 | 索引行改写（`writeback:148`）与流水追加（`writeback:158`）均经 `guard_write` 内容校验 | ❌ 必须实测 |
| 3 | 幂等：重复写同一内容 sha256 不变；`guard_write` fail-closed 不放行非法内容 | ❌ 必须实测 |
| 4 | 边界不破：`DONE_*` / 台账 / 策略线索引行仍被拒 | ❌ 必须逐条实测 |
| 5 | 真实 `state/violations.jsonl` sha256 前后一致（基线 `be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`） | ❌ 必须实测 |
| 6 | 核心五文件零 diff（`safeio.py`/`wakeup.py`/`fs_queue.py`/`state_machine.yaml`/`proto/`） | — |
| 7 | 平台 grep 零命中（无平台专名/绝对路径/subprocess） | — |

### 反例（≥3 项须实测）

| # | 反例 | 预期 |
|---|---|---|
| B1 | 索引行状态格值非受控六词（如「已闭环」） | `guard_write` 拒、`_atomic_write` raise |
| B2 | 流水追加列数非 5 | `guard_write` 拒 |
| B3 | `_atomic_write` 传入 `DONE_*` 路径 | `guard_write` 拒（`safeio.py:137`） |
| B4 | `_atomic_write` 传入台账路径 | `FORBIDDEN_PATHS` 拒 |

### 自举风险（QA 追加核实项）

`guard_write` 写 `state/violations.jsonl` 时，`violations.jsonl` 既不在黑名单也不在白名单——确认不会因自身白名单拒绝而递归死锁（`_violations_log()` 直接 `Path.open`，不调 `guard_write`）。

---

## 六、执行约束

1. 复核前在独立 worktree（基线 `125f7e3`）apply patch，`git apply --check` rc=0 后再 apply
2. `data/` 永不进 git；取证件放 `data/dsdev329/`（含 E1–E8 日志、MD5 清单）
3. 复核报告写 `虚拟团队/流转/复核报告-DS-QA-304-独立复核-DS-DEV-329-测试质量.md`，首屏必填「产出会话：测试/质量」
4. 复核报告 mtime 须晚于交付件 mtime（17:21:39）
5. 复核通过/不通过均须写回执 `虚拟团队/流转/DONE_DS-QA-304.md`
6. 发现越界（QA 改了代码/数据/交付原文）立即停止并报 PM

---

## 七、证据清单（交付件自证，QA 须独立复跑）

| E 项 | 判据 | 输出摘要 | 产物路径 | MD5 |
|---|---|---|---|---|
| E1 | writeback+safeio+done_guard+statemap 全 OK | Ran 40 OK | `data/dsdev329/E1_through_E8.log` | d418d45ea3bb56999d8515fae7a993c8 |
| E2 | fail-closed：台账/越界路径/无 content | `SafeWriteError: ⛔ 越界写目标` | `data/dsdev329/E2_through_E4.log` | c7cd139bbddee196970f731b5710144e |
| E3 | 原子写正常路径（V1_ROOT 内部，无 .tmp 残留） | `file exists=True` | `data/dsdev329/E2_through_E4.log` | — |
| E4 | writeback_close 幂等 | `.tmp files in dir: []` | `data/dsdev329/E2_through_E4.log` | — |
| E5 | 全量 50 tests OK | Ran 50 OK | `data/dsdev329/E5_full_suite.log` | ab14c54038f97f8c16cbc38d50a264a4 |
| E6 | 真实 violations sha256 前后一致 | `be31ee82…` | `data/dsdev329/E6_through_E8.log` | ef7a263e5a5677349f39fa8dd9e264a4 |
| E7 | 核心五文件零 diff | 逐文件"零 diff" | `data/dsdev329/E6_through_E8.log` | — |
| E8 | 平台 grep 零命中 | 命中数 0 | `data/dsdev329/E6_through_E8.log` | — |

> 注：MD5 值为交付件登记，QA 须独立重算核对，不得直接采信。

---

## 八、已知风险

1. **`SignCloseIntegration` 2 个集成测试基线固有 error**（`orchestrator.V1_ROOT` 命名空间属性缺失），见 §四。QA 须在报告中单独注明，不得归为本单。
2. **`guard_write` 性能**：writeback 低频（结案/派单节点），开销可忽略；但若 QA 实测到显著退化须报出。
3. **`violations.jsonl` 运行时记录**：patch 内不含此文件，worktree 中的 +5 行是 apply 后跑测试产生的，结案时不得入库。

---

## 九、收口

- 复核通过 → 写 `复核报告-DS-QA-304-独立复核-DS-DEV-329-测试质量.md` + 回执 `DONE_DS-QA-304.md` → PM 结案评审 → 索引 #654 待复核→复核通过→结案
- 复核不通过（含 CAVEAT）→ 报告中标明 CAVEAT 与挂账项 → PM 决定返修或带 CAVEAT 放行
- 结案编号预取：PM-1377（若复核通过，PM 结案评审取此号）

```
【单号】DS-QA-304
【索引】#654
【台账】PM-1376
【粗评】PM-1376（PASS，自查非独立复核）
```
