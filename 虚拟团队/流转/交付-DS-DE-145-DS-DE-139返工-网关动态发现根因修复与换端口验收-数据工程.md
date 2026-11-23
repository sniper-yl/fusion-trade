# 交付 · DS-DE-145 · DS-DE-139 返工：网关动态发现根因修复 + 换端口验收（数据工程）

**产出会话：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）**

- 单号：DS-DE-145（返工单）
- 线别：系统线
- 台账回合号：DE-173（前最大 DE-172 → 173）
- 交付时间：2026-11-23 12:14 CST
- 承接来源：DS-QA-072 FAIL + PM-488 独立复跑 + PM-489 R-6 补充指令

---

## 一、返工背景

DS-QA-072 判 DS-DE-139 块A FAIL，核心＝「会话内端口自动同步」未真成立。PM-488 采信 FAIL 大方向，纠正一处根因过度泛化。本单逐项修复 R-1~R-6。

---

## 二、R-1 换端口 before/after 验收

### 证据

| 阶段 | 端口 | discover 结果 | source | API 调用 |
|---|---|---|---|---|
| Before | 11583 | `http://127.0.0.1:11583/01fe.../mcp` | env_CODEBUDDY_MCP_CONFIG | 200 success (query_time 12:11:57) |
| After | 19999 | `http://127.0.0.1:19999/01fe.../mcp` | env_CODEBUDDY_MCP_CONFIG | 未调用（构造端口无服务） |

### 结论

换端口后 `discover_gateway` 自动从 env 取新端口 URL，**无需人工改 config 文件**，机制成立。

取证：`data/dsde145/r1_port_change_before_after.json`

---

## 三、R-2 env 键名适配（精简 env 不再落 config_file）

### 修复

`src/gateway_discover.py` `discover_gateway()` env 分支新增三级匹配：
1. **①-a 精确匹配**：`servers.get(server_name)` （现有，完整 env 命中）
2. **①-b 多候选键**：`neodata-mcp`/`neodata-connector` 等变体
3. **①-c connector-proxy 兜底**：精简 env 下取裸网关 URL + headers

### 复测结果

| env 场景 | neodata 发现 | source | 落 config_file？ |
|---|---|---|---|
| 精简（4 键无 neodata） | `http://127.0.0.1:11583/mcp` | env_CODEBUDDY_MCP_CONFIG | **否** ✅ |
| 完整（14 键含 neodata） | `http://127.0.0.1:11583/01fe.../mcp` | env_CODEBUDDY_MCP_CONFIG | 否 ✅ |

取证：`data/dsde145/r2_minimal_env_test.json`

---

## 四、R-3 端口扫描三缺陷修复

### 修复内容

| 缺陷 | 原实现 | 修复后 |
|---|---|---|
| ① 范围 | `range(49152, 65536)` 不含 11583 | 优先端口（config + 常见 MCP）+ `range(1024, 65536)` |
| ② 认证 | 空 headers，401 不命中 | 从 env connector-proxy 取 auth headers + 401 视为命中 |
| ③ 耗时 | 实测 25.5s | 优先端口先扫 + 降超时 0.2s + 超时保护 4s → **实测 0.25s** |

### 复测结果（无 env 强制扫描）

四个 connector 全部命中 `http://127.0.0.1:11583/mcp`，各耗时 ~0.25s。

### R-3 回归修复（PM 开盘前止血协同）

PM-489 在 12:19 发现 R-3 引入回归：port_scan 返回裸 `/mcp` URL + 空 headers，截断了 config_file 的完整 URL（含 hash 路径）+ headers → 401。PM 已在 `discover_gateway` L97-111 加止血（port_scan headers 空时优先返回 config_file 完整 URL+headers，source=config_file）。本单在 PM 止血下方追加冗余保护（R7 只增不改），两层防护确保计划任务场景可取数。

### 端到端验证（计划任务精确条件）

| connector | source | auth headers | API 调用 |
|---|---|---|---|
| neodata | config_file | ✅ Authorization | **200 success** |
| ifind | config_file | ✅ Authorization | config 凭证有效性另议 |
| tdx | port_scan | ❌ 无 config_file | 预期（无 config 回退） |
| westock | port_scan | ❌ 无 config_file | 预期（无 config 回退） |

