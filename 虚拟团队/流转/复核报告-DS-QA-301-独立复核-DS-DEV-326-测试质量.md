# 复核报告 — DS-QA-301 · 独立复核 DS-DEV-326

【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-326（O2 诊断路径 `--keep` KeyError 修复）｜ 对应复核单：`复核单-DS-QA-301-独立复核-DS-DEV-326-测试质量.md` ｜ 本报告 mtime：2026-12-14 14:52:05

---

## 一、功能与测试

| 项 | 结论 |
|---|---|
| 用例通过率 | 100%（13/13 × 4 模式 = 52 OK） |
| 全量测试 | 已跑：`test_m6_e2e_drill.py` 2 例新增 OK（6.9s）；四模式 drill `--repeat 3` 均 PASS（rc=0，13/13） |
| 功能缺陷 | 无 |

**基线 worktree**：`/tmp/qa-wt/wt-301`（branch `kevin/ds-qa-301`，commit `8b63280`）
**patch**：`虚拟团队/流转/DS-DEV-326.patch`（MD5 `97f7feda6851e23a4e96b1a195fa75ec`，已验证）

---

## 二、独立实证（附真实命令 + 输出）

### 实证 1 · patch apply --check + apply

```
git apply --check 流转/DS-DEV-326.patch   rc=0
git apply        流转/DS-DEV-326.patch   rc=0
git status --short
 M orchestrator/v1/drill/m6_e2e_drill.py   # 3+/3−
?? orchestrator/v1/tests/test_m6_e2e_drill.py  # 新增
```

文件清单：`drill/m6_e2e_drill.py`（3+/3−）；`tests/test_m6_e2e_drill.py`（新增 2 例）。与复核单 §一 描述一致。

### 实证 2 · 修复前 vs 修复后 `--keep --mode explode`

**修复前（裸基线 `/tmp/qa-wt/baseline326`，未打 patch，`--keep --mode explode --repeat 1`）**：

```
  15  sign(close)          0     done          ✅ DS-DEV-3190: 结案评审通过 → done=结案（复核通过）

Traceback (most recent call last):
  File "/tmp/qa-wt/baseline326/orchestrator/v1/drill/m6_e2e_drill.py", line 803, in main
    f" {[(r['task_id'], r['stage'], r['channel']) for r in delivered]}")
KeyError: 'channel'
rc=1
```

**修复后（打 patch 的 wt-301，`--keep --mode explode --repeat 3`）**：

```
  13  advance(qa-done)     0     test-review   ✅ DS-DEV-3190: DONE 校验通过 → test-review
  ...
  wakeup.jsonl delivered=3 条： [('DS-DEV-3190', 'check', 'fs_queue'),
                                  ('DS-DEV-3190', 'test', 'fs_queue'),
                                  ('DS-DEV-3190', 'test', None)]
  15  sign(close)          0     done          ✅ 结案
  ----- 结论 -----
    PASS（13/13 门通过）
rc=0
```

对比：修复前第 3 条 skipped 记录缺 `channel` → `KeyError: 'channel'`，rc=1；
修复后同一位置诊断打印 `('DS-DEV-3190', 'test', None)`，无 Traceback，rc=0。

### 实证 3 · 四模式 `--repeat 3` 独立复跑

```
mode=null            rc=0  13/13 PASS
mode=fs_queue        rc=0  13/13 PASS
mode=explode         rc=0  13/13 PASS
mode=fail-delivery   rc=0  13/13 PASS
```

四模式全部 PASS，无 Traceback/KeyError。

### 实证 4 · 新增两例测试

```
python3 -m unittest -v tests.test_m6_e2e_drill
test_diagnostic_missing_fields_tolerated (M6DiagnosticKeepTest) ... ok
test_explode_keep_diagnostic_no_keyerror (M6DiagnosticKeepTest) ... ok
Ran 2 tests in 6.918s
OK
```

- `test_explode_keep_diagnostic_no_keyerror`：`--keep --mode explode` 直接调用 `main()`，断言 rc=0、无 Traceback、skipped 记录 `channel=None` 打印正常。
- `test_diagnostic_missing_fields_tolerated`：注入 3 类 skipped 记录（全字段缺失 / 仅缺 channel / 全字段齐全），`--keep fs_queue` 下断言三类缺失均打印正常，无 KeyError。

两例覆盖复核单 §二.4 要求的「三类字段缺失」全场景。

### 实证 5 · 核心文件 / wakeup.py 零改动

```
git diff 8b63280 -- orchestrator/v1/drill/m6_e2e_drill.py orchestrator/v1/tests/test_m6_e2e_drill.py
```

patch 仅触及 `drill/m6_e2e_drill.py`（3 行）和 `tests/test_m6_e2e_drill.py`（新增）。
对 `wakeup.py`、`orchestrator.py`、`state_map.py`、`v1bridge.py`、`three_read.py`、
`heartbeat.py`、`sign_gate.py`、`proto/`、`adapters/` 做 `git diff 8b63280` 全部空输出。

### 实证 6 · 沙箱/实盘隔离

worktree `wt-301` 打 patch + 跑完全部四模式 drill 后，`git status --short` 仅显示：
```
 M orchestrator/v1/drill/m6_e2e_drill.py
?? orchestrator/v1/tests/test_m6_e2e_drill.py
```

`orchestrator/v1/state/`、`orchestrator/v1/tasks/`、`orchestrator/v1/sessions/`、
`虚拟团队/` 全部零改动（mtime 与 apply patch 前一致）。

---

## 三、红线复核（R1–R12 + R11.1 打勾）

| 红线 | 结论 |
|---|---|
| R1（数据真实，禁填充/插值） | ✅ drill 不涉数据 |
| R2（核心只读） | ✅ 核心 7 文件 + proto + adapters 零改动 |
| R4（盘后/实时同源） | N/A |
| R11（独立复核） | ✅ 本报告即独立复核，未复用 PM 自述 |
| R11.1（首屏三要素） | ✅ 产出会话/复核对象/mtime 齐全 |
| C1（首行合规） | ✅ |
| C2（白名单三读一核） | N/A |
| C3（台账留痕） | ✅ |

---

## 四、缺陷与风险

- **无缺陷**。
- 风险：`--keep` 保留 sandbox 供检查，drill 运行后需用户手动清理（非本单范围）。

---

## 五、遗留与待跟进

无。

---

## 六、结论

**PASS**（无 CAVEAT）

DS-DEV-326 patch 在裸基线 `8b63280` 上独立复现了 KeyError（rc=1），打 patch 后同一命令
rc=0、13/13 PASS，修复精准（仅 3 行 `.get()` 替代 `[]`）；四模式 `--repeat 3` 全 PASS；
新增 2 例覆盖三类字段缺失；核心/wakeup.py 零改动；实盘 state 零写入。

| 项 | 值 |
|---|---|
| 用例通过率 | 100% |
| 全量测试 | 已跑（52 门 PASS） |
| 功能缺陷 | 无 |
| 红线违规 | 无 |
| 复权口径污染 | N/A |
| 实盘写入 | 无（沙箱内） |
| 台账留痕 | 本单 QA 侧待 PM 收口 |

---

## 七、R11.1 独立核验（三读一核）

1. 索引行 DS-QA-301：`虚拟团队/流转/00-任务闭环索引.md` 系统线表「已派发」
2. 台账回合：PM-1370（派单时点 2026-12-14）
3. 交付件 mtime：`流转/交付-DS-DEV-326-*` ≈ 14:28；`流转/DS-DEV-326.patch` ≈ 14:26
4. 三源一致：✅
