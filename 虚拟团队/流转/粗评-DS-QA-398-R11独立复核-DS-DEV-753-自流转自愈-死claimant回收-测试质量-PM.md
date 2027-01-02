# 粗评：DS-QA-398 · R11 独立复核 DS-DEV-753 自流转自愈 1/2 死 claimant 回收（PM 亲跑）

- 单号：DS-QA-398｜索引 #804｜派单回合 PM-1844｜粗评回合 PM-1845（2027-01-02）｜承接角色：测试/质量｜粗评人：PM
- 交付：outbox `DS-QA-398.1`（attempt 1）｜被复核单：DS-DEV-753（#803）
- 结论：**PASS（阻塞 0）**；复核报告 `结论：PASS——C1–C8 阻塞判据全通过、R1–R3 反例无违反、粗评 4 条 caveat 复核成立且均非阻断；父单交付可采信` 经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 复核报告 11,885 B / `13e2500c40f3ef866c50e56ed1d0d371`，与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| evidence_precheck | 放行：矩阵逐项产物/size/MD5/rc 机检通过（无提示） | ✅ |
| 结论行 | 行首 `结论：PASS`（闸门取式兼容） | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | 七列 E0–E10 + `解释器` 行在位 | ✅ |

## 二、PM 亲跑（独立抽查）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 被复核件指纹 | outbox 交付 `60efed0d…`、patch `ad6f9b2d…`、DONE `deec43ff…`、流转交付 `bbb7a7d3…`、粗评 `66da752f…` 实测与报告 §一 6/6 一致 | ✅ |
| 2 | hunk 分离口径复核 | patch 全文 `^@@` 计 6（queue_monitor 5 + 新测试文件 1），与 QA E2/E10「patch 5 hunk vs 工作区 8 hunk、多 3 属他单且零重叠」口径一致——结案 `git apply --cached` 只入本单 hunk 的依据成立 | ✅ |
| 3 | 复核证据留档 | `_evidence/DS-QA-398-R11/` 20 件在位（E0–E10 + 独立脚本 e1–e10） | ✅ |

## 三、Caveats（不阻断）

1. QA 复核基线用当时 HEAD `8e1b52fa`，patch 对该基线与更早基线均可干净应用（QA E2 实测）；工作区混入的他单 3 hunk 已由 E10 证实与 patch 零重叠，分离依据充分。
2. QA 观察项：`RESIDENT_CLAIMANT_RE` 角色备选集为 `qt.ROLES` 无害超集（多出 guardian/supervisor/pm 等），不影响正确性。
3. QA 只读合规：父单 6 件 G-4 原件复核前后 MD5 不变（R1 自证），重跑产物全落 `_evidence/DS-QA-398-R11/`。
4. 证据留档：`虚拟团队/流转/_evidence/DS-QA-398-R11/`。
