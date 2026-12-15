# 交付：DS-DEV-333 · 历史遗留清理合成单（318 文档更正与 E2E/审批补证）

> 承接角色：开发　｜　线别：系统线　｜　索引：#658　｜　R11 适用：是
> 基线：派单 `53ef7b4`；实际工作区 HEAD=`6eabf6c`（PM-1390 唤醒链路修复，比派单基线新；用户点名确认）。
> 交付时间：2026-12-15

## 【交付】本回合标准字段

- **任务对应**：DS-DEV-333（派单文件 `虚拟团队/流转/派单-DS-DEV-333-历史遗留清理合成单-318文档更正与E2E审批补证-开发.md`）
- **线别**：系统线
- **改了什么**：仅 3 份历史 .md 的表述更正 —— 318 交付件 1 处、318 PM 粗评 1 处、318 派单 3 处；新增本交付件与 `data/dsdev333/` 取证件（证据目录不入库）。`orchestrator/v1/**` 实现文件零改动，`DS-DEV-318.patch` 零改动。
- **怎么验收**：`grep` A/B 旧表述零命中、新表述命中；`sha256sum` 两锁定值与 PM 基线一致；`git diff --stat` 仅 3 份 .md；`cd orchestrator/v1 && .venv/bin/python -m pytest tests -q` → 213 passed + 6 subtests；k5 单测 10/10 OK；`test_state_map` 17/17 OK；violations md5 前后一致。
- **自查结果**：A1/A2/A3/A4/A7/A8 自验通过；A5（C2）真会话证据齐备；A6（C3）部分达标 + 部分如实登记「未查证·待核」，未伪造。自查非独立复核，R11 由测试质量出具。
- **数据口径声明**：本轮未动任何数据清洗/填充逻辑，未打任何标记；未读 `data/fusiontrader.db` / 分钟线库 / `new_tdx`（唯写 `data/dsdev333/` 取证件，非数据）。
- **指标来源声明**：本轮未动指标计算，不含盘后/实时口径，未走也不新建 `indicators/` 实现。
- **未成交/未执行记录**：本轮不涉及回测/信号，无信号触发与未成交记录。
- **遗留/风险**：C3 `pendingPermissions` 真实字段结构未取到（按 A6 第二分支登记）；DS-DEV-334 另单承接「投而不醒」深一层隐患，本单不处理。

---

## §〇 执行摘要

