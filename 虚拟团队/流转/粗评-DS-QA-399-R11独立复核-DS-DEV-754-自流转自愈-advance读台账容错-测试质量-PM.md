# 粗评：DS-QA-399 · R11 独立复核 DS-DEV-754 自流转自愈 2/2 advance 读台账容错（PM 亲跑）

- 单号：DS-QA-399｜索引 #806｜派单回合 PM-1847｜粗评回合 PM-1848（2027-01-02）｜承接角色：测试/质量｜粗评人：PM
- 交付：outbox `DS-QA-399.1`（attempt 1）｜被复核单：DS-DEV-754（#805）
- 结论：**PASS（阻塞 0）**；复核报告 `结论：PASS——C1–C8 判据全 PASS、R1–R3 无违反…无新增 caveat` 经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | 复核报告 7,819 B / `624396080e9163447598884203589ab9`，与 `.accepted_manifest.json` 一致；流转根副本同 MD5 | ✅ |
| evidence_precheck | 放行：矩阵逐项产物/size/MD5/rc 机检通过（无提示） | ✅ |
| 结论行 | 行首 `结论：PASS`（闸门取式兼容） | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| 证据矩阵 | 七列 E0–E10 + `解释器` 行在位 | ✅ |

## 二、PM 亲跑（独立抽查）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 被复核件指纹 | outbox 交付 `b38e8e7a…`、patch `b6cd0f1e…`、DONE `3dc06751…`、流转交付 `a25c57d2…`、粗评 `76e560c9…` 与报告 §一 逐件一致 | ✅ |
| 2 | hunk 分离口径 | patch 恰 2 文件（QA E2 逐 hunk 校验：patch +行全在工作区、−行全不在；唯一例外 `best = None` 为同文三现行良性重复，HEAD/patched/工作区均 3 处非漏改）——结案 `git apply --cached` 依据成立 | ✅ |
| 3 | 台账零触碰窗口 | QA 复核窗口内台账 MD5 `1a9fd032…` 前后一致（zero-touch PASS）；与本粗评时点台账已增长（PM 多回合追加）不矛盾——零触碰以各自窗口为准 | ✅ |
| 4 | 复核证据留档 | `_evidence/DS-QA-399-R11/` 12 件在位 | ✅ |

## 三、Caveats（不阻断）

1. QA 基线用当时 HEAD `3f348aec`（PM-1847 提交），patch 对其干净应用；工作区他单 hunk（`_batch_content` 批唤醒扩围）判属他单在途，与本单零重叠。
2. `test_080_isolation_guard.py` 收集期 `No module named safeio`（QA 探针 safeio_importable=False）为环境性既有问题，非本单缺陷。
3. QA 只读合规：重跑产物全落 `_evidence/DS-QA-399-R11/`，outbox/粗评原件复核前后 MD5 不变（R1 自证）。
4. 证据留档：`虚拟团队/流转/_evidence/DS-QA-399-R11/`。
