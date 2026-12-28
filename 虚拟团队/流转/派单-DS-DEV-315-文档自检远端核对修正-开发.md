# 派单：DS-DEV-315 · 文档自检的远端核对修正（本机识别 + Gitea 镜像状态读取）· 开发

> **单号** DS-DEV-315｜**索引** #642｜**派单回合** PM-1696（2026-12-29 00:05）
> **承接角色**：开发｜**优先级** P2｜**基线**：master `d93f942`（后续漂移以施工时 HEAD 为准）
> **前置**：用户 2026-12-29「暂缓具备条件的皆启动并执行」点名启动；只读凭据已到位（PM-1346）。

## §零 前置状态核实表

| 核查项 | 核查结果 | 核查人/时间 |
|---|---|---|
| 白名单 | 否（非白名单任务） | PM / PM-1696 |
| 索引实行 | #642 暂缓 → 本回合已派发 | PM / PM-1696 |
| 台账最近回合 | PM-1695；PM-1346 登记凭据到位 | PM / PM-1696 |
| 交付件 mtime | 本派单落盘时；仓内无 DS-DEV-315 交付件 | PM / PM-1696 |
| 三源一致 | 索引 + 台账 + 本件一致；`pre_dispatch_check.sh DS-DEV-315` 通过 | PM / PM-1696 |

## §一 目标与判据

修正 `scripts/doc_maintenance_check.py` 第 4 项「备份与 git 同步」的远端核对恒失败问题：

1. **本机识别后直接本地核对**：识别当前主机即 `--with-remote` 指向的 Ubuntu 目标（`REMOTE_DIR` 与 `ROOT` 同一目录，或 hostname/IP 与 `REMOTE_HOST` 匹配；允许 `FT_DOC_LOCAL=1` 显式标注），此时直接本地执行 `git rev-parse --short HEAD` + `git status --porcelain | head -3`，不再走 ssh 到本机；输出明确标注「本机识别…直接本地核对」，状态不因此升 WARN/FAIL。
2. **新增 Gitea 镜像状态读取**：优先读环境变量 `GITEA_TOKEN`，否则只读 `~/.config/fusiontrade/gitea.env`（40 位 raw token 或 `KEY=` 格式；按用户 PM-1346 豁免仅限读取该文件本身，文件在仓库外、不得入库、不得打印/写台账）。通过 `http://172.18.56.210:3000/api/v1/repos/admin/fusion-trade`（可 `FT_GITEA_API` 覆盖）只读查仓库信息与默认分支 HEAD；无凭据或不可达时输出「未核对」并维持 INFO，**不判失败/不升 WARN**；任何输出禁泄露 token。
3. **只读性不变**：脚本仍绝不修改任何文件、不写库；既有 1–5 项检查逻辑与退出码口径不变。

## §二 验收门槛

- A：`python scripts/doc_maintenance_check.py --with-remote` 在本机跑通，不再出现 ssh 自连恒失败；状态与本地 HEAD/工作区一致，Gitea 镜像状态行在位（或「未核对」）。
- B：无 `GITEA_TOKEN` 且凭据文件不可用时输出「未核对」，状态不升 WARN/FAIL。
- C：凭据文件读取仅环境变量或 `~/.config/fusiontrade/gitea.env`，token 不出现于 stdout/日志/交付件/台账/git。
- D：新增/更新独立单测覆盖本机识别、本地核对、镜读取、无凭据降级、token 不外泄；全仓 pytest 无新增 FAILED。
- E：Evidence Matrix 七列实值与三必答齐；patch 仅本单白名单文件，clean HEAD apply rc=0。

## §三 执行约束与白名单

- **仅准改**：`scripts/doc_maintenance_check.py` 与新增测试 `orchestrator/v1/tests/test_dev315_doc_remote_check.py`。
- 禁改：台账本体、索引本体、`data/`、`虚拟团队/纲领/`、其他脚本与既有测试；禁接生产库、联网写操作、真实调度、Git 暂存/提交/推送。
- 交付落点：`虚拟团队/流转/_queue/outbox/DS-DEV-315.1/`，`交付-DS-DEV-315-文档自检远端核对修正-开发.md` + `patch-DS-DEV-315-...patch` + E1–E5 实算证据 + seal 自动 DONE。

## §四 后续流程与 §十 锁定

- 交付 → PM 受理粗评 → R11 独立复核（预取 **DS-QA-361**，通过粗评后立行派发）→ 结案评审 → PM 逐文件点名提交；禁 `git add .` / `git add -A`。
- ① 归属线：协调线（PM）；② 预取结案编号：按取号规则（当前 PM-1695 水位，取号以结案时为准）；③ 结案判据：A–E 全过且 R11 PASS；④ 交付物边界：本派单 §三白名单 2 文件 + outbox 证据件。

*PM · PM-1696 · 派单 DS-DEV-315*
