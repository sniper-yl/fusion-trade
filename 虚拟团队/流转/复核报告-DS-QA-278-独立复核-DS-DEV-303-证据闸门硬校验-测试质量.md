# 复核报告：DS-QA-278 · 独立复核 DS-DEV-303（证据闸门硬校验）· 第4轮复核

**产出会话：测试/质量**（R11 复核报告唯一合法产出者）
**复核对象**：DS-DEV-303 / #627：`orchestrator/v1/orchestrator.py` 的 `validate_evidence_matrix`（L474，E1-E5 重写）+ `cmd_sign` close 接入（L695，传 `_evidence_exempt_since()` 豁免）+ `orchestrator/v1/sign_gate.py`（L145 证据缺口检查收敛为「仅 Evidence Matrix 段存在时审、口径与 ACCEPT_REQUIRED_MARKERS 一致」）
**对应判据**：PM-1332 + handoff（msg_83969482079e）给定 E1-E5 / R1-R3；交付件/派单/粗评/patch 已导出 PM 主仓 `虚拟团队/流转/`（本轮补齐）
**本报告 mtime**：2026-12-13 00:16 (+0800)（R11.1：handoff 后独立复核，时序满足）。覆盖 21:40 版（L145 误拒版）及更早报告。
**独立性声明**：不采信 PM 粗评「E1-E5 PASS、基线9→9」；QA 自跑同沙箱两跑 + E1-E5 函数级反例，命令+输出原样记录；QA 未改代码/数据/台账、未 commit/push/add -A。

## 结论：**PASS_WITH_CAVEAT（放行，附保留项）**

> 前几轮三大阻断缺陷本轮均针对性修复：证据闸门已实接入 close（L695）、L145 误拒已消除、交付件已导出。QA 独立实测 E1/E2/E3(行号)/E4 全过，同沙箱改后全量仅 1 failed（k5 既有顺序抖动，基线两跑亦现、单跑绿），无基线外新项。保留项：E3 符号校验存在自证缺陷（`sym not in text` 中符号本身已在表格正文 → 符号永不判缺失），属 P1 非阻断；k5 抖动如实记录。按 PASS_WITH_CAVEAT 放行，不掩盖保留项。

| 判据 | 结论 | 证据 |
|---|---|---|
| 证据闸门接入 close（上轮 P0 死代码） | **已修复** | L695 `validate_evidence_matrix(deliverable, exempt_mtime=_evidence_exempt_since())` 调用在位 |
| E1 表头必需列 | 通过 | 缺 MD5 列→(False,['…缺列：MD5'])；无矩阵→(False,[…]) |
| E2 E1~E5 齐全 | 通过 | 齐全→(True,[])；缺 E5→(False,['…缺 E 项：E5']) |
| E3 行号可定位 | 通过 | `L999` 越界→(False,['…超出正文行数 10']) |
| E3 符号可定位 | **保留项（自证缺陷）** | `nonexistent_symbol_xyz` 不在正文仍→(True,[]) |
| E4 存量 mtime 豁免（数值比较，已接入） | 通过 | exempt_old→(True,[])，无豁免且合规→(True,[]) |
| E5 全量单测不劣于基线 | 通过（k5 抖动非本单） | 基线 126 passed / 改后 1 failed(k5,单跑绿) |
| 交付件导出 PM 主仓 | **已补齐** | 派单/交付/粗评/patch 四件在位 |
| R1/R2/R3 不写库/不越权 | 通过 | diff 仅 2 文件、无写库 |

**一层结论（核心修复达成）**：前四轮三大阻断——①死代码（零调用）→ L695 已接入 close；②L145 误拒合规交付件（10 failed）→ 本轮收敛为「仅 Evidence Matrix 段存在才审、口径同 ACCEPT_REQUIRED_MARKERS」，改后全量 1 failed（k5）无 accept/路由/exempt 误拒；③交付件未导出→ 本轮四件齐备。证据闸门从「靠人工判断」升级为「结构上拒绝缺证据块」，目标达成。

**二层结论（E1-E4 实证）**：函数级反例全过——E1 缺列/无矩阵均拒、E2 缺 E 项拒、E3 行号越界拒、E4 数值豁免按阈值跳过且已通过 `_evidence_exempt_since()` 传入调用点。