| 范围 | 结论 | 证据 |
|---|---|---|
| A：318 行数错值更正 | 2 处已改；旧串 `+34/−8` / `42 行` 全文零命中 | `data/dsdev333/A_before_grep.txt`、`A_after_grep.txt` |
| B：318 `_make ≤15 行` 口径歧义 | 3 处统一为「`_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 例外）」 | `B_before_grep.txt`、`B_after_grep.txt` |
| C2：真实 E2E | 真会话 id + argv/API + 接收侧两条回执 + 时间戳齐备 | `C2_*` 四件 |
| C3：审批补证 | 真实 `session/list` 状态值已取；`pendingPermissions` 结构未查证·待核 | `C3_*` 五件 + `C2_C3_evidence_index.md` |
| 零越权 | 两锁定 sha256 不变；`loader.py` diff 空；pytest 213 passed/6 subtests，violations md5 不变 | `baseline_locks.txt`、`AB_after_diff.txt`、`A8_tests_raw.txt` |

**结案取号提示**：用户交付指令给出 PM-1391，但台账已出现 **PM-1391**（唤醒链路修复）与 **PM-1392**（DS-DEV-334 派单）。按派单 §十②「编号只增不复用、顺延下一个可用号」，本单结案回合应取 **PM-1393**（请 PM 以实际台账水位裁决，不自行占号）。

## §一 三读一核（开工状态）

- 索引 #658：#658 已派发（用户骨架投递）✅
- 台账 PM-1389：派单结论在案 ✅
- 纲领指纹：9 份与 VERSION.md 逐行一致 ✅
- HEAD：5153603 / 6eabf6c（PM-1390）已确认 ✅

## §二 范围 A / B 逐项结果

**A1**：318 交付件 §一表第 3 行 `修改（+34/−8）` → `修改（+30/−4）`；318 PM 粗评 C1 段 `+34/−8（42 行）` → `+30/−4（34 行变动）`。改后 grep 命令退出码 1（零命中）。
**A2**：只改上述两处文本；`orchestrator/v1/adapters/loader.py` `git diff --stat` 为空；`DS-DEV-318.patch` sha256 = `9752327c…90cb01aa3`，与 PM 15:30 基线一致。
**A3**：318 派单 §1.4（行 69）、§二文件表第 3 行（行 87）、§十③验收清单（行 195）三处表述统一，均点名 `_adapter_class` 例外；§十①/②/④ 字段、历史判据结论、§1.2/§1.3/§三-A 其余条目零改动；A4 范围内无越界。

改后 diff 全文见 §七。

## §三 范围 C 逐项结果

**C2（达标）**：真目标会话 `sess_1038e082-d277-4cc1-864e-92895e533cd5`（开发工程师）。投递 argv/API 见 `C2_ledger_excerpt_raw.txt`（PM-1390 `wakeup.py --once` + `ZcodeAppAdapter.deliver(...)`，PM-1391 `SendToSession(delivery=start_now)`），投递事件 `session/send accepted stateRevision=1` 见 `C2_wakeup_events_raw.txt`，接收侧两条可见 user 消息（`msg_mxoevr4s_daf8fe57-7ad1-4bea-93b4-99d170b389b8`，wakeup 投递 07:53:27Z；`msg_mxog3fdt_8c92b361-2611-48d9-8828-e120381092b8`，09:00:00Z）见 `C2_receiving_side_messages.json`（消息体无时间戳，时间取 wakeup 日志），hold 卡原文见 `C2_hold_card_raw.md`。无假服务、无伪造回执。

**C3（部分达标 + 未查证·待核）**：真实 app-server 二进制与 `version` / `session/list` 方法实测，真实状态值 `idle / build / interactive` 原始 JSON 全文见 `C3_app_server_session_list_raw.txt`（22.6KB）。`pendingPermissions` 结构四次只读/协议探测均被拒或投影不含（原始返回见 `C3_pending_permissions_probe_raw.txt`、`C3_messages_probe_raw.txt`、`C3_resume_read_raw.txt`、`C3_resume_read_raw_2.txt`），按派单 §三-A A6 第二分支如实登记「未查证·待核」，查证链见 `C2_C3_evidence_index.md`。未向任何真实会话发指针以外内容。

## §四 已消解项复核（本单不重复派工，仅登记）

| 项 | PM-1389 实测结论 | 本单是否重做 |
|---|---|---|
| 317-C1 k5 测试隔离 | DS-DEV-324 已修；本单 10/10 OK（`A8_tests_raw.txt`） | 仅复跑留痕 |
| L1 基线既有失败 | DS-DEV-328 已修；`test_state_map` 17/17 OK | 仅复跑留痕 |
| writeback O1/O2/O5 | DS-DEV-324 已修；全量 pytest 213 passed | 仅复跑留痕 |
| 318-O5 | DS-DEV-327/328 已修；violations md5 零变化 | 仅复跑留痕 |

## §五 证据矩阵（每条绑命令与输出）

| 门槛 | 证据文件 | 命令/来源 |
|---|---|---|
| A1 | `data/dsdev333/A_after_grep.txt` | `grep -n -e '+34/−8' -e '42 行' …`（EXIT=1） |
| A2 | `baseline_locks.txt`、`AB_after_diff.txt` | `sha256sum …`；`git diff --stat -- orchestrator/v1/adapters/loader.py` |
| A3 | `B_after_grep.txt` | `grep -n -e '≤15 行' -e '_adapter_class' …` |
| A4 | `AB_after_diff.txt` | `git diff -- …三份md` |
| A5 | `C2_*` 四件 | `grep wakeup.jsonl`、`ReadSession`、`awk 台账` |
| A6 | `C3_*` 五件 + `C2_C3_evidence_index.md` | `zcode app-server` 只读探针脚本（工作副本 `/tmp/ft333_probe/`，未入库） |
| A7 | `baseline_locks.txt`、`AB_after_diff.txt` | 禁改清单 sha256 + git diff |
| A8 | `A8_tests_raw.txt` | `$PY -m unittest …×10`、`test_state_map`、`$PY -m pytest tests -q`、violations md5 |
| B1–B6 | 同上 | 无 B 类触碰：未改代码/未删文件/未写 data 既有目录/未 self-commit |

## §六 测试基线复跑（输出尾部）

```
=== CMD: k5 unittest x10 ===
--- k5 run 10 ---
Ran 1 test in 0.037s
OK
rc=0
=== CMD: python -m unittest test_state_map ===
.................
Ran 17 tests in 0.082s
OK
=== CMD: $PY -m pytest tests -q ===
........................................................................ [ 33%]
.................................................................. [ 64%]
........................................................................ [ 98%]
...                                                                      [100%]
213 passed, 6 subtests passed in 11.73s
=== CMD: md5sum state/violations.jsonl (before) ===
3c61a2f7efe2285a064bee41d5c9a9dc  state/violations.jsonl
=== CMD: md5sum state/violations.jsonl (after) ===
3c61a2f7efe2285a064bee41d5c9a9dc  state/violations.jsonl
```

## §七 交付范围 A/B 改后 diff（全文）

```
diff --git "a/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\344\272\244\344\273\230-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md" "b/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\344\272\244\344\273\230-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md"
index 3fe4962..7f2f13d 100644
--- "a/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\344\272\244\344\273\230-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md"
+++ "b/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\344\272\244\344\273\230-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md"
@@ -19,7 +19,7 @@
 |---|---|---|---|---|
 | 1 | `orchestrator/v1/adapters/zcode_cli.py` | 新增 | 155 | `80573de1348e893ad6f71f8925296b26` |
 | 2 | `orchestrator/v1/adapters/zcode_app.py` | 新增 | 298 | `dfaa04a583d0c0b1dd702a7c985e0b17` |