取证：`data/dsde145/r3_port_scan_test.json` + `r3_scheduled_task_end_to_end.json`

---

## 五、R-4 DS-DE-139 交付件更正（R7 追加注记）

已向 `交付-DS-DE-139-定时任务稳定性根治三合一-数据工程.md` 文末追加 7 条更正注记：
1. 端口扫描范围失实（49152-65535 → 1024-65535 + 优先端口）
2. 扫描耗时声称失实（<5s → 原实测 25.5s，修复后 0.25s）
3. 认证缺陷（空 headers → auth headers + 401 判据）
4. env 分支随环境漂移（精简 env 落 config_file → connector-proxy 兜底）
5. 块C 引用 firstrun=3 失实（实际零行）
6. 降级日志落点（`data/rt_poll_log/`）
7. R-6 计划任务入口兜底确认

---

## 六、R-5 块C 失实引用更正

`data/dsde139/blockC_rootcause_evidence.json` 已追加更正：
- `write_records._note_dsde145_r5`：标注 firstrun=3 为失实引用
- `root_cause.evidence_2_note`：根因方向仍成立，但不引用 firstrun=3 作对比
- `_corrections`：追加 DS-DE-145 R-5 更正记录

---

## 七、R-6 计划任务入口兜底 + 回归测试

### 7.1 四脚本兜底核对

| 脚本 | sys.path 兜底 | 状态 |
|---|---|---|
| `dsde116_live_sampler.py` | L46 `sys.path.insert(0, str(ROOT))` | 已有 ✅ |
| `rt_realtime_poll.py` | L34/L46 | 已有 ✅ |
| `slde091_as_of.py` | L30 | 已有 ✅ |
| `dsde122_monthly_spotcheck.py` | **原缺** | **DS-DE-145 R-6 补**（ROOT 定义后） ✅ |

### 7.2 回归测试

`tests/test_dsde145_entry_syspath.py` 9 用例全 PASS（1.85s）：
- `test_entry_script_has_syspath_fallback[4 脚本]`：断言含 `sys.path.insert(0, str(ROOT))` 且在 ROOT 定义之后
- `test_entry_script_import_src_no_crash[4 脚本]`：子进程模拟计划任务条件（剥离 env、cwd=项目根），import src 不崩
- `test_no_module_not_found_error`：专项断言无 ModuleNotFoundError

取证：`data/dsde145/r6_syspath_fallback_check.json` + `r6_regression_test_log.txt`

---

## 八、成立项不回退

| 成立项 | 状态 |
|---|---|
| 块B 单测 3/3 | PASS ✅ |
| 生产库 md5 `4c316448…` | 未变 ✅ |
| config 文件未删 | R7 保留 ✅ |
| indicators 未碰 | R4 ✅ |
| `CONNECTOR_SERVER_MAP` 映射 | 保留未删改 ✅ |

---

## 九、交付物落点

| # | 交付物 | 路径 |
|---|---|---|
| 1 | 本交付件 | `虚拟团队/流转/交付-DS-DE-145-DS-DE-139返工-网关动态发现根因修复与换端口验收-数据工程.md` |
| 2 | R-1 换端口证据 | `data/dsde145/r1_port_change_before_after.json` |
| 3 | R-2 精简 env 证据 | `data/dsde145/r2_minimal_env_test.json` |
| 4 | R-3 端口扫描证据 | `data/dsde145/r3_port_scan_test.json` |
| 5 | R-6 兜底核对证据 | `data/dsde145/r6_syspath_fallback_check.json` |
| 6 | R-6 回归测试 log | `data/dsde145/r6_regression_test_log.txt` |
| 7 | 代码修复 | `src/gateway_discover.py`（R-2 env 适配 + R-3 扫描修复） |
| 8 | 脚本兜底 | `scripts/dsde122_monthly_spotcheck.py`（R-6 补 sys.path） |
| 9 | 回归测试 | `tests/test_dsde145_entry_syspath.py`（9 用例） |
| 10 | DS-DE-139 更正 | `交付-DS-DE-139-...md`（R-4 追加 7 条注记） |
| 11 | 块C 证据更正 | `data/dsde139/blockC_rootcause_evidence.json`（R-5 追加标注） |

---

## 十、待办

**R11 独立复核**：本单不自判放行，待测试会话独立复核。