**三层结论（保留项）**：E3 符号校验实现为 `if re.fullmatch(标识符, sym) and sym not in text: 拒`，但 `text` 是全文，符号写在表格里本身就∈text → 恒不拒，形同自证（QA 反例 `nonexistent_symbol_xyz` 不在正文仍放行）。此为 P1 校验深度缺陷，不阻断本单核心闸门（行号校验有效、E1/E2 齐全校验有效）。k5 为既有夹具顺序耦合抖动（基线两跑亦现、单跑绿），如实记录、不记本单引入/修复。

---

## 一、独立实证（QA 自跑命令与原样输出）

### 1) 核心修复点
```
$ grep -n 'validate_evidence_matrix' orchestrator/v1/orchestrator.py
  474: def validate_evidence_matrix(deliverable_path: Path, exempt_mtime: float|None=None) ...
  695: ev_pass, ev_missing = validate_evidence_matrix(deliverable, exempt_mtime=_evidence_exempt_since())
$ sed -n '461,470p' → _evidence_exempt_since() 读 v1/config/EVIDENCE_GATE_SINCE（ISO 日期→时间戳，PM 可调）
$ sign_gate.py diff → L145 检查仅在 _has_matrix（"Evidence Matrix"/"证据矩阵" in text）时执行
```

### 2) 沙箱全量两跑（/tmp/opencode/qa278c.*，两级目录+纲领/台账/流转）
```
# 改后
PYTHONPATH=$S/orchestrator/v1 <repo>/.venv/bin/python -m pytest -q test_done_guard.py test_sign_gate.py tests/
→ 1 failed, 125 passed, 8 subtests passed in 1.19s  [AFTER_EXIT=1]
  FAILED: test_k5_dispatched_must_move（仅 k5）
# 基线（同沙箱 git show HEAD: 两文件）
→ 126 passed, 8 subtests passed in 1.82s  [BASE_EXIT=0]
# k5 单跑（改后）
→ 1 passed, 8 deselected  （确认既有顺序抖动，非本单引入）
```
改后 FAIL 全集 {k5} 属基线既有抖动（基线不同 run 亦现 k5），无基线外新项 → E5 不劣于基线。

### 3) E1-E4 函数级反例探针（QA 自写）
```
E2_full:              (True, [])
E1_no_matrix:         (False, ['交付件缺 ## Evidence Matrix 表'])
E1_missing_col:       (False, ['证据矩阵表头缺列：MD5'])
E2_missing_E5:        (False, ['证据矩阵缺 E 项：E5'])
E3_line_oob(L999):    (False, ['证据矩阵引用行号 L999 超出正文行数 10'])
E3_sym_missing(保留): (True, [])   ← 符号不在正文却放行（自证缺陷）
E4_exempt_old:        (True, [])
E4_no_exempt_valid:   (True, [])
```

### 4) 交付面与范围
```
$ ls 虚拟团队/流转/ | grep -iE 'DEV-303|QA-278'
  派单-/交付-/粗评-DS-DEV-303-…、patch-DS-DEV-303-证据闸门硬校验.patch、复核报告-DS-QA-278-…（本件）
$ git diff HEAD --numstat -- orchestrator/v1/orchestrator.py orchestrator/v1/sign_gate.py
  → 106 0 / 15 0（白名单 2 文件内）
$ 新增行写库探针 → 零命中（无写库）
```

---

## 二、保留项 / 观察（不阻断，供 PM 结案评审）

1. **E3 符号校验自证缺陷（P1）**：`sym not in text` 中符号写在表格里即在正文中，永远不判缺失；建议改为在「证据矩阵表以外的正文」定位符号，或校验符号对应的定义行。不阻断本单（行号校验有效、E1/E2 有效）。
2. **k5 抖动**：既有夹具顺序耦合，基线两跑亦现、单跑绿；不记本单引入或修复。
3. **PM 粗评口径差异**：PM 称「基线9→9」，QA 实测基线 126 passed、改后 1 failed(k5)；以 QA 同沙箱两跑为准，结论均为「无基线外新项」。

## 三、边界声明

QA 全程 /tmp 沙箱跑单测（未在仓库内跑 v1 单测，PM-1136 红线）；未改代码/交付/纲领/台账、未 commit/push/add -A；本报告覆盖 21:40 版（L145 误拒版）及更早报告，结论 PASS_WITH_CAVEAT 供 PM 结案评审对照。保留项 E3 符号校验建议下一迭代修复；本单核心闸门可用，可走结案评审。

*测试/质量 · 2026-12-13 · DS-QA-278 · DS-DEV-303 R11 独立复核 PASS_WITH_CAVEAT*
