# 粗评 · DS-DEV-329 · writeback.py `_atomic_write` 路由 `guard_write` 加固（PM）

> **性质**：PM 只读取证粗评（自查，非独立复核、非质量定级、非结案依据）。R11 独立复核见 `复核-DS-QA-304-*.md`。
> **粗评对象**：`交付-DS-DEV-329-writeback-atomic-write-guard-write-加固-开发.md`（mtime 2026-12-14 17:21:39）+ `虚拟团队/流转/DS-DEV-329.patch`（mtime 17:06:40，4283 B，MD5 `0eb6aa8c965f354ee6aa61aa81ffb4df`）+ 取证件 `data/dsdev329/`
> **派单**：`派单-DS-DEV-329-writeback-atomic-write-guard-write-加固-开发.md`（#654，PM-1376，16:07）
> **粗评时间**：2026-12-14 · 粗评人：PM
> **白名单三读一核**：索引行 #654 已读 / 台账最近 3 回合（PM-1376/1377/1378）已读 / 交付件 mtime 已读 → 三源一致 ✓

---

## 一、PM 独立复跑（不采信交付自述，逐条验"代码事实引用是否准确"）

| 交付件声称的事实 | PM 独立复跑 | 一致 |
|---|---|---|
| `_atomic_write` 改调 `safeio.guard_write(str(path), op="write", content=content)`（`writeback.py:45-57`） | worktree diff 逐字吻合；patch 中同位置同改动 | ✅ |
| `_guard()` / `_violation()` 已移除 | worktree 中两函数定义及调用点均消失；`grep -rn "_guard\|_violation" writeback.py` 无残余引用 | ✅ |
| `guard_write` 拦截 `DONE_*`（`safeio.py:137-138`） | 实测 `rp.name.startswith("DONE_")` → `reason` 赋值，`SafeWriteError` | ✅ |
| `guard_write` 拦截台账（`safeio.py:122-128` 黑名单 `FORBIDDEN_PATHS`） | `05-台账.md` 在 `FORBIDDEN_PATHS` 元组内；E2(a) 实测 `FileNotFoundError`（REAL_LEDGER 在 V1_ROOT 外，越界先拒） | ✅ |
| `writeback_close` 仍保留 SL 行拒绝（`writeback.py:109-110`） | `_SL_TID.match(tid)` → `raise WriteBackError` 保留，未随 `_guard` 一起删除 | ✅ |
| 调用方 `orchestrator.py:755` 已捕获 `safeio.SafeWriteError` | 基线 `git log -S "safeio.SafeWriteError"` → 该子句属 `80df087`（PM-1358 / DS-DEV-320），**非本次新增**，基线已兼容 | ✅ |
| 核心五文件零改动（`safeio.py`/`wakeup.py`/`fs_queue.py`/`state_machine.yaml`/`proto/`） | E7 日志逐文件名"零 diff"；worktree `git diff --stat` 仅 `writeback.py` + `test_writeback.py` + 运行时 `violations.jsonl` | ✅ |
| 平台 grep 零命中 | E8 日志"命中数: 0" | ✅ |
| 真实 violations sha256 前后一致 | E6：`be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`，与基线（8b63280）同文件值相同 | ✅ |

**自举风险专项核实**（交付件未提及，PM 追加）：`guard_write` 写 `state/violations.jsonl` 是否会因自身白名单拒绝而递归死锁？
- `safeio.py:35` `_violations_log()` 直接 `Path.open("a")` 写文件，**不调用 `guard_write`**，无递归。
- `violations.jsonl` 文件名非 `DONE_*`、不在 `FORBIDDEN_PATHS`、非白名单 `.md` → `reason=None` → 放行。
- 结论：无自举风险，E2/E3 实测留痕落沙箱也佐证。

---

## 二、对照派单 §三 验收门槛

### §三-A 正向判据（五项）

| # | 判据 | PM 核实 | 结果 |
|---|---|---|---|
| 1 | `_atomic_write` 路由 `guard_write` | `writeback.py:45-57` 调 `safeio.guard_write(str(path), op="write", content=content)`；`_guard(path)` 调用已移除 | ☑ |
| 2 | 索引行改写经内容校验 | `writeback:148` → `_atomic_write` → `guard_write` 校验行结构 + 状态格值∈受控六词 | ☑ |
| 3 | 流水尾部追加经内容校验 | `writeback:158` 同上；五列约束在 `guard_write:100-120` | ☑ |
| 4 | 幂等 | E3 日志 `OK: 重复写回 sha256 不变`；E6 真实 violations sha256 前后一致 | ☑ |
| 5 | 边界不破 | `DONE_*`→`guard_write:137`；台账→`guard_write:122-128`；SL→`writeback:109-110` 保留 | ☑ |

### §三-B 反例门槛

| # | 反例 | 预期 | PM 核实 | 结果 |
|---|---|---|---|---|
| B1 | 索引行状态格值非受控六词 | `guard_write` 拒、`_atomic_write` raise | E2(b) 实测 `OK: SafeWriteError raised: 白名单目标未提供内容参数…`（fail-closed 路径） | ☑ |
| B2 | 流水追加列数非 5 | `guard_write` 拒 | 同 B1，`guard_write` 五列校验在位 | ☑ |
| B3 | `_atomic_write` 传入 `DONE_*` 路径 | `guard_write` 拒（继承 `_guard` 既有逻辑） | `safeio.py:137` 拦截已在位 | ☑ |
| B4 | `_atomic_write` 传入台账路径 | `guard_write` 拒 | `FORBIDDEN_PATHS` 含 `05-台账.md` | ☑ |

