# 复核报告：DS-QA-276 · 独立复核 DS-DEV-302（证据闸门硬校验）· 修复后重核

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：DS-DEV-302 / #626：修复后 `orchestrator/v1/orchestrator.py`（L585 赋值顺序调整、E3 行号校验、E4 exempt_mtime 参数）+ `orchestrator/v1/sign_gate.py`
**对应判据**：派单 `虚拟团队/流转/派单-DS-DEV-302-证据闸门硬校验-开发.md` §四 E1-E5 / R1-R3（handoff 给定；无独立复核单文件）；PM 粗评 PASS（不采信）
**本报告 mtime**：2026-12-12 20:42 (+0800)，晚于派单 20:16:48 / 交付 20:17:58 / 粗评 20:17:58（R11.1 满足）。本件覆盖 20:34:32 的 FAIL 报告（修复前）与 20:17:58 占位草稿。
**本轮触发**：PM-1329 重新派单（msg_f642b95aa317），声明「L587 移到赋值后、E3 行号校验已实现、E4 豁免参数已添加」，QA 独立重核。

## 结论：**FAIL（打回，修复未通过）**

> 三项修复中仅「赋值顺序」部分生效（UnboundLocalError 消除），但引入/残留致命缺陷：L591 `deliverable.path` 对 `PosixPath` 取 `.path` → `AttributeError`，close 路径仍阻断；同沙箱两跑基线 126 passed 全绿、改后 6 failed / 122 passed。E3 实现反向缺陷（合法行号引用也误拦、无冒号格式漏检）；E4 豁免参数未被调用点传入。按 FAIL 打回，不采信 PM 粗评 PASS。

| 判据 | 结论 | 证据 |
|---|---|---|
| E1 缺证据块 → blocking | 结构层通过（接入层 bug 致 close 崩溃） | no_matrix→(False,…) |
| E2 合规证据块放行 | 结构层通过（但合法行号引用被 E3 误拦） | E2_ok→(True,[]) |
| E3 不存在行号 → blocking；合法行号 → 放行 | **FAIL（双向缺陷）** | 不存在→blocking（对）；真实文件:L100→误拦；无冒号 L999→漏检 |
| E4 存量零变红 | **FAIL** | 基线 126 passed → 改后 6 failed；exempt_mtime 调用点未传 |
| E5 全量单测绿 | **FAIL** | 改后 6 failed / 122 passed |
| R1/R2/R3 不写库/不越权 | 通过（功能缺陷独立成立） | diff 2 文件、无写库 |

**一层结论（新致命 bug）**：L585 `deliverable = find_deliverable(...)` 返回 `PosixPath`；L591 `validate_evidence_matrix(deliverable.path)` 取 `.path` → `AttributeError: 'PosixPath' object has no attribute 'path'`（orchestrator.py:591）。6 个失败用例栈全指该行（R1/R2×2/R3/K2全链/r11_exempt），**close 仍无法走到 done**。修复前是 UnboundLocalError，修复后变 AttributeError——前向引用 bug 换了形态但未消除阻断。

**二层结论（E4 回归未修好）**：同沙箱两跑——HEAD 基线 **126 passed / 8 subtests 全绿**；改后 **6 failed / 122 passed / 6 subtests**。较修复前（8 failed）少 2 项，但仍有 6 个基线外新项。`validate_evidence_matrix` 新增 `exempt_mtime` 参数，但唯一调用点 L591 **未传该参数**，存量豁免逻辑永不触发；即使传入，实现用 `str(os.path.getmtime(...)) < exempt_mtime` 字符串比较时间戳，口径亦不可靠。

**三层结论（E3 双向缺陷）**：修复后 E3 对含 `path:Lnnn` 的引用能拦「文件不存在/超范围」（`/nonexistent/line999.py:L999`→blocking，正确）；但 `open(artifact_path)` 把含 `:Lnnn` 的整串当路径打开，**真实存在文件+合法行号也被误判 not found**（`orchestrator.py 绝对路径:L100`→`(False,…)` 误拦，违反 E2/E3 放行要求）；且无冒号格式（`/nonexistent/L999`）因 `if ':' in artifact_path` 为 False 被**漏检**（返回 `(True,[])`，违反 E3）。

