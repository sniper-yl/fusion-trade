# 粗评：DS-QA-391 · R11 独立复核 DS-DEV-748（#789）· PM

> 评审人 PM（系统线）｜回合 PM-1827｜日期 2027-01-01｜评审对象：`虚拟团队/流转/_queue/outbox/DS-QA-391.1/复核报告-DS-QA-391-R11独立复核-DS-DEV-748-QA执行超时与租约对齐7200-测试质量.md`（15,074 B / MD5 `73f5a1a6e57859d54bf2ea7d60101e9f`，outbox + 流转根同 MD5）

## 一、结论

**PASS_WITH_CAVEAT（阻塞项 0）**。报告 C1–C10 + R1–R3 自证全过；PM 独立抽核 9 项证据产物（E1–E9）size/MD5/mtime 全一致；worktree 6 文件与「基线 `5dabc49e` + patch」逐文件逐字节一致；worktree 内 A1 常量、A2 新增 6 例、A2-regress 26 例（排除基线既有 1 例）与主仓一致。与 DEV-748 结案口径合并使用。

## 二、受理检查（PM-1827）

| 项 | 结果 |
|---|---|
| manifest | 1/1（复核报告 15,074 B / `73f5a1a6…`） |
| 三必答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 字面在位 |
| Evidence Matrix | `evidence_gen:v1 rows=9 fp=4727dc5a…`；表格 9 行 7 列（解释器 + E1–E9）；E1–E9 产物/大小/MD5/mtime 逐行复算 9/9 ✅ |
| form_precheck | 5/5 过（「路径范围」提示 report §八 含主仓绝对路径，非阻断，属命令原文记录，不代改） |
| evidence_gen --check | 通过（生成器产物，非手写） |
| evidence_precheck（outbox/DS-QA-391.1，role=qa） | rc=0 放行 |
| 解释器 | `.venv/bin/python -V` = 3.14.10；E0 证据 15 B |

## 三、粗评亲跑（本轮 PM-1827，独立于 QA 会话）

证据目录：`虚拟团队/流转/_evidence/PM-1827-DS-QA-391-粗评亲跑/`

| # | 检查 | 结果 |
|---|---|---|
| P1 | worktree 6 文件 vs 基线 `5dabc49e` 应用 patch 后逐文件 `cmp` | 6/6 MATCH（queue_monitor/task_progress/queue_ticket/codebuddy_resident/test_codebuddy_wakeup_hardening/test_dev748_qa_timeout_alignment） |
| P2 | worktree A1 常量（qa/ttl） | `qa 7200 7200 7200` / `ttl 7200 7200`（rc=0） |
| P3 | worktree A2 新增测试 | `6 passed`（rc=0） |
| P4 | worktree A2-regress（`-k 'not live_claim_blocks_second_wakeup'`） | `26 passed, 1 deselected`（rc=0） |
| P5 | worktree `git status --short` | 5 M + 1 ??，恰为本单 6 文件，无越界改动 |
| P6 | R2/R3 greps | `time.time() - 3600`=0；`qm.HEARTBEAT_TTL_S + 60`=3；`def test_`=27；cooldown 仅注释出现 |
| P7 | E1–E9 证据复算 | 9/9 产物存在、大小、MD5、mtime 全一致 |
| P8 | patch 对基线 `5dabc49e` `git apply --check` | rc=0（复核报告 E2 复现） |

说明：worktree 内 pytest 由 `.venv` 解析路径差异产生 `<frozen site>` 的 sys.prefix 告警（因 worktree 内 `../../.venv` 绝对解析），不影响 rc 与用例结果；与 QA E4/E5 记录一致。

## 四、判据抽核（对照 C1–C10 / R1–R3）

- **C1 对象完整**：DEV-748 交付 6 文件 + patch 全在复核范围；worktree 与 patch 结果一致（P1/P5）✅
- **C2 双基线注记**：patch 基于 `5dabc49e`（e4445aab 父），HEAD 已含 2 文件同改动；E2 同时给基线与 HEAD 单文件口径 ✅（PM 粗评亦复现）
- **C3 测试样例**：新增 6 例全过；`test_c3_live_claim_blocks_second_wakeup` 为 PM-1799/SYS-11 并行配置导致的**基线既有失败**（5dabc49e 原样，与交付无关），派单 §三 明确用 `-k` 排除 ✅
- **C4 patch 可复算**：E2 patch 逐行复算 rc=0 ✅（P8）
- **C5 边界不变**：>TTL 拒 / ≤TTL 且未过期过 / 已过期租约拒（E5/P3）✅
- **C6 只读纪律**：worktree 内 `git status` 仅本单 6 文件，无其他写入（P5）✅
- **C7 回归范围**：26 passed（含 PM-1824 #511 常数测试）✅（P4）
- **C8 基线失败登记**：§六 已如实登记既有 1 例失败 ✅
- **C9 远程 HEAD**：QA 复核时 d19048f8；PM 复核时已推进至 `cb3a4632`（SL-502 守门人提交），不影响判据；DEV-748 闭环以当前 HEAD 为准 ✅
- **C10 证据可复算**：9/9 证据复算 OK（P7）✅
- **R1/R2/R3**：角色超时仅三处 qa 3600→7200、其他角色与 oneshot/LEASE_HOURS 不变；cooldown 未改；3 处过期模拟改 TTL 相对 ✅

## 五、非阻断 caveat

1. 报告 §五 提及 A2-regress 合跑口径 26 例；DEV-748 报告 §五 叙述写「32 passed」系合跑 4 文件（E6）之口径，两者不冲突，勿作阻塞；结案口径采用 26（加 excluded 1）。
2. QA 报告 §八 引用 `.worktrees/DS-DEV-748-R11` 绝对路径为当次执行原文；form_precheck 5/5 提示「路径范围」非阻断，不代改交付件。
3. `test_c3_live_claim_blocks_second_wakeup` 1 例失败为基线既有（PM-1799/SYS-11 并行配置），与交付无关，已登记，不阻塞。

## 六、五步推进

accept（2027-01-01 22:0x）→ review PASS_WITH_CAVEAT → r11（报告 PASS）→ test-review 结案 → `sign close --who pm`（同时结案 DEV-748）。证据：`虚拟团队/流转/_evidence/PM-1827-DS-QA-391-粗评亲跑/`。
