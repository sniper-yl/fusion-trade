# 粗评：DS-DEV-318 · 自流转适配层 M5：zcode_cli 迁移 + zcode_app 适配器

- **产出角色**：项目经理（PM）
- **单号**：DS-DEV-318（索引 #646）
- **上游**：派单 `虚拟团队/流转/派单-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（PM-1359 派单）
- **交付件**：`虚拟团队/流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（19585 B · mtime 01:42）+ `虚拟团队/流转/DS-DEV-318.patch`（48098 B · MD5 `49a9ea74a0721c8fa4c7d3769e62e716` · mtime 01:41）+ 取证件 `data/dsdev318/`（19 项，PM 主仓已同批同步，MD5 抽核一致）
- **基线**：`c0b5b8d`（PM-1358 流转索引重跑）
- **粗评时点**：2026-12-14（PM 亲跑，非采信开发自述）

## 一、受理检查（PM 亲跑，干净基线 worktree `/tmp/pm318-check`）

| 项 | 命令 | 结果 |
|---|---|---|
| patch 可套用 | `git worktree add --detach /tmp/pm318-check c0b5b8d` + `git apply --check` + `git apply` | **rc=0 套用成功**；`--stat` = 3 修改 + 3 新增（6 files / +951 / −14） |
| patch MD5 | `md5sum DS-DEV-318.patch` | `49a9ea74a0721c8fa4c7d3769e62e716`，与交付件声明一致 |
| 取证件在场 | `ls data/dsdev318/`（PM 主仓） | **19 项**（开发 worktree `/tmp/dsdev318-wt/data/dsdev318/` 同批同步；MD5 抽核 protocol-probe.log / test_zcode_adapters.log / git-diff.log 与交付件 Evidence Matrix 一致） |
| 新用例 | `python3 -m unittest -v tests.test_zcode_adapters` | **Ran 25 … OK（25/25）** |
| DS-DEV-316 回归 | `python3 -m unittest tests.test_adapters` | **Ran 41 … OK（41/41）** |
| DONE 守卫 | `python3 -m unittest test_done_guard` | **Ran 12 … OK（12/12）** |
| loader 接线 | `load_chain("dev")` 注入 `FT_DEV_SESSION`+`ZCODE_BIN` | dev 链 `[ZcodeAppAdapter, FsQueueAdapter]`，真实类实例化、链结构 `zcode_app → fs_queue` 正确 |
| loader 降级 | `load_chain("dev")` 不注入 env | zcode_app 跳过落 `FsQueueAdapter` + 告警（不把字面量当会话标识） |
| 核心零改动 | `git diff --stat` 核心六文件 + `proto/` + `orchestrator.py` | **空（0 字节）** |
| 平台名/绝对路径 | `grep -rnE "orca\|trae\|workbuddy\|/home/\|/tmp/" adapters/zcode_*.py` | **rc=1 零命中**（平台名仅 `zcode_*.py` 文件名） |
| DONE 写路径 | `grep -n "DONE_" adapters/zcode_*.py` | **rc=1 零命中**（代写 DONE 已删） |

**受理检查结论：通过。** 交付件 + patch + 取证件三源齐全、patch 可套用、核心测试全绿、零越权静态检查通过。

## 二、粗评定级：**PASS_WITH_CAVEAT**

功能门槛 E1–E8 + R1–R5 离线证据全过（PM 亲跑复核核心项）；但有非阻断项逐条登记，不写纯 PASS。

### 非阻断项（caveat）

- **C1 `loader.py::_make` 改动超出派单 ≤15 行约束**：派单 §1.4 要求 `_make` 注册两类型 ≤15 行；实际 loader.py diff **+30/−4（34 行变动）**。根因：交付件为满足派单 §1.4「loader 内零平台专名」（E8 静态 grep 只允许命中 `zcode_*.py`）与 §1.2「新增通道 = 同名模块导出 `ADAPTER_CLASS`」，抽出 `_adapter_class()` 动态导入辅助函数（含 importlib/inspect 导入、类型名正则、动态导入兜底），`_make` 本体仍仅注册 + binary 透传。**功能与零越权判据全过，属设计权衡，非功能缺陷**；但字面超出派单行数约束，如实登记，建议后续在纲领/派单模板把「≤15 行」放宽为「`_make` 本体 ≤15 行 + 辅助函数单独计」或由 PM 裁定接受。
- **C2 真实投递 E2E 缺证（L3，开发已登记）**：真实会话是活体 agent，投递即触发其读派单开工、副作用不可控，故真实侧仅做只读探测（`session/list` + `zcode version` + `probe` 真/假会话），未向真实会话投递指针消息。离线假 CLI / 假 app-server 已覆盖 argv 四项、协议序列、降级、超时收尸。**符合派单 §三「真实平台 E2E 若环境不可用可标 PASS_WITH_CAVEAT」**，是否降档由 R11 与 PM 结案裁定。
- **C3 真实审批方法名未查证（L2，开发已登记）**：真实探明回合未观察到权限/审批类反向请求，审批分支仅由假服务按方法名 `interaction/requestPermission` 验证；真实方法名与参数结构标 **未查证·待核**。适配器按关键词 + `session/list` 状态集合 + `pendingPermissions` 兜底，非阻断。
- **C4 基线既有失败（L1）**：顶层 discover 49 项中 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 失败，在基线 `c0b5b8d` 干净 worktree 同败（开发 `baseline-state_map.log` 复证），与 DS-DEV-316/317/320 同一事项，非本单引入。

## 三、结论

**PASS_WITH_CAVEAT。** E1–E8 + R1–R5 离线证据全过（PM 亲跑：25/41/12 全绿、loader 真实类实例化与降级、核心六文件+proto+orchestrator.py 零改动、平台名/绝对路径/DONE 写路径静态零命中、patch 可套用、取证件 MD5 抽核一致）；C1–C4 非阻断项如实登记。

**下一步**：R11 独立复核（预取 **DS-QA-297**）→ 结案评审（预取 **PM-1361**）→ 入库。

*PM · 2026-12-14 · DS-DEV-318 · 粗评 PASS_WITH_CAVEAT · C1-C4 非阻断登记*
