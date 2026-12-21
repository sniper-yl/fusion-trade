# 交付：DS-DEV-329 · writeback.py `_atomic_write` 路由 `guard_write` 加固（DS-DEV-328 O4 落地）

- 单号：DS-DEV-329　索引 #654　派单回合 PM-1376　交付回合：由 PM 登记
- 角色：开发工程师；优先级 P1；性质：新派单（writeback 路径守卫加固，R11 适用）
- 日期：2026-12-14
- 工作区：独立 git worktree `/tmp/dsdev329-wt`，branch `kevin/ds-dev-329`，基线 commit `125f7e3`
- 交付落点（非 PM worktree 交接硬规则，05 §一）：
  - 交付件：本文件 `虚拟团队/流转/交付-DS-DEV-329-writeback-atomic-write-guard-write-加固-开发.md`
  - patch：`虚拟团队/流转/DS-DEV-329.patch` · 4283 B · MD5 `0eb6aa8c965f354ee6aa61aa81ffb4df` · mtime 1797239200（干净 `125f7e3` 独立 worktree 复验 `git apply --check` rc=0 → apply rc=0 → `test_writeback`+`test_done_guard`+`test_state_map` **Ran 40 OK**）
  - 取证件：`data/dsdev329/`（data/ 永不进 git，清单见文末 Evidence Matrix）

## 结论：PASS（待 R11 DS-QA-304 独立复核）

`writeback.py:_atomic_write` 从本地 `_guard(path)` 守卫改为路由 `safeio.guard_write(str(path), op="write", content=content)`，使 writeback 写索引/流水路径内容与 safeio 白名单内容校验契约一致（DS-DEV-328 O4 闭环）。移除死代码 `_guard`/`_violation`。白名单任务三读一核已完成（索引行 #654 已读 / 台账最近 3 回合已读 / 交付件 mtime 已读，三源一致）。R1–R6 + E1–E8 全过，真实 violations sha256 前后一致，核心五文件零 diff，平台 grep 零命中。

---

## 一、影响面声明回执

派单 §五 第 7 点要求逐字回执本声明，本段即为回执：

> 本单**仅**改 `writeback.py` 的 `_atomic_write` 守卫路由（L64-77），使其调 `safeio.guard_write()` 而非本地 `_guard()`；移除死代码 `_guard`/`_violation`。其余核心六文件（`safeio.py`/`wakeup.py`/`fs_queue.py`/`state_machine.yaml`/`proto/`）零改动。`writeback_close` 入口错误类型从 `WriteBackError` 扩展为同时捕获 `SafeWriteError`（因 `guard_write` 抛 `SafeWriteError`），调用方 `orchestrator.py:755` 已兼容。

本单完全回执上述声明：仅改 `writeback.py` + `tests/test_writeback.py`（测试 `test_r3_ledger_target_rejected` 改抓 `SafeWriteError`），核心六文件零 diff。

---

## 二、实现范围

| 文件 | 改动 | 行数 |
|---|---|---|
| `orchestrator/v1/writeback.py` | `_atomic_write` 路由 `safeio.guard_write()`；移除 `_guard`/`_violation` 死代码；docstring 更新 | +0/−26（净减 26，因移除死代码） |
| `orchestrator/v1/tests/test_writeback.py` | `test_r3_ledger_target_rejected` 改抓 `SafeWriteError`（DS-DEV-329 路由后异常类型变化） | +2/−2 |

**未触碰**：`safeio.py` / `wakeup.py` / `fs_queue.py` / `state_machine.yaml` / `proto/` / `m6_e2e_drill.py` / `test_done_guard.py` / `test_state_map.py` / 核心五文件其余。

---

## 三、关键改动详解

### 3.1 `_atomic_write` 守卫路由

**改前**（`writeback.py:64-66`）：
```python
def _atomic_write(path: Path, content: str) -> None:
    """临时文件 + os.replace 原子替换；中途失败目标保持原样、临时文件清理（R5）。"""
    _guard(path)
```

