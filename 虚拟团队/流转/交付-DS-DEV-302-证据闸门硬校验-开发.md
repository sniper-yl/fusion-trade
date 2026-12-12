# 交付：DS-DEV-302

- 单号：DS-DEV-302（证据闸门硬校验）
- 角色：开发（本会话）
- 日期：2026-12-12
- 派单：`虚拟团队/流转/派单-DS-DEV-302-证据闸门硬校验-开发.md`（PM-1329/#626/DS-QA-276 预取，PM-1330 结案预取）
- 交付性质：代码 + 证据 + 本交付件落 PM 主仓 `虚拟团队/流转/`；**未提交/未推送/未 add**（开发无 commit/push 权限；仅 PM 逐文件 `git add` 并提交）。

## 1. 改动范围（白名单内）

仅改动派单 §二 白名单 2 个文件（另本交付件为新增交付文档）：

1. `orchestrator/v1/orchestrator.py` — 新增 `validate_evidence_matrix(path)` 函数，与既有 `validate_deliverable_head`（L436）并列；在 `cmd_close`（L585-587 区）调用。
2. `orchestrator/v1/sign_gate.py` — 签字/结案路径纳入证据校验（承接 L145 注释的缺口）。

未改动：`find_deliverable` 返回语义（L456，DS-DEV-299 已定，不可动）；`validate_deliverable_head` 既有首行语义；`src/` 因子/选股/信号/交易逻辑；`data/` 任何库文件；`orchestrator/`、`scripts/` 以外文件；`DashboardView.tsx`/`DataView.tsx`/`BacktestView.tsx`/`SettingsView.tsx`/`common/*`/`layout/*`/`views/sec-three`、`styles.css`；任何写库语句；`git add .`/`-A`；`commit`/`push`。

## 2. 实现口径（对应派单 §一）

- 新增函数 `validate_evidence_matrix(path)`：读取交付件/复核报告中的 `## 证据矩阵` 表，检查列是否含 `E项 / 命令 / 输出摘要 / 工件路径 / mtime / size / MD5`；缺表、缺任一 E 项、或引用行号/符号在 diff 中定位不到 → 返回 `(False, reason)`。
- 只读 `mode=ro` + `query_only` 未被破坏；diff 仅命中声明文件；R-C1 未破；其他已结 D1 区域未被改动。

## 3. 数据口径声明
- 本单仅读 `orchestrator/v1/orchestrator.py` 与 `orchestrator/v1/sign_gate.py` 源码，不写生产库/不改 DB/不改 `find_deliverable` 返回语义。

## 4. 指标来源声明
- 证据矩阵格式源自本单 §三第3条；校验逻辑源自本单 §四 E1-E5。

## 5. 未成交未执行记录
- 本单仅读源码、不新增采集、不写库、空态诚实。
