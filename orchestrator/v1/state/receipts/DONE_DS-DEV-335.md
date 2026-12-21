---
task_id: DS-DEV-335
role: dev
stage: check
---

# 完成回执：DS-DEV-335（check 阶段，角色 dev）

验证单，交付**报告 + 证据**，无代码改动、无 patch。

- 交付件：`虚拟团队/流转/交付-DS-DEV-335-subagent唤醒方案验证-开发.md`（sha256 `52e9fffc5972284c1cbbea319487bf9356aa876fbf421a19ab41306044c3232f`）
- 取证件：`data/dsdev335/`（17 件 + `MANIFEST.txt`，sha256 逐件登记；含 E1–E7 原始 JSON、`R_static_retrieval.md` 静态证据、5 个可复跑脚本副本）；不入库
- **不产出 `DS-DEV-335.patch`**：派单 §一.2.4/§三判据 4 为「可行给 PoC / 不可行给否定结论」二选一，实测判定 A3 作为唤醒方案**不可行**，条件不成立

## 结论（三句话）

1. **ZCode 确有 subagent**：`Agent` 工具（`subagent_type`）+ 动态工作流（`CreateWorkflow/AmendWorkflow/FillWorkflowHole`，默认 `--workflow-mode disabled`）+ 会话工具族。
2. **但 subagent 不能更好解决「投而不醒」，也不能当常驻 worker**：三条独立否证 —— ① 28 条协议方法里无任何 spawn 入口，全库唯一创建点 `taskType:"subagent_child"` 在运行中的 agent loop 内（E7 同会话实证：idle 态 0/20/40s 采样恒 `revision=0/children=[]`，投一条起回合后 10s 内即出子记录，**回合在前、spawn 在后**）；② 子会话对外部投递一律 `-32010 Subagent sessions are read-only`（E3、E5 两次独立复现；源码守卫 `kse()` 连 `workflow_child`/`nested_workflow_child` 一起封）；③ cron/wakeup 是外部进程，不是任何会话的父，用不上「父回合内 spawn/续命」这条路。
3. **推荐：保留 334**，subagent 仅限「角色会话回合内并行加速、交付归属仍在本体」的混合用法；明确否决「改 subagent」。附带对照实证：顶层角色会话**可被跨进程唤醒并驱动**（E6：A 进程 create+跑一轮后 kill，B 全新 app-server `resume` 成功、`send` 后消息 7→9、`updatedAt` 跳动）。

## 判据自查

判据 1–6 逐项 ☑（交付件 §六）。其中判据 1 有 2 项如实标「未查证·待核」（官方 `docs/dynamic-workflow/*` 磁盘不存在；`--workflow-mode` 启用态未实测），不影响总结论。

## 边界与副作用自证

- 观察期不扰：`violations.jsonl` md5 前后一致 `3c61a2f7efe2285a064bee41d5c9a9dc`；`adapters/`、`tests/`、`wakeup.py`、`advance.py`、`config/`、`scripts/advance_cron.sh` 全部零改动（`git status --porcelain` 空）；crontab 未动（md5 `21ab7aa813d8483f832b0769080b4f47`）；`state/agents_runtime.json` 未改（md5 `a54b638da058cc25063a39a03be2b900`）
- 实验任务一律无害探针，未投递真实业务任务、未派单、未写库、未连任何生产库
- 主动登记（请 R11/PM 裁定是否越界）：E1/E4 在本 dev 会话自己回合内用 `Agent`/`SendMessage`；E2 对 dev 会话做只读 `session/subagents`/`resume`；E3 对自己派生的子会话发起一次被拒的 `session/send`（实测零状态变化）。E5/E6/E7 全在 `/tmp` 独立工作区新建会话内完成，未碰 PM/QA 会话
- 副作用：共享会话存储留下 2 个临时顶层探针会话 `sess_a26da872-15bb-406a-b185-48d9e12220fb`、`sess_736ea454-3cd8-4327-b97c-e7197290b65e`（工作区 `/tmp/ft335-e5-*`、`/tmp/ft335-e6-zs7epjv_`），无业务内容；清退由 PM 定点执行，本单未自行 `session/close`
- 未 commit、未 push、未写复核报告、未判 gate；索引 #660 状态列由 PM 推进

取号提示：预取 PM-1398 已被派单回合本身占用，结案请按台账水位取 PM-1399 或新号。

本回执由执行方开发会话落盘，供骨架 advance 销 hold 卡；不代表 R11 复核结论、不判 gate。