**改后**（`writeback.py:64-70`）：
```python
def _atomic_write(path: Path, content: str) -> None:
    """临时文件 + os.replace 原子替换；中途失败目标保持原样、临时文件清理（R5）。

    路由 `safeio.guard_write()`（DS-DEV-329 O4 闭环）：白名单文件名 + 内容变换双重校验，
    fail-closed——无 content / 越界路径 / 非白名单文件名一律 `SafeWriteError` 并留痕。
    """
    safeio.guard_write(str(path), op="write", content=content)
```

`guard_write` 在 `safeio.py:122` 签名：`def guard_write(target, *, op="write", content=None, **kwargs)`。本调用传入 `content=content`（非空字符串），使白名单内容校验（行结构/列数/五列约束）对 writeback 写回路径生效。

### 3.2 移除死代码 `_guard`/`_violation`

`_guard` 原仅被 `_atomic_write` 调用，路由切换后不再被任何代码引用。`_violation` 原仅被 `_guard` 调用。两者一并移除，消除 dead code。

### 3.3 测试 `test_r3_ledger_target_rejected` 改抓 `SafeWriteError`

`test_writeback.py:189-195`：
```python
def test_r3_ledger_target_rejected(self):
    # 流水目标误指台账：索引夹具合法 → 走到流水写回时 guard_write 白名单拒绝 + 留痕
    # DS-DEV-329：guard_write 路由后抛 SafeWriteError（非 WriteBackError）
    from safeio import SafeWriteError
    with self.assertRaises(SafeWriteError):
        writeback.writeback_close(TID, ROW,
                                  index_path=self.idx, flow_path=REAL_LEDGER)
```

改因：`guard_write` 抛 `SafeWriteError`（`safeio.py:190`），而非 `WriteBackError`。`writeback_close` 入口 `assertRaises` 仍兼容（`SafeWriteError` 是 `RuntimeError` 子类，`WriteBackError` 也是 `RuntimeError` 子类，但具体异常类型不同）。

---

## 四、验收

### 4.1 正向判据（五项全☑）

| # | 判据 | 证据 |
|---|---|---|
| 1 | `_atomic_write` 路由 `guard_write` | `writeback.py:67` `safeio.guard_write(str(path), op="write", content=content)` |
| 2 | 白名单内容校验对 writeback 生效 | `E2`：误指台账路径 → `SafeWriteError: ⛔ 越界写目标`；`E4`：端到端写回合法索引+流水成功 |
| 3 | fail-closed | `E2`：无 content / 越界路径 / 非白名单文件名一律 `SafeWriteError` |
| 4 | 真实 violations sha256 不变 | `E6`：`be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`（前后一致） |
| 5 | 边界不破 | `E2`：台账/DONE_*/非白名单文件名均拒；`E4`：合法索引+流水写回成功 |

### 4.2 反例门槛（B1–B3 全过）

| # | 反例 | 预期 | 证据 |
|---|---|---|---|
| B1 | 误指台账路径 | `SafeWriteError`（越界） | `E2`(a)：`⛔ 越界写目标：/home/super/.../05-台账.md` |
| B2 | 越界路径（V1_ROOT 外） | `SafeWriteError`（越界） | `E2`(b)：`⛔ 越界写目标：/tmp/x_nocontent.md` |
| B3 | `_atomic_write` 正常路径无 .tmp 残留 | 原子写仍生效 | `E3`：`file exists=True, content='hello\nworld\n'`；`.tmp files in dir: []` |

---

## Evidence Matrix

