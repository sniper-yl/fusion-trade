# 粗评：DS-QA-395 · R11 独立复核 DS-DE-302 分钟线历史库典型查询耗时实测（PM 亲跑）

- 单号：DS-QA-395｜索引 #800｜派单回合 PM-1837｜粗评回合 PM-1840（2027-01-02）｜承接角色：测试/质量｜粗评人：PM
- 交付：outbox `DS-QA-395.2`（attempt 2；attempt 1 off_state:inbox 作废，PM-1836/PM-1837 已登记）｜被复核单：DS-DE-302（#796）
- 结论：**PASS（阻塞 0）**；复核报告 `结论：PASS（阻塞 0；C1–C8 全部通过，亲跑复算与交付结论一致）` 经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | outbox 复核报告 19,124 B / `c9de747ba43eee7865df9da526180e7d`，与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| evidence_precheck | 放行：Evidence Matrix 逐项产物/size/MD5/rc 机检通过 | ✅ |
| 结论行 | 行首 `结论：PASS`（闸门取式兼容） | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | 七列 + `解释器` 行在位 | ✅ |

## 二、PM 亲跑（独立抽查）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 被复核件指纹 | outbox `DS-DE-302.1/交付-…md` MD5 `a338a5c3b62e3626bce9d08fab380ba3`、粗评 `f4da917b83c6170b5a5bf36600bad708`，与报告头部声明一致 | ✅ |
| 2 | 分钟线库零写库 | `data/store_str_minute_history.db` stat = 104,071,122,944 B / mtime 1798708015，与 PM-1837 粗评亲跑基线完全一致（未被触碰） | ✅ |
| 3 | 复核证据留档 | `虚拟团队/流转/_evidence/DS-QA-395-R11/` 在位（E0–E6+、E2_db_rerun 原始/解析双份、E3 执行计划） | ✅ |

## 三、Caveats（不阻断）

1. 派单 §四 outbox 路径写 `DS-QA-395.1`，实际 attempt 2 交付——attempt 1 作废事件（PM-1836/1837 已登记）所致，QA 按实际票面交付，不阻断。
2. 复核基线用交付声明基线 f5e81484 干净导出（/tmp/qa395-base 已清理），并自证当前 HEAD（1ec63300）上实测报告与 patch 产物逐字节一致——入库后状态自洽。
3. QA 只读合规：分钟线库全程 `mode=ro` URI，重跑产物落 `_evidence/DS-QA-395-R11/`，未覆写 outbox 原件。
4. 证据留档：`虚拟团队/流转/_evidence/DS-QA-395-R11/`。