-| 3 | `orchestrator/v1/adapters/loader.py` | 修改（+34/−8） | 255 | `1d2d57c4e9c66bb78c120778e7d3ab42` |
+| 3 | `orchestrator/v1/adapters/loader.py` | 修改（+30/−4） | 255 | `1d2d57c4e9c66bb78c120778e7d3ab42` |
 | 4 | `orchestrator/v1/config/agents.yaml` | 修改（+10/−8） | 49 | `2b81e27f54eb32dec5614f76d574d05f` |
 | 5 | `orchestrator/v1/tests/test_zcode_adapters.py` | 新增 | 455 | `93e894db3d77b9e855a9c5c8de66c24d` |
 | 6 | `orchestrator/v1/tests/test_adapters.py` | 修改（仅 `test_normal_chain` 两条断言） | — | `32ffc2e26e35f2fe9827196112a3a31f` |
diff --git "a/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\346\264\276\345\215\225-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md" "b/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\346\264\276\345\215\225-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md"
index e9b06fc..0058500 100644
--- "a/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\346\264\276\345\215\225-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md"
+++ "b/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\346\264\276\345\215\225-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-\345\274\200\345\217\221.md"
@@ -66,7 +66,7 @@
 
 ### 1.4 loader 接线
 
-- `adapters/loader.py::_make` 中把 `zcode_cli` / `zcode_app` 从 `UnimplementedAdapter` 占位改为真实类；改动 ≤15 行，其余语义（yaml 解析、env 展开、注册表优先级、非法配置告警、fallback）**一字不改**；
+- `adapters/loader.py::_make` 中把 `zcode_cli` / `zcode_app` 从 `UnimplementedAdapter` 占位改为真实类；`_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 为例外，不并入本体行数），其余语义（yaml 解析、env 展开、注册表优先级、非法配置告警、fallback）**一字不改**；
 - `config/agents.yaml`：`zcode_app` 条目补 `binary`（写成环境变量名，如 `"${ZCODE_BIN}"`，**不得写绝对路径**）；七角色链结构保持 `zcode_app → fs_queue`；
 - 既有 316 用例中若有断言「zcode_app 是未实现占位」，允许**只改该断言**（在影响面声明中单列）。
 
@@ -84,7 +84,7 @@
 |---|---|---|---|
 | 1 | `orchestrator/v1/adapters/zcode_cli.py` | 新增 | 全部 |
 | 2 | `orchestrator/v1/adapters/zcode_app.py` | 新增 | 全部（含最小协议客户端，内部类） |
-| 3 | `orchestrator/v1/adapters/loader.py` | 修改 | 仅 `_make` 注册两类型，≤15 行 |
+| 3 | `orchestrator/v1/adapters/loader.py` | 修改 | 仅 `_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 为例外，不并入本体行数） |
 | 4 | `orchestrator/v1/config/agents.yaml` | 修改 | `zcode_app`/`zcode_cli` 条目补 `binary`（env 名），链结构不变 |
 | 5 | `orchestrator/v1/tests/test_zcode_adapters.py` | 新增 | 单测 + 假 CLI / 假 app-server 夹具 |
 | 6 | `orchestrator/v1/tests/test_adapters.py` | 修改（可选） | 仅「zcode_app 为未实现占位」断言改为真实类型断言 |
