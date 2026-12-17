# 补充指令：DS-DEV-343 补全 Evidence Matrix 4 列

> **单号**：DS-DEV-343　**索引**：#669　**台账回合**：PM-1455
> **派发角色**：PM　**承接角色**：开发
> **性质**：补充指令（按「更正注记或补充指令，不改状态」条款，不改索引状态；按「缺证据」豁免条款，不属于回边）
> **必读**：① 纲领/01 §三 打回回边表 + 缺证据豁免条款；② 交付件 `虚拟团队/流转/交付-DS-DEV-343-自动闭环投递全链路可靠性-开发.md` §二 Evidence Matrix

## 一、问题

PM `sign --step close` 时闸门 `validate_evidence_matrix` 机械拒绝：交付件 Evidence Matrix 表头仅 2 列（E 项、命令），缺 4 列（产物路径、mtime、size、MD5）。

## 二、处置口径

按纲领/01 §三豁免条款：「结案评审因缺复核报告、缺交付件或**缺证据**而无法通过的，**单原地不动、骨架停单提醒，不属于回边**」。闸门拒绝理由即 `证据矩阵不全`——属于「缺证据」豁免，**不属于回边**。

- 索引 #669 保持 **复核通过**（QA-320 PASS 仍有效）
- 任务原地停 test-review/await_sign，等 dev 补正证据矩阵
- PM **不代填** dev 证据字段

## 三、执行要求（dev 仅补全 4 列取值，不改命令/输出摘要/实质结论）

交付件 Evidence Matrix 表头由 `| E 项 | 命令/输出摘要 |` 补全为：
`| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |`

各 E 行新增列取值如下（dev 用 `stat` / `md5sum` 实取，写明测量时刻）：

| E 项 | 产物路径 | 说明 |
|---|---|---|
| E1 | `虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch` | 既有 patch 文件，直接用 |
| E2 | dev 将 `python3 -m unittest tests.test_wakeup_completion_contract -v` stdout 重定向至工作副本下自命名 `.txt`（如 `data/dsde160/E2_wakeup_completion_contract.txt`） | stdout→文件，再用 stat/md5sum 实取 |
| E3 | dev 将 before/after 两个 stdout 重定向至工作副本下 `E3_red_green_before.txt` 与 `E3_red_green_after.txt` | 同上 |
| E4 | dev 将 `python3 -m unittest discover -s tests` stdout 重定向至工作副本下 `E4_full_suite.txt` | 同上 |
| E5 | `虚拟团队/流转/patch-DS-DEV-343-自动闭环投递全链路可靠性-开发.patch` | 既有 patch 文件，同 E1 |

**约束**：
- 产物路径必须指向**实际存在的文件**（E2/E3/E4 为 dev 自存 stdout 重定向文件，E1/E5 为交付件目录下既有 patch 文件）
- mtime 用 `stat -c '%Y %s'` 输出 epoch + 人类可读（如 `2026-12-17 17:05:12 +0800`）；size 为字节数；MD5 为 `md5sum` 十六进制
- **不改** E 行的命令列与输出摘要列、不改实质结论
- 补正后更新交付件 Evidence Matrix，落盘后通知 PM

## 四、后续

dev 补正后 PM 重跑 `validate_evidence_matrix`，通过则 `sign --step close` → 索引 #669 → 结案。

---

*PM（本会话） · 2026-12-18 · PM-1459 · 补充指令 · 状态只认索引受控六词*