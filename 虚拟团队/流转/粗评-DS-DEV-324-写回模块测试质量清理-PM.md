# 粗评：DS-DEV-324 · 写回模块测试质量清理（O1 自反断言 + O2 幂等边角 + O5 流水日期口径 + 317-C1 k5 时序判据）

- **产出角色**：项目经理（PM）
- **单号**：DS-DEV-324（索引 #649）
- **上游**：派单 `虚拟团队/流转/派单-DS-DEV-324-写回模块测试质量清理-开发.md`（PM-1363 派单）
- **交付件**：`虚拟团队/流转/交付-DS-DEV-324-写回模块测试质量清理-开发.md` + `虚拟团队/流转/DS-DEV-324.patch`（5445 B · MD5 `ffef468d1f7fe629f59e34dc2edd00e9`）+ 取证件 `data/dsdev324/`（13 项）
- **基线**：`3d2a99e`（PM-1361 DS-DEV-318 结案补记）
- **粗评时点**：2026-12-14（PM 亲跑，非采信开发自述）

## 一、受理检查（PM 亲跑，干净基线 worktree `/tmp/pm324-check` @ `3d2a99e`）

| 项 | 命令 | 结果 |
|---|---|---|
| patch 可套用 | `git worktree add --detach /tmp/pm324-check 3d2a99e` + `git apply --check` + `git apply` | **rc=0 套用成功** |
| patch MD5 | `md5sum DS-DEV-324.patch` | `ffef468d1f7fe629f59e34dc2edd00e9`，与交付件声明一致 |
| patch 命中面 | `git apply --stat` | 恰 3 文件（writeback.py / test_writeback.py / test_min_loop_contract.py），与派单 §二 影响面一致 |
| 四套件回归 | `python3 -m unittest tests.test_writeback tests.test_min_loop_contract tests.test_adapters test_done_guard` | **Ran 73 … OK** |
| k5 时序判据稳定性 | `test_k5_dispatched_must_move` 连跑 10 次 | **10/10 OK**（317-C1 修复后无 flaky） |
| 核心零改动 | `git diff` 核心六文件（safeio/state_map/v1bridge/three_read/heartbeat/sign_gate）+ `orchestrator.py` + `v1bridge.py` + `proto/` | **空（0 字节）** |
| 越权静态核 | patch 内不得含 commit/push、不得触核心六文件/台账/真实索引/真实流水 | **零命中** |

**受理检查结论：通过。** 交付件 + patch + 取证件三源齐全、patch 可套用、四套件全绿、k5 连跑稳定、核心零改动、零越权。

## 二、粗评定级：**PASS**

功能门槛 E1–E6 + 反例门槛 R1–R5 离线证据全过（PM 亲跑复核核心项）；交付件自评 PASS，PM 受理检查无阻断项，无新增 caveat。

### 逐项复核要点（PM 亲跑对照交付件 Evidence Matrix）

- **O1 自反断言修复（test_writeback.py）**：交付件将 E2 断言 `assertEqual(lines[:4], lines[:4])` 改为对照写前基线、E6 断言 `md5(sl_idx) vs md5(sl_idx)` 改为对照写前 `sl_idx0`。R1 反例（变体 A 篡改流水前部 + 修复断言 → FAIL；变体 B 自反断言 → 恒真漏检绿）证实修复后断言具备校验力，旧自反断言无效。**修复必要且有效**。
- **O2 幂等扫描（writeback.py `_flow_last_done`）**：契约「每单流水至多一行「→ 结案」行」已固化；`_flow_last_done` 改为扫描本单全部流水行。R2（末行他单结案行夹具 + 重复 close → 不重复追加、md5 不变）、R3（回退行 `结案 → 执行中` 不误判、索引状态格仍正常写回）实测通过。**幂等边角覆盖到位**。
- **O5 流水日期口径（writeback.py `_flow_row`）**：日期列 `datetime.now(timezone.utc)` → `datetime.now().astimezone()`（本地化）。R4（TZ=Asia/Shanghai + 冻结 UTC 时刻对照）证实旧版 UTC 错位、新版本地正确，仅日期列、ISO 时间戳仍 UTC。**口径修复正确**。
- **317-C1 k5 时序判据（test_min_loop_contract.py）**：`os.utime(done, None)` → 显式 `(pending_at + 1, pending_at + 1)`，仅测试侧，`v1bridge.py:101` 生产判据一字未动。E4 连跑 10 次全 OK、R5 端到端变体（`int(pending_at)` 同秒截断 → FAIL）证实判据能暴露倒挂、+1 非侥幸通过。**测试侧修复到位，生产判据零触碰**。

### 范围外如实登记（非本单缺陷，不阻断）

- **K2 同构 `os.utime(done, None)`（test_min_loop_contract.py:149）未改**：派单 §二 明确只改 k5 用例，K2 同构风险留档不在本单。非本单遗漏，属派单范围界定。
- **R4 跨日对照用 TZ+冻结时刻模拟，未在真实跨日时刻守机实测**：交付件已如实登记，离线模拟证据充分，非阻断。
- **真实索引/流水/台账仅只读基线对照**：R2/R3 系沙箱夹具，未在生产数据演练 close，符合测试质量清理单性质。

## 三、结论

**PASS。** E1–E6 + R1–R5 离线证据全过（PM 亲跑：四套件 73 全绿、k5 连跑 10 次稳定、核心六文件+orchestrator.py+v1bridge+proto 零改动、patch 可套用、MD5 一致、零越权）；O1/O2/O5/317-C1 四类修复均经反例证实有效；范围外事项如实登记、非本单缺陷。

**下一步**：R11 独立复核（预取 **DS-QA-298**）→ 结案评审（预取 **PM-1364**）→ 入库。

*PM · 2026-12-14 · DS-DEV-324 · 粗评 PASS*