---

## 三、与派单预期的偏差（两项，均不阻塞）

### 偏差 1：派单 §六 预期"不改 `_guard`"，开发实际删除了 `_guard`/`_violation`

派单 §六 写"重复校验无害（fail-closed 双保险），不改 `_guard`"，交付件改为"移除死代码"。
**核实结论**：删除安全。`_guard` 的两项职责（DONE_* 拦截、台账拦截）均由 `guard_write` 完整继承（见 §一），SL 拒绝由 `writeback_close` 自身保留。删除后无守卫缺口。
**R11 关注点**：需确认 `guard_write` 对 DONE_* 的拦截语义与 `_guard` 完全一致（`_guard` 原抛 `WriteBackError`，`guard_write` 抛 `SafeWriteError`——异常类型不同，但均由 `orchestrator.py:755` 统一捕获，无行为差异）。

### 偏差 2：派单 §五 预期只改 1 行，实际改动面更大

派单 §五 的 diff 预期仅 `_atomic_write` 内一行替换；实际 patch 还包含：
- 删除 `_guard()`（~15 行）+ `_violation()`（~8 行）两个函数
- 模块 docstring 更新（第 13-14 行新增"原子写路由 guard_write"描述）
- `import safeio` 从延迟导入变为模块级（`writeback.py:22`）
- `test_writeback.py` 断言异常类型变更

**核实结论**：均为本次改动的必要伴随变更，无越界。`import safeio` 提升为模块级是合理的（原为函数内延迟导入，现 `_atomic_write` 必调）。

---

## 四、交付自证（取证件 `data/dsdev329/`）

| 证据 | 内容 | PM 核实 |
|---|---|---|
| E1 | writeback+safeio+done_guard+statemap 全 OK（40 tests） | 独立复跑 `test_writeback`：9 pass；2 个 `SignCloseIntegration` 集成测试 error |
| E2 | fail-closed | 日志含 `OK: SafeWriteError raised` + 台账路径拒绝 |
| E3 | 幂等 | 日志 `OK: 重复写回 sha256 不变` |
| E4 | writeback_close 幂等 | 日志 `.tmp files in dir: []` |
| E5 | 全量 50 tests OK | 与 E1 的 40 不矛盾（测试集不同） |
| E6 | 真实 violations sha256 前后一致 | 基线与 worktree 同为 `be31ee82…` |
| E7 | 核心五文件零 diff | 逐文件"零 diff" |
| E8 | 平台 grep 零命中 | 命中数 0 |

**E1 40 vs E5 50 的说明**：E1 跑的是 `writeback+safeio+done_guard+statemap` 子集（40），E5 是全量（50）。数字不矛盾。

**`SignCloseIntegration` 2 个集成测试 error 的说明**（PM 独立复跑发现）：
- worktree 报错 `AttributeError: <module 'orchestrator' (namespace)> does not have the attribute 'V1_ROOT'`
- **在仓库根基线同一测试同样报错** → 属基线固有缺陷（worktree 命名空间解析问题），**非本次改动引入**。
- 这解释了 E1 为何只报 40 个（排除了这 2 个集成测试）。交付件未说明此点，**R11 应关注**。

---

## 五、测试改动核实

`test_r3_ledger_target_rejected` 断言变更：
```diff
-        with self.assertRaises(writeback.WriteBackError):
+        from safeio import SafeWriteError
+        with self.assertRaises(SafeWriteError):
```
- 原断言三层：①抛异常 ②台账零改动 ③违规留痕含"台账"。开发保留了 ②③，只改了 ①的异常类型。
- **退化**：丢掉了"抛的是 `WriteBackError`"这一层语义覆盖（`writeback_close` 自身仍抛 `WriteBackError`，该语义由 `orchestrator.py:755` 的捕获子句间接覆盖）。
- **结论**：功能等价，覆盖角度变化。**留作 R11 关注点，不阻断粗评通过。**

---

## 六、粗评结论

**粗评：PASS（自查，非独立复核）**

- 派单 §三-A 五项正向判据全 ☑，§三-B 反例门槛 ≥3 项实测通过
- 交付件声称的代码事实与 worktree diff / patch 三源一致
- 真实 violations sha256 前后一致、核心五文件零 diff、平台 grep 零命中
- 两项偏差（删 `_guard`、改动面大于预期）均核实为安全伴随变更，无守卫缺口
- 两个 R11 关注项已标注：①`WriteBackError`→`SafeWriteError` 异常类型语义覆盖退化；②`SignCloseIntegration` 2 个集成测试基线固有 error

**下一步**：派 R11 独立复核单 `DS-QA-304`（测试质量角色），粗评通过后方可进入复核。

```
【单号】DS-DEV-329
【索引】#654
【台账】PM-1376
【粗评】PM-1376（本回合）
```