@@ -192,7 +192,7 @@
 - [ ] E1–E8 全过（含请求/响应原文与降级证据）
 - [ ] R1–R5 全过
 - [ ] R11 DS-QA-297 独立复核 PASS
-- [ ] 核心六文件 + `proto/` + `orchestrator.py` 零改动；`loader.py` 仅 `_make` ≤15 行
+- [ ] 核心六文件 + `proto/` + `orchestrator.py` 零改动；`loader.py` 仅 `_make` 本体 ≤15 行；辅助函数单独计（`_adapter_class` 为例外，不并入本体行数）
 - [ ] 交付件 + patch + 取证件同批导出 `虚拟团队/流转/`
 
 ### ④ 交付物文件边界（结案 commit 只 add 下列文件，禁 `add .` / `add -A`）
diff --git "a/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\347\262\227\350\257\204-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-PM.md" "b/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\347\262\227\350\257\204-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-PM.md"
index ae6121a..5cd83bd 100644
--- "a/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\347\262\227\350\257\204-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-PM.md"
+++ "b/\350\231\232\346\213\237\345\233\242\351\230\237/\346\265\201\350\275\254/\347\262\227\350\257\204-DS-DEV-318-\350\207\252\346\265\201\350\275\254\351\200\202\351\205\215\345\261\202M5-zcode\351\200\202\351\205\215\345\231\250-PM.md"
@@ -31,7 +31,7 @@
 
 ### 非阻断项（caveat）
 
