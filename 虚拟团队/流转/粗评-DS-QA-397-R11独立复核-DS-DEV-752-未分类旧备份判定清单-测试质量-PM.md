# 粗评：DS-QA-397 · R11 独立复核 DS-DEV-752 未分类旧备份判定清单（PM 亲跑）

- 单号：DS-QA-397｜索引 #802｜派单回合 PM-1838｜粗评回合 PM-1842（2027-01-02）｜承接角色：测试/质量｜粗评人：PM
- 交付：outbox `DS-QA-397.2`（attempt 2）｜被复核单：DS-DEV-752（#798）
- 结论：**PASS（阻塞 0）**；复核报告 `结论：PASS（阻塞 0；C1–C8 全部通过，亲跑复算与交付结论一致）` 经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | outbox 复核报告 18,798 B / `c06bdbf42c99e2ce14d950fddf61e14c`，与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| evidence_precheck | 放行：Evidence Matrix 逐项产物/size/MD5/rc 机检通过（无提示） | ✅ |
| 结论行 | 行首 `结论：PASS`（闸门取式兼容） | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | 七列 E0–E8 + `解释器` 行在位 | ✅ |

## 二、PM 亲跑（独立抽查）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 被复核件指纹 | outbox 交付 `99dc1868…`、patch `32d31c5a…`、DONE `ae4ff5a8…`、流转盘点报告 `71914e36…` 实测与报告头部声明逐项一致 | ✅ |
| 2 | du -sb 复核 | `data/backup_dsde264` = 28,135,940,278 B，与交付/QA E2 一致 | ✅ |
| 3 | 重复副本 MD5 复核 | `data/backup_milestone/*.db` MD5 = `cf04045bb9b029969adee61affca4a11`（与 backup_dsde264/BACKUP_MD5.txt 同值），跨目录重复副本主张成立 | ✅ |
| 4 | 复核证据留档 | `_evidence/DS-QA-397-R11/` 在位（E0–E8：du_stat、backup_guard_dryrun、md5_dup、zero_write、report_reconcile 等） | ✅ |

## 三、Caveats（不阻断）

1. 复核基线 a8e2b81e（声明基线）+ 自证当前 HEAD 01404b0f 已含同内容盘点报告，入库后状态自洽。
2. QA 只读合规：未删/移动任何 data/ 文件、未跑 `--apply`、未写库（E6 zero_write 证据）。
3. 处置仍属后续立项：本复核只判定「判定清单」成立，不构成清理执行授权；milestone 快照去留仍待 PM 策略裁定（PM-1838 caveat ② 不变）。
4. 证据留档：`虚拟团队/流转/_evidence/DS-QA-397-R11/`。