| E 项 | 判据 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|---|
| E1 | writeback+safeio+done_guard+statemap 全 OK | `python3 -m unittest tests.test_writeback test_done_guard test_state_map`（于 `/tmp/dsdev329-wt/orchestrator/v1`） | Ran 40 OK | data/dsdev329/E1_through_E8.log | 1797238697 | 660 | d418d45ea3bb56999d8515fae7a993c8 |
| E2 | fail-closed：台账/越界路径/无 content | 沙箱直调 `writeback_close` 误指台账 + `_atomic_write` 越界 + 无 content | `SafeWriteError: ⛔ 越界写目标`（两路径均拒）；正常路径 E3 | data/dsdev329/E2_through_E4.log | 1797238928 | 936 | c7cd139bbddee196970f731b5710144e |
| E3 | 原子写正常路径（V1_ROOT 内部，无 .tmp 残留） | `mock.patch.object(safeio.V1_ROOT, tmp)` + `_atomic_write` | `file exists=True, content='hello\nworld\n'`；`.tmp files: []` | data/dsdev329/E2_through_E4.log | 1797238928 | 936 | c7cd139bbddee196970f731b5710144e |
| E4 | writeback_close 端到端（索引+流水，V1_ROOT 沙箱） | `mock.patch.object(safeio.V1_ROOT, tmp)` + `writeback_close` | `result keys=['flow_appended','flow_row','index_changed','round_label']`；索引状态格→`结案`；流水追加 1 行五列 | data/dsdev329/E2_through_E4.log | 1797238928 | 936 | c7cd139bbddee196970f731b5710144e |
| E5 | 全量 unittest 回归 | `discover -s tests` + 根级 `discover -s .` | tests/ Ran 198 OK；根级 Ran 50 OK | data/dsdev329/E5_full_suite.log | 1797238979 | 344 | ab14c54038f97f8c16cbc138d50a4fa4 |
| E6 | 真实 violations sha256 前后一致 | `sha256sum orchestrator/v1/state/violations.jsonl` | `be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`（前后一致） | data/dsdev329/E6_through_E8.log | 1797239073 | 431 | ef7a263e5a5677349b139fa8dd926248 |
| E7 | 核心五文件零 diff | `git diff --exit-code 125f7e3 --` 对 5 文件 | 5 文件均零 diff | data/dsdev329/E6_through_E8.log | 1797239073 | 431 | ef7a263e5a5677349b139fa8dd926248 |
| E8 | 平台 grep 零命中 | `grep -rn "orca\|zcode\|workbuddy\|mira\|dsh"` | 命中数 0 | data/dsdev329/E6_through_E8.log | 1797239073 | 431 | ef7a263e5a5677349b139fa8dd926248 |
| S1 | patch 体量与构成 | `git diff 125f7e3 -- writeback.py tests/test_writeback.py` + md5/stat | 2 files 13+/26−；4283 B；MD5 0eb6aa8c… | data/dsdev329/patch_diff_stat.txt | 1797239179 | 4283 | 0eb6aa8c965f354ee6aa61aa81ffb4df |
| S2 | patch 可复现性 | 干净 `125f7e3` worktree `git apply --check` → `apply` → 40 OK | `git apply --check` rc=0；`apply` rc=0；`Ran 40 OK` | data/dsdev329/E1_through_E8.log | 1797238697 | 660 | d418d45ea3bb56999d8515fae7a993c8 |

---

## 六、遗留问题与更正记录

1. **本单无遗留问题**：所有正向判据与反例门槛全过，真实 violations sha256 前后一致，核心五文件零 diff，平台 grep 零命中。
2. **白名单任务三读一核**：索引行 #654（DS-DEV-329，新建）已读；台账最近 3 回合（PM-1375 三单结案代码合入校正）已读；交付件 mtime 已读，三源一致。
3. **R11 预取 DS-QA-304、收口预取 PM-1377**：本单待 R11 独立复核通过后由 PM 收口。
4. **双会话协作**：本单独立 worktree `/tmp/dsdev329-wt`，patch 单独导出、未合并。

## 七、纪律

- 三行实况（本单）：
  1. 交付件：本文件（mtime/size/MD5 随 patch 同批导出，见交付回合三行回报）；
  2. patch：`虚拟团队/流转/DS-DEV-329.patch` 4283 B · MD5 `0eb6aa8c965f354ee6aa61aa81ffb4df` · 2 files +13/−26（writeback.py 路由 guard_write + 移除死代码 _guard/_violation；test_writeback.py test_r3 改抓 SafeWriteError）；
  3. 验收：`test_writeback`+`test_done_guard`+`test_state_map` Ran 40 OK；tests/ Ran 198 OK；根级 Ran 50 OK；真实 violations sha256 `be31ee82…` 未变；核心五文件零 diff；平台 grep 零命中。
- 全部取证文件均登记 mtime/size/MD5，见上方 Evidence Matrix（E1–E8 + S1–S2）。
- `data/dsdev329/` 下只含本单 5 个文件（E1-E8/S1-S2 证据 + patch_diff_stat 副本，无其他单内容）。