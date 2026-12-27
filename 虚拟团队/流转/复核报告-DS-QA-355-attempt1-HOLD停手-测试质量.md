# 复核报告：DS-QA-355 · R11 独立复核 DS-DEV-718 接缝 A 收口（manifest 按角色 `DOC_GLOB`）

> **结论：HOLD（停手回报，未进入实质复核）** —— 派单 §一 第 2 项明定「**先复算 MD5，不符即停手回报**」；
> 本次复算：派单登记的**五项取件指纹（件 2/3/4/5/R7 patch）逐项与磁盘现状不符**，且派单记载的尺寸在仓库内不存在任何对应副本。
> 按该明文指令，本会话**未**对 DS-DEV-718 的代码 / patch / 测试作 PASS·FAIL 判定，也不代替 PM 裁决指纹漂移成因。
>
> - 单号 `DS-QA-355`｜索引 #728｜票 `_queue/claimed/qa/DS-QA-355.1.md`（attempt=1，claimant=pid-414116）
> - 角色：测试/质量（QA）｜性质：R11 独立复核（纯只读：未写库、未改码、未 commit、未碰 `data/`）
> - 被复核单：DS-DEV-718（#723）attempt 1｜派单回合 PM-1665（2026-12-27 19:45）
> - 复核回合：2026-12-27（本会话），基线 HEAD `9cd2fd0`（只读核，未 checkout、未 apply）

## §一 取件自检五要素（逐项复算，实测 vs 派单登记）

| # | 件 | 派单登记（size / MD5） | 磁盘实测（size / MD5） | 判定 |
|---|---|---|---|---|
| 1 | 票 `_queue/claimed/qa/DS-QA-355.1.md` | attempt=1 | attempt=1，role=qa，stage=check，claimant=pid-414116 | 一致 |
| 2 | 交付件 `_queue/outbox/DS-DEV-718.1/交付-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.md` | 5,598 B / `c6205985d33c84776d7695466cdd7989` | **6,620 B / `16b0424ab157b47e020e809023af84f8`** | **不符（+1,022 B）** |
| 3 | patch `_queue/outbox/DS-DEV-718.1/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.patch` | 9,304 B / MD5 `6f266ae49ce3fc4b8c4ac51f9029c4c2`（**派单原文仅 31 位 hex，非合法 MD5**） | **12,617 B / `b695c0a412ce532e5fbd8f0b01c8d69b`** | **不符（尺寸 +3,313 B；登记值本身无效）** |
| 4 | 回执 `_queue/outbox/DS-DEV-718.1/DONE_DS-DEV-718.md` | 251 B / `5ff4fa7f7a583d356376e23a9f4d6461` | **251 B / `e9676c8c161e1253754a83867e9554ff`** | **不符（同长、内容不同）** |
| 5 | 证据件 `_evidence/DS-DEV-718/E1,E2,E3.txt` | 3 件 / 合计 4,781 B | 3 件 / 合计 **2,178 B**（1140+226+812）；目录实为 5 件 E1–E5，合计 2,937 B | **不符（尺寸口径 4,781 无对应）** |
| 5b | R7 说明 patch `_queue/outbox/DS-DEV-718.2-r7/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发-R7.patch` | 2,090 B / `be3e08b397b27efec9c278c49e9e1487` | **1,305 B / `be3e08b397b27efec9c278c49e9e1487`** | **尺寸不符 / MD5 相符** |

- 证据件与交付件 §四 表**内部自洽**：E1/E2 `98559e20…`/`4da8751e…` 两侧一致，E3 `7b19c9aa…` 与表内 size 812 一致。
  即「证据 ↔ 交付件」互相吻合，**不同之处在派单**——派单的五项登记值与磁盘现状（以及 `outbox/DS-DEV-718.1/.accepted_manifest.json` 的 seal 冻结值）是两套。
- `outbox/DS-DEV-718.1/.accepted_manifest.json` 冻结值：交付件 6620 / `16b0424a…`，patch 12617 / `b695c0a4…`，DONE 251。
  该清单由 seal 机械体检通过后原子写入（19:38），与本次实测**一致**；与派单登记值**不一致**。
- 仓库内不存在 5,598 B 的 DS-DEV-718 交付件副本（`find -size 5598c` 无 DS-DEV-718 命中），亦无 9,304 B 的该单 patch 副本。

## §二 停手理由与已排除的替代解释

1. 派单 §一 第 2 项为**显式硬指令**「不符即停手回报」，无「以现状为准」免责条款；本次第 2 项即不符，指令命中。
2. 不是「读错路径」：派单登记的路径逐字存在，只是**内容/尺寸与登记值不同**；outbox 下也无其它 DS-DEV-718 交付件副本。
3. 不是「seal 之后被改」的老化问题可以自证：交付件 mtime 19:37:54、patch 19:33:01、DONE 与 seal 冻结 19:38:02，均**早于**派单 19:45 下发；即派单登记值并非取自这两个落盘对象（否则 19:45 抄录时应与 19:38 冻结值一致）。
   进一步事实：粗评 §五（PM-1665 19:45）记载「PM 已按 R7 归一口径就地修复测试」，dev 侧另有 `DS-DEV-718.2-r7` 说明 patch（20:14 落盘）。指纹差异**很可能**源于「派单登记值摘自动工前的旧稿/预估稿，而 outbox 现件是 dev 重新定稿件」；但这只是可能，**本会话无权代替 PM 认定**该假设成立，也无法在不改码、不 apply 的只读约束下验证被复核对象的真实集合。