-- **C1 `loader.py::_make` 改动超出派单 ≤15 行约束**：派单 §1.4 要求 `_make` 注册两类型 ≤15 行；实际 loader.py diff **+34/−8（42 行）**。根因：交付件为满足派单 §1.4「loader 内零平台专名」（E8 静态 grep 只允许命中 `zcode_*.py`）与 §1.2「新增通道 = 同名模块导出 `ADAPTER_CLASS`」，抽出 `_adapter_class()` 动态导入辅助函数（含 importlib/inspect 导入、类型名正则、动态导入兜底），`_make` 本体仍仅注册 + binary 透传。**功能与零越权判据全过，属设计权衡，非功能缺陷**；但字面超出派单行数约束，如实登记，建议后续在纲领/派单模板把「≤15 行」放宽为「`_make` 本体 ≤15 行 + 辅助函数单独计」或由 PM 裁定接受。
+- **C1 `loader.py::_make` 改动超出派单 ≤15 行约束**：派单 §1.4 要求 `_make` 注册两类型 ≤15 行；实际 loader.py diff **+30/−4（34 行变动）**。根因：交付件为满足派单 §1.4「loader 内零平台专名」（E8 静态 grep 只允许命中 `zcode_*.py`）与 §1.2「新增通道 = 同名模块导出 `ADAPTER_CLASS`」，抽出 `_adapter_class()` 动态导入辅助函数（含 importlib/inspect 导入、类型名正则、动态导入兜底），`_make` 本体仍仅注册 + binary 透传。**功能与零越权判据全过，属设计权衡，非功能缺陷**；但字面超出派单行数约束，如实登记，建议后续在纲领/派单模板把「≤15 行」放宽为「`_make` 本体 ≤15 行 + 辅助函数单独计」或由 PM 裁定接受。
 - **C2 真实投递 E2E 缺证（L3，开发已登记）**：真实会话是活体 agent，投递即触发其读派单开工、副作用不可控，故真实侧仅做只读探测（`session/list` + `zcode version` + `probe` 真/假会话），未向真实会话投递指针消息。离线假 CLI / 假 app-server 已覆盖 argv 四项、协议序列、降级、超时收尸。**符合派单 §三「真实平台 E2E 若环境不可用可标 PASS_WITH_CAVEAT」**，是否降档由 R11 与 PM 结案裁定。
 - **C3 真实审批方法名未查证（L2，开发已登记）**：真实探明回合未观察到权限/审批类反向请求，审批分支仅由假服务按方法名 `interaction/requestPermission` 验证；真实方法名与参数结构标 **未查证·待核**。适配器按关键词 + `session/list` 状态集合 + `pendingPermissions` 兜底，非阻断。
 - **C4 基线既有失败（L1）**：顶层 discover 49 项中 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 失败，在基线 `c0b5b8d` 干净 worktree 同败（开发 `baseline-state_map.log` 复证），与 DS-DEV-316/317/320 同一事项，非本单引入。
```

## §八 改动文件清单 / 结案四字段

本单改动文件（供 PM 点名 add，禁 `git add .` / `git add -A`）：

1. `虚拟团队/流转/交付-DS-DEV-333-历史遗留清理合成单-开发.md`（本件，新增）
2. `虚拟团队/流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（仅 1 处行数）
3. `虚拟团队/流转/粗评-DS-DEV-318-自流转适配层M5-zcode适配器-PM.md`（仅 1 处行数）
4. `虚拟团队/流转/派单-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（仅 3 处表述）

不入库：`data/dsdev333/**`（证据，含 `DS-DEV-333-docs.patch` 及 MD5）、`orchestrator/v1/sessions/dev/DONE_DS-DEV-333.md`（骨架运行态回执，只落盘供 advance 销卡）。

**派单 §十锁定四字段（原样继承，结案人不得改）**：
- ① 归属线：协调线（系统线）；commits 由 PM 执行。
- ② 预取编号：派单预填 PM-1390，已被占；用户指令 PM-1391，台账亦已被占；顺延 **PM-1393**（请 PM 核定）。
- ③ 结案判据：A1~A8 全过（A6 按第二分支登记）、B1~B6 零触碰；本交付件为据，R11 复核另出。
- ④ 交付物边界：见派单 §十④，本清单未越界；`DS-DEV-333.patch` 不入库（本单预期无代码改动，patch 仅作 `data/dsdev333/` 证据留痕，MD5 `97ff5bfc2bac916d2110e3ff4d58ba41`）。

---

*本件为交付件，不是复核报告；R11 独立复核由测试质量出具，开发不自审、不判 gate、不 commit/push。*
