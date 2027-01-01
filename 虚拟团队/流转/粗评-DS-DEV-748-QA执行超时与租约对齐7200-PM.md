# 粗评：DS-DEV-748 · QA 执行超时/心跳窗口与租约对齐 7200（attempt 1）· PM

> 评审人 PM（系统线）｜回合 PM-1826｜日期 2027-01-01｜评审对象：`虚拟团队/流转/_queue/outbox/DS-DEV-748.1/交付-DS-DEV-748-QA执行超时与租约对齐7200-开发.md`（10,699 B / MD5 `72babada913db049d12de97fa3ec4fa5`）+ patch（12,484 B / MD5 `2c003d5622583a020d17a20fbecd5024`）

## 一、结论

**PASS（带 2 条非阻断 caveat）**。6 判据（A1–A3 + R1–R3）全部亲跑复现通过；工作区剩余 diff 与 patch 声明逐行核对一致；无阻塞问题。

## 二、PM 亲跑证据（不信自报，全部实跑）

证据目录：`虚拟团队/流转/_evidence/PM-1826-DS-DEV-748-粗评亲跑/`

| E 项 | 命令 | 结果 | rc |
|---|---|---|---|
| E0 | `.venv/bin/python -V` | Python 3.14.10 | 0 |
| E1 | 常量打印（queue_monitor/task_progress/queue_ticket/codebuddy_resident） | `qa 7200 7200 7200`、`ttl 7200 7200`、`others 7200 7200 1800 3600 3600 3600 7200 7200 1800 lease 2.0` | 0 |
| E2 | pytest `test_dev748_qa_timeout_alignment.py` | `6 passed`（交付同） | 0 |
| E3 | pytest `test_codebuddy_wakeup_hardening.py -k 'not live_claim_blocks_second_wakeup'` | `26 passed, 1 deselected`（27 函数全收集） | 0 |
| E4 | `_lease_active` 三边界 | `age3700 True / agedead False / leaseexp False` | 0 |
| E5 | 其他角色/租约/oneshot 断言 | `R1_OK`（dev/de 7200、ar 1800、pm/guardian/supervisor 3600；LEASE_HOURS=2.0；DEFAULT_MAX_RUNTIME_S=7200.0） | 0 |
| E6 | 两测试文件合跑 `-k 'not live_claim_blocks_second_wakeup'` | `32 passed, 1 deselected` | 0 |
| E7 | R3 计数 grep | `time.time() - 3600` = 0、`qm.HEARTBEAT_TTL_S + 60` = 3、`def test_` = 27 | 0 |
| E8 | `git diff -- scripts/queue_monitor.py` + cooldown 行 | diff 空（cooldown 不波及）；cooldown 注释/参数行在位 | 0 |
| — | patch 对 HEAD 基线 `git apply --check`（/tmp 隔离导出树） | 2 文件失败（见 caveat-2）；其余 4 文件上下文可定位 | — |
| — | 工作区剩余 diff 逐行核对 | `task_progress.py` 1 行（qa 7200）、`queue_ticket.py` 1 行（TTL 7200）、`test_codebuddy_wakeup_hardening.py` 恰 3 处 `time.time() - 3600` → `qm.HEARTBEAT_TTL_S + 60`（341/359/368 行，未删方法未削断言）；与 patch/交付声明一致 | — |

## 三、Caveat（非阻断，随单流转）

1. **A2-regress 摘要标注口径混淆**：交付件 §五 把「32 passed」标在 `test_codebuddy_wakeup_hardening.py` 单文件行下，实为两文件合跑合计（6+26=32）；单跑该文件为 `26 passed, 1 deselected`。数字吻合、结论不变，后续类似摘要应写明口径。
2. **并行会话已提前入库 2/4 运行时文件**：提交 `e4445aab`（并行 PM-1823 批次）已包含 `queue_monitor.py`（qa 7200 + HEARTBEAT_TTL_S 7200，第 53/1621 行）与 `codebuddy_resident.py`（qa 7200，第 55 行）→ 748 patch 对现 HEAD 这两文件不再可套用（apply --check 失败于这两文件）；内容经 E1/E5 亲跑验证与交付声明一致。**结案提交须按派单 §五 逐文件点名**：剩余未提交 4 文件（`scripts/task_progress.py`、`scripts/queue_ticket.py`、`orchestrator/v1/tests/test_codebuddy_wakeup_hardening.py`、`orchestrator/v1/tests/test_dev748_qa_timeout_alignment.py`（untracked））+ 禁碰工作区其他在办单改动（dev715/dev721/done_stage_352/receipt_lifecycle 等测试文件）。

## 四、三必答核对

- 数据口径：不写库、不碰 `data/`、无生产 `_queue/state` 写入（tempfile 沙箱 + mock Popen）——与亲跑观察一致。
- 指标来源：判据均来自实跑输出，证据矩阵 8 行由 `evidence_gen.py` 生成（含解释器行），留存 `_evidence/DS-DEV-748/`（同步副本与 outbox 一致）。
- 未成交声明：配置常量对齐 + 单测，无交易执行。

## 五、产品价值与放行

修复 SL-499 观察的机制缺陷：qa 执行会话 3600s 被误杀回收（R11 曾中招），现与 2h 票租约对齐；心跳窗口三处（monitor/ticket/TTL 相对化测试）同窗，消除「只改超时不改 TTL → 假死窗口平移」耦合缺陷。放行派 R11 独立复核（DS-QA-391，#790）。

## 六、形式代改登记（PM-1827，依 05-公共条款 §十五.2）

- 项：交付件头部缺 `> **patch**：\`…\`` 字段（06-协议格式 §交付件「patch 路径 + MD5（有代码必填）」），导致 `scripts/close_release.py` 解析不到 patch 声明集、漏检源码入库。
- 补：交付件头部（派单件行下）插入 1 行 `> **patch**：\`虚拟团队/流转/patch-DS-DEV-748-QA执行超时与租约对齐7200.patch\`（12,484 B / MD5 2c003d5622583a020d17a20fbecd5024）`。
- 改前：10,699 B / MD5 72babada913db049d12de97fa3ec4fa5；改后：10,845 B / MD5 694e432072a25b6dce585c73d0d5c5ee。
- 未改动任何证据数字与实质内容；outbox 封存原件保持原样（MD5 72babada…）。