4. 若在指纹不符的情况下照旧跑 R11 探针，等于**复核一个未与派单绑定的对象**，后续 PM 结案引用的可能不是派单要复的那份件——这正是 R11「被复核件须先冻结」设计所要防的情形，故停手，不发 PASS/FAIL。

## §三 待 PM / dev 侧澄清的三点（供下一步，不构成对代码的判定）

1. **以哪份为准**：请 PM 明确 DS-DEV-718 交付件 / patch 的**权威副本**（现磁盘 6620/`16b0424a…` 与 12617/`b695c0a4…`，且有 seal 冻结），并**更正派单 §一 五项登记值**后重发/追补 DS-QA-355（本 attempt 已停手，需 attempt 2）。
2. **C-2 修复的归属与载体**：粗评 §五称「PM 就地修复测试文件」，R7 说明 patch 1,305 B 的 MD5 与派单登记**一致**、仅 size 登记不符——请明确 C-2 的落地是「PM 直接改工作区」还是「随 dev patch 入库」。这直接决定 attempt 2 的复核范围（是否含该测试）与基线。
3. **证据件编号口径 + 派单第 3 项 MD5 无效**：派单写「E1/E2/E3 三件 4,781 B」，磁盘为 E1–E5 五件 2,937 B；且第 3 项 patch MD5 只有 31 位 hex（合法值 32 位），说明派单 §一 的指纹段未经机械校验即落盘。建议 PM 在发单前对 §一 加一道 `stat`+`md5sum` 回填校验（可用 `queue_ticket.py` 的 `_artifact_manifest` 输出直接生成），避免 attempt 2 再次对不上。

## §四 本回合只读性声明（自约束实测）

- 未执行 `git apply` / `git checkout` / 未改任何受控文件；未写 `data/`；未 commit / 未 push。
- 仅新增本报告目录 `_queue/outbox/DS-QA-355.1/` 与本报告 + 回执（seal 生成），以及票的 claimed→outbox 位移（由 `scripts/queue_ticket.py` 自身完成）。

## §五 复现命令（本报告全部数据可机械复算）

```
$ cd 虚拟团队/流转 && stat -c '%s %n' _queue/outbox/DS-DEV-718.1/* _queue/outbox/DS-DEV-718.2-r7/*
$ cd 虚拟团队/流转 && md5sum _queue/outbox/DS-DEV-718.1/* _queue/outbox/DS-DEV-718.2-r7/*
$ cd 虚拟团队/流转 && cat _queue/outbox/DS-DEV-718.1/.accepted_manifest.json
$ cd 虚拟团队/流转/_evidence/DS-DEV-718 && stat -c '%s %n' *.txt && md5sum *.txt
$ find . -path ./.git -prune -o -type f -size 5598c -print   # 无 DS-DEV-718 命中
```

## Evidence Matrix（本回合派单指纹对拍实测）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `stat -c '%s %Y %n' _queue/outbox/DS-DEV-718.1/交付-…开发.md` | 6620 B，与派单登记 5598 不符 | 虚拟团队/流转/_queue/outbox/DS-DEV-718.1/交付-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.md | 1798371474 | 6620 | 16b0424ab157b47e020e809023af84f8 |
| E2 | `stat -c '%s %Y %n' _queue/outbox/DS-DEV-718.1/patch-…开发.patch` | 12617 B，与派单登记 9304 不符 | 虚拟团队/流转/_queue/outbox/DS-DEV-718.1/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发.patch | 1798371181 | 12617 | b695c0a412ce532e5fbd8f0b01c8d69b |
| E3 | `stat -c '%s %Y %n' _queue/outbox/DS-DEV-718.1/DONE_DS-DEV-718.md` | 251 B 同长、MD5 不同 | 虚拟团队/流转/_queue/outbox/DS-DEV-718.1/DONE_DS-DEV-718.md | 1798371482 | 251 | e9676c8c161e1253754a83867e9554ff |
| E4 | `cat _queue/outbox/DS-DEV-718.1/.accepted_manifest.json` | seal 冻结值 = 本次实测（6620/12617/251） | 虚拟团队/流转/_queue/outbox/DS-DEV-718.1/.accepted_manifest.json | 1798371482 | 367 | 81fbd05157320f382e75caf7caf2ac13 |
| E5 | `cd _queue/outbox/DS-DEV-718.2-r7 && stat/md5sum patch-…-R7.patch` | size 1305 ≠ 派单 2090；MD5 与派单一致 | 虚拟团队/流转/_queue/outbox/DS-DEV-718.2-r7/patch-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-开发-R7.patch | 1798373690 | 1305 | be3e08b397b27efec9c278c49e9e1487 |

## 数据口径声明

本回合不涉及任何行情 / 复权 / 因子数据读写；未打开 `data/` 下任何数据库，未执行 sqlite 查询；结论仅基于仓库内文本文件 metadata 与 MD5。

## 指标来源声明

所引「派单登记值」唯一来源 = `虚拟团队/流转/派单-DS-QA-355-独立复核-DS-DEV-718-接缝A收口-manifest按角色DOC_GLOB-测试质量.md` §一 第 2–5 项；
所引「磁盘实测值」唯一来源 = 本报告 §五 复现命令的实际输出（`stat` / `md5sum` / `find`），无第三方转述。

## 未成交·未执行记录声明

本回合**未执行**：`pytest` 任何用例（未对 DS-DEV-718 跑 R11 探针）、`git apply` / `git checkout` / `git commit` / `git push`、
`scripts/db_snapshot.py`、任何写库操作。上述「未执行」是**主动停手**结果，不是失败跳过；attempt 2 需在派单指纹更正后从头执行。