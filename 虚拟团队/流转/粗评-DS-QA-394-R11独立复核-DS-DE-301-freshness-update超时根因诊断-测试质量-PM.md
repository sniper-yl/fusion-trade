# 粗评：DS-QA-394 · R11 独立复核 DS-DE-301 freshness-update 超时根因诊断（PM 亲跑）

- 单号：DS-QA-394｜索引 #799｜派单回合 PM-1835｜粗评回合 PM-1839（2027-01-02）｜承接角色：测试/质量｜粗评人：PM
- 交付：outbox `DS-QA-394.2`（attempt 2；attempt 1 被 monitor `off_state:inbox` 作废，PM-1836 已登记）｜被复核单：DS-DE-301（#795）
- 结论：**PASS（阻塞 0）**；复核报告首行 `结论：PASS（阻塞 0；C1–C8 全部通过，亲跑复算与交付结论一致）` 经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | outbox 复核报告 16,077 B / `a423bfcfa266046f81c3e5fcf0b2c5f2`，与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| evidence_precheck | 放行：Evidence Matrix 逐项产物/size/MD5/rc 机检通过 | ✅ |
| 结论行 | 行首 `结论：PASS`（无前缀字，闸门取式兼容） | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | 七列 E0–E13 + `解释器` 行在位 | ✅ |

## 二、PM 亲跑（独立抽查）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 被复核件指纹（E1） | outbox `DS-DE-301.1/交付-…md` MD5 `e34ce21b6cf86e25239d3d9aa7e50645`，与报告 E1 及派单 G-4 一致 | ✅ |
| 2 | 诊断报告（E12） | 流转根 `诊断报告-DS-DE-301-freshness-update超时根因-数据工程.md` MD5 `e5b26026f46c351e037659c80b6c869b`，与报告 C2/E12 一致 | ✅ |
| 3 | 生产库 stat（E11） | `data/fusiontrader.db` = 9,378,918,400 B / mtime 1798806803，与报告 E11「零写库」声明一致 | ✅ |
| 4 | 复核证据留档 | `虚拟团队/流转/_evidence/DS-QA-394-R11/` 在位：commands.json + E0–E13 + E_crontab_now / E_dbstat_now / E_journal_replay / E_probeA/B_replay | ✅ |

## 三、Caveats（不阻断）

1. **复核基线为交付声明基线 5f78804**：PM-1835（a847e0b）已将诊断报告/patch/粗评入库，当前 HEAD 上该 patch 不可重复 apply——属入库后状态、非交付缺陷（QA 报告 caveat 1 已自证，粗评沿用其判定）。
2. attempt 2 交付；attempt 1 作废事件与根因见 PM-1836（`off_state:inbox`，advance 滞后），不影响本次交付实质。
3. QA 未改任何原件（E0–E13 重跑产物全部落 `_evidence/DS-QA-394-R11/`），符合 R1 禁覆写。
4. 证据留档：`虚拟团队/流转/_evidence/DS-QA-394-R11/`。
