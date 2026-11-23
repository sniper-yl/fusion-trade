# 复核单 DS-QA-079 · 独立复核 DS-DE-145（DS-DE-139 返工：网关动态发现根因修复 + 换端口验收 + R-6 兜底）

**任务性质**：系统线·测试/质量·独立复核（新派单，R11 返工后必重走）
**单号**：DS-QA-079（QA 段前最大 078 → 079；全库查重=0）
**派单方**：PM；**承办方**：测试/质量（**真独立会话**——非 PM/架构/数据工程/开发自兼、非子代理）
**派单时间**：2026-11-23 12:3x
**前置核查**：全库 grep `DS-QA-079`=0；`pre_dispatch_check.sh DS-QA-079` 管道确认 EXIT=0

---

## 一、复核对象
- 交付件：`交付-DS-DE-145-DS-DE-139返工-网关动态发现根因修复与换端口验收-数据工程.md`（mtime 12:20:44）
- 代码：`src/gateway_discover.py`（R-2 env 适配 + R-3 扫描修复 + PM-496 止血）+ `scripts/dsde122_monthly_spotcheck.py`（R-6 补兜底）
- 取证：`data/dsde145/`（6 文件：r1/r2/r3×2/r6×2）
- 依据：DS-QA-072 复核 FAIL + 派单-DS-DE-145（PM-488）+ PM-489 R-6 + PM-496 止血

## 二、PM 粗评已独立复跑（正向，复核仍须独立再跑）
- 回归测试 `tests/test_dsde145_entry_syspath.py` 独立跑 **9 passed in 1.64s**（PM 实跑）。
- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复算一致（零写库）。
- 代码修复在位（PM 实读 `src/gateway_discover.py`）：①-a/b/c 三级 env 匹配（L67-87）、port_scan headers 空回退 config_file 完整 URL+headers（L92-121，PM-496 止血）、扫描范围/认证/超时修复。
- R-6 四脚本兜底证据 `r6_syspath_fallback_check.json`：dsde116(L46)/rt_realtime_poll(L34,L46)/slde091(L30)/dsde122(**原缺、本单补**) 四脚本均有 `sys.path.insert` 且 import 测试通过；计划任务精确条件（无 env、cwd 项目根）。
- R-4/R-5 更正落盘（PM 实读）：`交付-DS-DE-139` 文末 7 条注记在位（mtime 已更新）、`data/dsde139/blockC_rootcause_evidence.json` `_corrections` 在位、firstrun=3 标"失实引用"。
- 声明更正：DE-139 §块A 扫描范围 49152→1024、耗时<5s→0.25s、认证头、env 漂移、降级日志落点均已更正。

## 三、复核必答项（PM 粗评发现的实质卡点，逐项裁定）

### C-1（核心·R-1 换端口验收）"换端口后取数"是否真验成
- 证据 `r1_port_change_before_after.json`：before 端口 11583 命中 env、API 调用 **200 success**；after 构造端口 19999 仅验证 discover 返回新 URL、**未发起 API 调用**（"构造端口无服务"）。
- 派单 R-1 硬口径（PM-488）："换到新端口后**无需人工改 config 即可取数，附 before/after + 调用返回码**；禁用巧合冒充"。
- **必答**：after 侧只有"URL 同步"、无"调用 200"，是否满足 R-1"取数"口径？url 自动同步 ≠ 可用调用。另 PM-496 端到端 `r3_scheduled_task_end_to_end.json` 显示计划任务精确条件下 neodata source=config_file、API 200——这条是否可补强 R-1 的"取数"证据链，还是 R-1 必须用真换端口 after 调用证明？复核须裁定 R-1 是否闭环。

### C-2（核心·R-3 止血一致性）PM-496 止血是否被正式交付吸收
- PM-496 开盘前止血：`discover_gateway` 在 port_scan 命中但 headers 空时，整组回退 config_file 完整 url+headers（避免裸 URL 配 context header → 401）；真实任务 DSDE116 LastResult 3→0。
- 交付件 §四"R-3 回归修复"称已加冗余保护（R7），PM 实读 L92-121 止血逻辑在位。
- **必答**：正式交付是否完整吸收 PM-489/496 两层止血？`r3_scheduled_task_end_to_end.json` 的 tdx/westock source=port_scan、has_auth=false（交付称"预期，无 config 回退"）——这两路在实际计划任务中会不会 401 取不到数？须实测或据实标注边界，不得声称全 connector 可用。

### C-3 R-2 精简 env 适配真实性
- 证据 `r2_minimal_env_test.json`：精简 4 键 env 命中裸 `/mcp` URL（source=env）、完整 14 键命中带 hash URL。
- **必答**：复核独立构造精简/完整 env 复跑，确认 connector-proxy 兜底不依赖会话注入键集合漂移（QA-072 FAIL 根因）；保留 config 第三级回退、映射表 `CONNECTOR_SERVER_MAP` 不回退。

### C-4 R-3 扫描三缺陷 + 耗时声称
- 范围 1024-65535 + 优先端口、认证头/401 判据、实测 0.25s（`r3_port_scan_test.json`）。
- **必答**：复核独立复跑扫描确认范围覆盖真实 11583、耗时达标或据实；PM-496 止血未被 R-3 裸 URL+header 拼接回滚。

### C-5 机械项与边界
- 单测 9/9、md5 `4c316448…`、config 未删、indicators 未碰、块B 3/3 建模、R7 追加注记不删原文、N-5、不改计划任务设置（归 DE-142）。防回退。

## 四、三档总评口径
- **PASS**：C-1~C-5 全澄清、R-1 换端口取数真验、止血吸收完整、机械项全 PASS。
- **PASS_WITH_CAVEAT**：核心根因修复成立，存在如实标注边界（如 tdx/westock 无 config 回退、换端口 after 未真调用但有端到端补强）。
- **FAIL**：R-1 换端口卖点仍未证实且无端到端补强、或 PM-496 止血被回滚导致开盘取数失败、或 R1 造数/证据编造。
- 禁止"流程走完即 PASS"。开盘致命故障（401 取不到数）为本单最高优先级——复核须以"13:00 计划任务能否取到数"为实质验收锚点。

## 五、交付物与落点
1. `虚拟团队/流转/复核报告-DS-QA-079-独立复核-DS-DE-145-网关动态发现与换端口验收-测试质量.md`（首屏真独立署名 + C-1~C-5 逐项证据）。
2. 取证目录 `data/dsqa079/`：单测独立跑输出、换端口/精简 env/扫描独立复跑、计划任务精确条件端到端调用、md5 复算、止血吸收核查。
3. 台账 QA 段自取回合号（落盘前 grep 最大，当前见 QA-082；只增不复用）；只文末追加，不改主表/他人回合。

## 六、硬边界
- 只复核不代交付：不改代码/脚本/证据/交付件/既有报告原文（R7）；不造数（R1）；**不实际改计划任务设置**（归 DE-142）。
- 零写生产库（mode=ro + query_only，md5 须 `4c316448…`）；网关探测只读 HTTP。
- 不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不改 registry、不重判资产、不起子代理、不改索引主表；复核放行/退回 ≠ 守门人资产裁定。
