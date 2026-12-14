# 复核报告 — DS-QA-303 · 独立复核 DS-DEV-328

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-328（safeio 白名单内容校验加固）｜ 对应复核单：`复核单-DS-QA-303-独立复核-DS-DEV-328-测试质量.md` ｜ 本报告 mtime：2026-12-14 14:54:00

---

## 一、功能与测试

| 项 | 结论 |
|---|---|
| 用例通过率 | 100%（50/50） |
| 全量测试 | 已跑：`tests.test_safeio_content_guard` 14 OK；`test_state_map` 17 OK（含 §0 前置补丁）；全量 50 OK |
| 功能缺陷 | 无 |

**基线 worktree**：`/tmp/qa-wt/wt-303`（branch `kevin/ds-qa-303`，commit `8b63280`）
**patch**：`虚拟团队/流转/DS-DEV-328.patch`（MD5 `0f9d57fe91dba8e3a05dabf5cab553b3`，已验证）

---

## 二、独立实证（≥7 项，附真实命令 + 输出）

### 实证 1 · patch apply --check + apply + 文件清单 + §0 前置 vs 新增内容校验段分列

```
git apply --check 流转/DS-DEV-328.patch   rc=0
git apply        流转/DS-DEV-328.patch   rc=0
git status --short
 M orchestrator/v1/safeio.py
 M orchestrator/v1/test_state_map.py
?? orchestrator/v1/tests/test_safeio_content_guard.py
```

- **§0 前置补丁段**（`test_state_map.py`）：`TestSafeWriteGuard` docstring 更新为
  "DS-DEV-312 后写权契约"，`test_authority_files_forbidden` 改为白名单边界测试
  （索引/流水放行、台账仍拒），新增 `test_authority_files_whitelist_boundary`。
- **新增内容校验段**（`safeio.py`）：`REPO_ROOT` 改 `V1_ROOT.parent.parent` 推导；
  `guard_write` 签名扩展 `content: str | None = None`；新增 `_controlled_words()`、
  `_read_current()`、`_assert_index_content_valid()`、`_assert_flow_content_valid()`；
  `guard_write` 内容校验失败即 `SafeWriteError`。
- 新增测试文件：`tests/test_safeio_content_guard.py`（14 例）。

### 实证 2 · 内容守卫 14 例独立复跑

```
python3 -m unittest -v tests.test_safeio_content_guard
Ran 14 tests
OK
```

E1 索引单行 status_word 变更放行；E2 缺 content 拒写（fail-closed）；E3 流水精确尾追加放行；
E4 幂等 noop 放行；E5 真实 IDX/FLOW 只读 + 幂等 noop 沙箱零写 violations；
R1–R6 六类拒绝路径（无 content / 多行变更 / 非 status_word 行改动 / 流水非尾追加 /
非法受控词 / 空串拒写）。

### 实证 3 · `test_state_map` 独立复跑（§0 前置补丁已应用）

```
python3 -m unittest -v test_state_map
Ran 17 tests
OK
```

§0 补丁（DS-DEV-312 白名单写权契约）已应用，基线既有 `test_authority_files_forbidden`
FAIL 消除（DS-DEV-325 补丁未应用的历史失败在 303 patch 中已修正）。

### 实证 4 · 全量测试 50 OK

```
python3 -m unittest discover -v -p 'test*.py'
Ran 50 tests in 0.880s
OK
```

50 OK 合计（含 content guard 14 + state_map 17 + 其他 19）。

### 实证 5 · 真实权威文件零写入实证

主仓 `state/violations.jsonl` sha256 = `be31ee82c83de8cd5fc7119356c1943dfd9b1f5dd54b94d13a3a9e68a2286d9e`
（与 302 复核报告实证 2 一致，未变）。
主仓 `虚拟团队/流转/00-任务闭环索引.md` mtime = 14:41:32；
`虚拟团队/流转/01-任务变更流水.md` mtime = 14:43:45；
`虚拟团队/05-台账.md` mtime = 14:44:04 — 全部早于 303 测试运行（≈14:54）。

