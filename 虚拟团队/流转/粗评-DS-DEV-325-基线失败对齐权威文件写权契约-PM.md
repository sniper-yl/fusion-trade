# 粗评：DS-DEV-325 · 基线失败对齐（权威文件写权契约：safeio 白名单 vs test_authority_files_forbidden）

- **产出角色**：项目经理（PM）
- **单号**：DS-DEV-325（索引 #650）
- **上游**：派单 `虚拟团队/流转/派单-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md`（PM-1363 派单）
- **交付件**：`虚拟团队/流转/交付-DS-DEV-325-基线失败对齐权威文件写权契约-开发.md` + `虚拟团队/流转/DS-DEV-325.patch`（2866 B · MD5 `ad728173ef5b90ddad8d673e008dd2fc`）+ 取证件 `data/dsdev325/`（含 run_r_counter.py 探针 + 5 件日志）
- **基线**：`3d2a99e`（PM-1361 DS-DEV-318 结案补记）
- **粗评时点**：2026-12-14（PM 亲跑，非采信开发自述）

## 一、受理检查（PM 亲跑，干净基线 worktree `/tmp/pm325-check` @ `3d2a99e`）

| 项 | 命令 | 结果 |
|---|---|---|
| patch 可套用 | `git worktree add --detach /tmp/pm325-check 3d2a99e` + `git apply --check` + `git apply` | **rc=0 套用成功** |
| patch MD5 | `md5sum DS-DEV-325.patch` | `ad728173ef5b90ddad8d673e008dd2fc`，与交付件声明一致 |
| patch 命中面 | `git apply --stat` | 恰 1 文件（`test_state_map.py`，+26/−4），与派单 §二 影响面一致 |
| test_state_map | `python3 -m unittest test_state_map` | **Ran 17 … OK**（修复前 16 用例 1 失败，基线既有失败已消除） |
| 回归套件 | `python3 -m unittest tests.test_adapters tests.test_writeback tests.test_min_loop_contract` | **OK** |
| DONE 守卫 | `python3 -m unittest test_done_guard` | **Ran 12 … OK** |
| 全量发现 | `python3 -m unittest discover -s . -t . -p "test_*.py"` | **Ran 50 … OK**（基线 49 用例含 1 失败，现 50 全绿，新增 1 条边界用例属预期增长） |
| 核心零改动 | `git diff` 核心六文件（state_map/v1bridge/three_read/heartbeat/sign_gate/safeio）+ `orchestrator.py` + `proto/` | **空（0 字节）**；`safeio.py` 一字未改 |
| 越权静态核 | patch 内不得含 commit/push、不得触核心六文件/台账/真实索引/真实流水 | **零命中** |

**受理检查结论：通过。** 交付件 + patch + 取证件三源齐全、patch 可套用、test_state_map 全绿、回归 + DONE 守卫 + 全量发现全绿、核心零改动（含 safeio.py）、零越权。

## 二、粗评定级：**PASS**

功能门槛 E1–E7 + 反例门槛 R1–R5 离线证据全过（PM 亲跑复核核心项）；交付件自评 PASS，PM 受理检查无阻断项，无新增 caveat。

### 逐项复核要点（PM 亲跑对照交付件 Evidence Matrix）

- **根因对齐（test_state_map.py `test_authority_files_forbidden`）**：DS-DEV-312 已把索引/流水加入 safeio 白名单（safeio.py:50-59），但测试仍按旧契约断言三文件一律拒写，致基线既有失败。交付件重写该用例：05-台账仍 `assertRaises(SafeWriteError)`，索引/流水改断言放行（`guard_write` 返回路径、不抛错）。**根因定位准确、测试与实现契约对齐**。
- **用途边界契约锁定（新增 `test_authority_whitelist_boundary`）**：锁定白名单成员边界（索引/流水放行、台账拒写），并对实现现状（仅按文件名放行、内容未校验）显式标注「实现待加固」，不静默放行越权写。**契约锁定与实现边界分离清晰，未越权改实现**。
- **反例门槛 R1–R5 全过**：R1 台账拒写 + violations 留痕；R2 `DONE_*` 拒写（代写禁令不变）；R3 内容校验「实现待加固」显式标注；R4 元验证（断言改回旧形态 → FAILED，证明新断言非恒真/恒假）；R5 仓库外绝对路径拒写。**反例证明断言具备校验力、非恒真**。
- **仅改测试不改实现**：`safeio.py` 一字未改，核心六文件 + proto + orchestrator.py 零改动。**范围严格限定在测试侧，符合派单 §五.3**。

### 范围外如实登记（非本单缺陷，不阻断）

- **白名单内容校验加固（另立单）**：`safeio.guard_write` 当前仅按文件名放行索引/流水，未校验写入内容是否确为 status_word/flow_water 更新。本单按派单 §1.3 不改实现，仅以边界用例锁定契约并标注「实现待加固」。**属后续加固事项，非本单遗漏**。
- **root discover 用例数 49→50**：新增 1 条边界用例属预期增长，非回归。

## 三、结论

**PASS。** E1–E7 + R1–R5 离线证据全过（PM 亲跑：test_state_map 17 全绿、回归 + DONE 守卫 + 全量发现 50 全绿、核心六文件+orchestrator.py+proto+safeio 零改动、patch 可套用、MD5 一致、零越权）；基线既有失败已消除、契约对齐、反例证明断言有效；范围外事项如实登记、非本单缺陷。

**下一步**：R11 独立复核（预取 **DS-QA-299**）→ 结案评审（预取 **PM-1365**）→ 入库。

*PM · 2026-12-14 · DS-DEV-325 · 粗评 PASS*
