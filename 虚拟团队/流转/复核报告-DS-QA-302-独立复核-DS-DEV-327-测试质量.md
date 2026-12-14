# 复核报告 — DS-QA-302 · 独立复核 DS-DEV-327

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-327（O3 测试隔离 violations.jsonl 污染修复）｜ 对应复核单：`复核单-DS-QA-302-独立复核-DS-DEV-327-测试质量.md` ｜ 本报告 mtime：2026-12-14 14:52:58

---

## 一、功能与测试

| 项 | 结论 |
|---|---|
| 用例通过率 | 100%（26/26） |
| 全量测试 | 已跑：`test_done_guard.py` 12 OK、`tests.test_writeback` 11 OK、`tests.test_080_isolation_guard` 3 OK |
| 功能缺陷 | 无 |

**基线 worktree**：`/tmp/qa-wt/wt-302`（branch `kevin/ds-qa-302`，commit `8b63280`）
**patch**：`虚拟团队/流转/DS-DEV-327.patch`（MD5 `3d93c37013eb46b236b0831fa7f04e36`，已验证）

---

## 二、独立实证（≥6 项，附真实命令 + 输出）

### 实证 1 · patch apply --check + apply + 文件清单

```
git apply --check 流转/DS-DEV-327.patch   rc=0
git apply        流转/DS-DEV-327.patch   rc=0
git status --short
 M orchestrator/v1/test_done_guard.py
 M orchestrator/v1/tests/test_writeback.py
```

改动：`test_done_guard.py`（5+/2−），`tests/test_writeback.py`（18+/6−），共 2 文件。与复核单 §一 一致。

### 实证 2 · 真实 violations.jsonl 跑测试前后 sha256 完全一致

```
# 裸基线 8b63280 worktree 与主仓同一文件：
sha256sum orchestrator/v1/state/violations.jsonl
  → be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e（跑前）

# 跑完 test_done_guard(12) + tests.test_writeback(11) + tests.test_080_isolation_guard(3) 后：
sha256sum orchestrator/v1/state/violations.jsonl
  → be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e（跑后）

VIOLATIONS ZERO WRITE: identical
```

我亲手算，非采信交付件数值。真实 `state/violations.jsonl` 在三套测试前后 byte-identical，
沙箱内违规行落入 `self.tmp/state/violations.jsonl`，不触真实文件。

### 实证 3 · 三套测试独立复跑

```
python3 test_done_guard.py
Ran 12 tests in 0.061s
OK

python3 -m unittest -v tests.test_writeback
Ran 11 tests in 0.895s
OK

python3 -m unittest -v tests.test_080_isolation_guard
Ran 3 tests in 0.039s
OK
```

26 OK 合计。test_done_guard 12 例（TestDoneWriteBan 继承 SandboxCase 后含 6 例安全拒绝，
不污染真实 violations）；test_writeback 11 例（含新增 mock.patch.object V1_ROOT 隔离）；
test_080_isolation_guard 3 例。

### 实证 4 · 沙箱违规行落位指认

`test_writeback` 新增用例通过 `mock.patch.object(safeio, "V1_ROOT", self.tmp)` 将 `V1_ROOT`
重定向到 `tempfile.TemporaryDirectory()` 沙箱，safeio 的 `_append_violation()` 将违规行
append 到 `self.tmp/state/violations.jsonl`（沙箱内），而非真实 `orchestrator/v1/state/violations.jsonl`。
test_done_guard 中 `TestDoneWriteBan` 改为继承 `SandboxCase`，setUp 建立 sandbox 根 + 权威三件套
镜像，拒绝路径触发 safeio 机械拒绝后违规行落在沙箱 `state/violations.jsonl`，真实文件零写入。

### 实证 5 · 核心五文件 + orchestrator.py 零 diff 独立核查

```
git diff 8b63280 -- writeback.py test_state_map.py orchestrator.py \
    orchestrator/v1/writeback.py orchestrator/v1/orchestrator.py
(empty)
git diff 8b63280 --stat
 test_done_guard.py    |  5 +---
 tests/test_writeback.py | 18 ++++++++++++----
 2 files changed, 17 insertions(+), 6 deletions(-)
```

patch 327 仅改 2 个测试文件，`writeback.py`、`test_state_map.py`、`orchestrator.py` 零改动。

### 实证 6 · 历史污染零清理

本单任务 = **仅测试侧隔离改动**，不触碰 `state/violations.jsonl` 既有内容、不清理历史违规行。
实证 2 中真实 violations.jsonl sha256 前后一致（`be31ee82...`）即证明无清理发生。

### 实证 7 · CAVEAT 复核：基线既有 `test_state_map` 失败

**裸基线 `8b63280`（未打任何 patch，`/tmp/qa-wt/baseline326`）**：
```
python3 -m unittest -v test_state_map.TestSafeWriteGuard
test_authority_files_forbidden (test_state_map.TestSafeWriteGuard.test_authority_files_forbidden) ... FAIL
AssertionError: SafeWriteError not raised
```

**在 327-patched 的 wt-302 中同一命令**：FAIL 相同（AssertionError）。
→ 该失败在裸基线 `8b63280` 已存在，非 DS-DEV-327 引入，归属 DS-DEV-328 §0（safeio 白名单
内容校验加固），**不属 DS-DEV-327 缺陷**。

---

## 三、红线复核（R1–R12 + R11.1 打勾）

| 红线 | 结论 |
|---|---|
| R1（数据真实） | ✅ 测试隔离，不涉数据填充 |
| R2（核心只读） | ✅ `writeback.py` / `test_state_map.py` / `orchestrator.py` 零改动 |
| R4 | N/A |
| R11（独立复核） | ✅ |
| R11.1（首屏三要素） | ✅ |
| C1 | ✅ |
| C2 | N/A |
| C3（台账留痕） | ✅ |

---

## 四、缺陷与风险

- 无缺陷。
- CAVEAT 1（已知，归 DS-DEV-328 §0）：基线 `8b63280` 上 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 失败（`SafeWriteError not raised`），非本单引入，已由 DS-DEV-328 修复（见 DS-QA-303 复核报告）。

---

## 五、遗留与待跟进

- 无（本单范围内）。

---

## 六、结论

**PASS_WITH_CAVEAT**

| 项 | 值 |
|---|---|
| 用例通过率 | 100%（26/26） |
| 全量测试 | 已跑（test_done_guard 12 OK + tests.test_writeback 11 OK + tests.test_080_isolation_guard 3 OK） |
| 功能缺陷 | 无 |
| 红线违规 | 无 |
| 实盘写入 | 无（真实 violations.jsonl sha256 前后一致） |
| CAVEAT | 基线 `test_state_map` 既有失败（`SafeWriteError not raised`），归属 DS-DEV-328 §0，非本单缺陷 |

---

## 七、R11.1 独立核验（三读一核）

1. 索引行 DS-QA-302：`虚拟团队/流转/00-任务闭环索引.md` 系统线表「已派发」
2. 台账回合：PM-1370（派单时点 2026-12-14）
3. 交付件 mtime：`流转/交付-DS-DEV-327-*` ≈ 13:57；`流转/DS-DEV-327.patch` ≈ 13:55
4. 三源一致：✅