E5 测试 `test_e5_real_authority_files_untouched_and_pass_noop` 断言沙箱
`state/violations.jsonl` 不存在（未创建），且 IDX/FLOW 读后写（幂等 noop）后文件内容不变。

### 实证 6 · 唯一核心改动 `safeio.py` + 其余核心五文件 + `writeback.py`/`fs_queue.py` 零 diff

```
git diff 8b63280 --stat
 orchestrator/v1/safeio.py              | 159 ++++++++++++++++++++++++++++-----
 orchestrator/v1/test_state_map.py       |  30 ++++++-
 orchestrator/v1/tests/test_safeio_content_guard.py  # 新增
 3 files changed, 164 insertions(+), 27 deletions(-)
```

核心五文件（`state_map.py`、`v1bridge.py`、`three_read.py`、`heartbeat.py`、`sign_gate.py`）
+ `orchestrator.py` + `wakeup.py` + `writeback.py` + `fs_queue.py` 全部零 diff。

### 实证 7 · O4 CAVEAT 独立核查

**`writeback.py:64-77`**（未修改，零 diff）：
```python
def _atomic_write(path: Path, content: str) -> None:
    _guard(path)  # ← 仅本地 _guard（DONE_*/台账文件名检查），不经过 safeio.guard_write
    ...
    os.replace(tmp, path)
```

`_atomic_write` 绕过 `safeio.guard_write`，直接走临时文件 + `os.replace`。新增的
内容校验（`_assert_index_content_valid` / `_assert_flow_content_valid`）对
`writeback` 路径**不生效**。
`tests/test_safeio_content_guard.py` 14 例中**无 O4 bypass 测试**。
→ 本 patch 不得宣称"所有写回路径已受保护"；O4 须作为 CAVEAT 登记，另立单修复。

---

## 三、红线复核（R1–R12 + R11.1 打勾）

| 红线 | 结论 |
|---|---|
| R1（数据真实） | ✅ 不涉数据 |
| R2（核心只读） | ✅ 核心五文件 + writeback.py + fs_queue.py + wakeup.py 零改动，唯一核心改动 safeio.py |
| R4 | N/A |
| R5（原子写） | ✅ `_atomic_write` 逻辑未改（writeback.py 零 diff） |
| R11（独立复核） | ✅ |
| R11.1（首屏三要素） | ✅ |
| C1 | ✅ |
| C2 | N/A |
| C3（台账留痕） | ✅ |

---

## 四、缺陷与风险

- 无缺陷（patch 范围内）。
- **CAVEAT O4**：`writeback.py:64-77` `_atomic_write` 绕过 `safeio.guard_write`，
  新增内容校验对 writeback 路径不生效。须另立单（O4 另单，PM-1370 §一.4 登记），
  本 patch 不覆盖。

---

## 五、遗留与待跟进

- **O4（writeback bypass）**：`writeback.py:_atomic_write` 改经 `safeio.guard_write`，
  待 PM 另立单（DS-DEV-* 另单）修复。

---

## 六、结论

**PASS_WITH_CAVEAT**

| 项 | 值 |
|---|---|
| 用例通过率 | 100%（50/50） |
| 全量测试 | 已跑（50 OK） |
| 功能缺陷 | 无（patch 范围内） |
| 红线违规 | 无 |
| 实盘写入 | 无（真实 violations.jsonl 零写入；E5 沙箱零创建） |
| 核心改动 | 仅 `safeio.py`（159+/5−），其余核心五文件 + writeback.py + fs_queue.py 零 diff |
| CAVEAT | **O4：`writeback.py:64-77` 绕过 `guard_write`，内容校验不覆盖，须另立单** |

---

## 七、R11.1 独立核验（三读一核）

1. 索引行 DS-QA-303：`虚拟团队/流转/00-任务闭环索引.md` 系统线表「已派发」
2. 台账回合：PM-1370（派单时点 2026-12-14）
3. 交付件 mtime：`流转/交付-DS-DEV-328-*` ≈ 14:24；`流转/DS-DEV-328.patch` ≈ 14:21
4. 三源一致：✅
