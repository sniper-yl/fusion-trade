# 复核单｜DS-QA-311（独立复核 DS-DEV-335）· 测试/质量

> **单号**：DS-QA-311 · **被复核单**：DS-DEV-335（#660，subagent 唤醒方案验证 A3）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-15 · **索引**：#660（待复核）· **台账**：PM-1399
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DEV-335-subagent唤醒方案验证-开发.md`（22:49:20，23827B，sha256 前 16 `52e9fffc5972284c`）
- 证据：`data/dsdev335/`（13 件非零：E1–E7 原始 JSON、R_static_retrieval.md、scripts/ 可复跑脚本副本、MANIFEST.txt sha256 登记；不入库）
- 派单：`虚拟团队/流转/派单-DS-DEV-335-subagent唤醒方案验证-开发.md`（PM-1398，基线 f0404ec）
- 粗评：`虚拟团队/流转/粗评-DS-DEV-335-subagent唤醒方案验证-PM.md`（PM-1399）
- 基线：`f0404ec`（交付时 HEAD `441ca08`，本单零代码改动）

## 二、PM 粗评结论（PM-1399，供 R11 参考，不替代独立复核）

**PASS 转待复核**。判据 1~6 全过：机制查证 6 已查证 + 2 待核如实分列；E1–E7 可归因实测（命门 E7 直证）；四维对比明确推荐「保留 334 + 可选混合」，否决改 subagent（协议级不可行：28 法无一能外部 spawn + `-32010` 只读守卫 + idle 不自发 spawn 三条独立否证）；不产 patch 与派单二选一逻辑自洽；观察期未扰自证在案。边界登记三处裁定不越界。两处 /tmp 遗留临时会话清退留结案处置。

## 三、R11 核验点（粗评移交 + 复核单要求）

1. **E7 命门归因复跑**：idle 顶层会话是否确实零自发 spawn（`A_idle_zero_spawn=true` 可复现）；B_send accepted 后回合起 → 子代理才出现的时序是否可归因（同会话前后对照）。可照跑 `data/dsdev335/scripts/`（全部只读或投无害探针）。
2. **`-32010` 只读守卫静态核验**：`zcode.cjs` 中 `Subagent sessions are read-only` 与三类 taskType 全封（`subagent_child`/`workflow_child`/`nested_workflow_child`）是否属实；E3 消息 12→12 零副作用是否成立。
3. **边界登记独立确认**：E1/E4（父=dev 自己回合内 spawn）、E2（外部只读 resume 无 send）、E3（对已结束探针子会话写尝试被协议挡下）三处 PM 裁定「不越界」是否同意；两处 /tmp 遗留临时会话清退建议是否成立。
4. **观察期未扰复验**：`state/violations.jsonl` md5（粗评时 `3c61a2f7…`）、crontab md5、`git status` 关键路径（adapters/tests/wakeup.py/advance.py/config/advance_cron.sh）实测。
5. **判据 1~6 对照派单 §三 逐项独立判定**：PASS / FAIL / 需补证三选一；待核 2 项（官方 docs 缺失、未外网检索）是否影响结论有效性给出明确判断。

## 四、报告要求与边界

- 亲跑核验，不采信 PM 粗评与 dev 自述；结论 **PASS / PASS_WITH_CAVEAT / FAIL** 三选一（FAIL 按纲领 01 §三⑤ 回边）。
- 报告落 `虚拟团队/流转/复核报告-DS-QA-311-独立复核-DS-DEV-335-测试质量.md`，台账自取 QA 线号（DS-QA-311）。
- 不判 gate、不结案、不改索引状态（QA 只复核，结案归 PM）。
- 本单零代码改动、无 patch；复核不含合入影响评估项。

📌 提示词见会话正文（场景 B · PM 正式派 R11）。

*PM（本会话） · 2026-12-15 · PM-1399 · DS-QA-311 复核单派发（R11 独立复核 DS-DEV-335）。*
