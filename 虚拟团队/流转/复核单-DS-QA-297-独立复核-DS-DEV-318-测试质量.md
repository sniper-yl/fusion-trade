# 派单：DS-QA-297 · 独立复核 DS-DEV-318（自流转适配层 M5：zcode_cli 迁移 + zcode_app 适配器）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-297（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（代码类 · 新增适配器 + 迁移 + loader 接线）
**上游**：DS-DEV-318（#646，PM-1359 派单；交付 2026-12-14 01:42）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md` + `流转/DS-DEV-318.patch`（MD5 `49a9ea74a0721c8fa4c7d3769e62e716`，48098 B）+ `data/dsdev318/`（19 项取证件，含 protocol-probe.log / test_zcode_adapters.log / git-diff.log 等）
- **PM 粗评结论**：PASS_WITH_CAVEAT（`流转/粗评-DS-DEV-318-自流转适配层M5-zcode适配器-PM.md`），C1–C4 非阻断项待你独立核
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**，结论必须附你自己重跑的命令与输出

## 二、判据（取源派单 §三-A / §三-B 原文）

### 正向门槛
- **E1** `zcode_cli` 投递成功：假 CLI 记录 argv → `ok=True, channel="zcode_cli"`；argv 含单号/任务单路径/阶段，不含判据/提示词正文。
- **E2** `zcode_cli` 不代写 DONE：跑完后 `sessions/*/DONE_*` 零新增；`grep -n "DONE_" zcode_cli.py` 零命中写入路径；`test_done_guard` 复跑通过。
- **E3** `zcode_cli` sessionNotFound 降级：假 CLI 输出 `proto.sessionNotFound` → `ok=False, retryable=False`；链上下一适配器被调用。
- **E4** `zcode_cli` 永久不可用：二进制不存在/非零退出/超时三种 → `retryable` 语义正确、无僵尸、无异常上抛。
- **E5** `zcode_app` 协议投递成功：假 app-server 按探明协议应答 → `ok=True`；附请求/响应序列原文。
- **E6** `zcode_app` 降级与升级信号：sessionNotFound → `retryable=False`；待批 → `probe().status=="needs_attention"`；崩溃/EOF → `ok=False, retryable=True`。
- **E7** loader 接线：`load_chain("dev")` 实例化出真实 `zcode_app`（非 `unimplemented:*`）；yaml 缺 `binary` → 落 `fs_queue`；非法配置仍告警。
- **E8** 回归：25 新用例 + 41 adapters 用例 + 显式套件；核心六文件 + `proto/` + `orchestrator.py` `git diff` 为空；平台专名仅允许出现在 `adapters/zcode_*.py`，绝对路径 grep 零命中。

### 反例门槛
- **R1** 假 CLI 非零退出 → `ok=False, retryable=True`；不抛异常；不留僵尸。
- **R2** 假 app-server 启动即崩 / 半截 JSON / EOF → `ok=False, retryable=True`；不抛异常；子进程收尸。
- **R3** 适配器尝试写 `DONE_*` 或改卡片 → 无此代码路径；`safeio` 守卫拒绝留痕。
- **R4** 超时（假 CLI sleep 超过 timeout）→ 按时终止、`ok=False`、`*.tmp`/子进程无残留。
- **R5** `agents.yaml` 损坏 / session 变量未注入 → 加载器降级 `fs_queue` + 告警；适配器实例化不崩。

## 三、必须独立实证（不采信自述）

1. 在**你自己的干净 worktree**（基线 `c0b5b8d`）`git apply --check` + `git apply` 本 patch，重跑 `tests.test_zcode_adapters`（预期 25 OK）、`tests.test_adapters`（预期 41 OK）、`test_done_guard`（预期 12 OK）。
2. **E5 独立实证**：用假 app-server（stdlib 脚本，按交付件 §四 探明协议应答）跑 `zcode_app` 投递，核请求/响应序列原文（无 `jsonrpc`、`resume→send`、反向请求须应答）。
3. **E7 独立实证**：注入 `FT_DEV_SESSION`+`ZCODE_BIN` 跑 `load_chain("dev")`，核首适配器为真实 `ZcodeAppAdapter`（非占位）、链结构 `zcode_app → fs_queue`；不注入 env 核降级落 `fs_queue` + 告警。
4. **C1 loader.py 行数超约束**：PM 粗评登记 `loader.py` diff +34/−8（42 行）超出派单「`_make` ≤15 行」约束，根因为抽出 `_adapter_class()` 动态导入辅助函数以满足「loader 内零平台专名」。请独立核 loader.py diff 行数与 `_make` 本体行数，判断是否属合理设计权衡、是否影响功能与零越权判据。
5. **C2 真实投递 E2E 缺证**：开发未向真实会话投递指针消息（活体 agent 副作用不可控），仅做只读探测。请独立核离线假 CLI / 假 app-server 是否覆盖 argv 四项、协议序列、降级、超时收尸；判断离线证据是否充分。
6. **C3 真实审批方法名未查证**：真实探明回合未观察到权限/审批类反向请求，审批分支仅由假服务按 `interaction/requestPermission` 验证。请独立核审批信号实现（关键词 + 状态集合 + pendingPermissions）是否合理。
7. **C4 基线既有失败**：`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden` 须在无 patch 基线复证同败，才可判「基线既有、非本单引入」。
8. **零越权核**：patch 内不得含核心六文件/`orchestrator.py`/`wakeup.py`/`adapters/{base,fs_queue,null}.py`/`proto/`/纲领/台账/真实索引/真实流水/策略线表改动；不得含 commit/push。
9. 逐条核 PM 登记的 C1–C4，确认是否非阻断。

## 四、约束

- 只读复核，**禁改交付代码**、禁 commit/push（结案批次由 PM 统一做）。
- 禁替开发补交付件；禁代写 DONE 回执；`复核报告-*.md` 是你唯一合法产出。
- 复核报告 mtime 必须晚于本复核单与交付件（R11.1）。

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-297-独立复核-DS-DEV-318-测试质量.md`，首屏含「产出会话：测试/质量」+ 复核对象 + 本复核单 + PASS/FAIL 结论
- 回执：`sessions/qa/DONE_DS-DEV-318.md`（front-matter：`task_id: DS-DEV-318` / `stage: test` / `role: qa`），由**执行方会话自己**落盘
- 结案评审（test-review/close）须对照本报告结论