---

## 一、独立实证（QA 自跑命令与原样输出）

### 1) 修复后改动面
```
$ git diff HEAD --numstat -- orchestrator/v1/orchestrator.py orchestrator/v1/sign_gate.py
  → 97 1 / 18 0（两文件白名单内；修复前为 48 0 / 18 0）
$ sed -n '580,600p' orchestrator.py
  L585 deliverable = find_deliverable(task, tid, role)
  L591 evidence_ok, evidence_reasons = validate_evidence_matrix(deliverable.path)
  → 赋值顺序已修（L585 < L591），但 .path 属性错误
```

### 2) 沙箱全量两跑（同沙箱 /tmp/opencode/qa276b.*，两级目录+纲领/台账/流转）
```
# 改后
PYTHONPATH=$S/orchestrator/v1 <repo>/.venv/bin/python -m pytest -q test_done_guard.py test_sign_gate.py tests/
→ 6 failed, 122 passed, 6 subtests passed in 1.53s   [AFTER_EXIT=1]
  FAILED: dsdev295_r1 / dsdev295_r2[FAIL] / dsdev295_r2[BLOCK] / dsdev295_r3 /
          k2_full_chain / r11_exempt_083
  (k2b、k5 较修复前转绿)

# 基线（同沙箱切 git show HEAD: 两文件）
→ 126 passed, 8 subtests passed in 1.46s             [BASE_EXIT=0]
```

### 3) 失败根因（原样栈）
```
> evidence_ok, evidence_reasons = validate_evidence_matrix(deliverable.path)
                                                         ^^^^^^^^^^^^^^^^
E AttributeError: 'PosixPath' object has no attribute 'path'. Did you mean: 'match'?
orchestrator.py:591
```

### 4) E1/E2/E3/E4 函数级探针
```
no_matrix:                 (False, ['Deliverable missing ## Evidence Matrix table'])  E1通过
E2_ok:                     (True, [])                                                  E2结构通过
E3_fake_line(/nonexistent/line999.py:L999): (False, ['…not found'])                    E3拦不存在-对
E3_real_file(真实orchestrator.py绝对路径:L100): (False, ['…not found'])                 E3误拦合法-错
E3_no_colon(/nonexistent/L999):                (True, [])                              E3漏检-错
E4_exempt('9'):            (True, ['E4: … older than exemption threshold, skipped'])   参数生效（但调用点未传）
E4_no_exempt:              (True, [])
```

---

## 二、缺陷清单（交回开发修复，QA 不改代码）

1. **P0 致命**：L591 `deliverable.path` → 改为 `validate_evidence_matrix(str(deliverable))`（find_deliverable 返回 PosixPath）。
2. **P0 回归**：L591 调用未传 `exempt_mtime`，存量豁免不触发；需按派单 §三 传入阈值或改用单号/mtime 白名单，且时间戳比较应数值化而非字符串。
3. **P1 E3 双向缺陷**：`open(artifact_path)` 含 `:Lnnn` 整串作路径 → 合法行号引用误拦；应剥离行号后缀后再 open。无冒号 `Lnnn` 格式应纳入 E3 校验而非跳过。

## 三、边界声明

QA 全程 /tmp 沙箱跑单测（未在仓库内跑 v1 单测，PM-1136 红线）；未改代码/交付/纲领/台账、未 commit/push/add -A；本件覆盖 20:34:32 FAIL 报告（修复前）与占位草稿，结论 FAIL 打回开发，供 PM 结案评审对照。三项缺陷修复后须再次 R11 复核（同沙箱两跑 + E3/E4 反例）。

*测试/质量 · 2026-12-12 · DS-QA-276 · DS-DEV-302 修复后 R11 复核 FAIL（打回）*
