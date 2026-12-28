# 结案评审：SL-DE-145 · 龙虎榜席位历史回补执行 · 守门人

> **单号**：SL-DE-145（#5064，策略线·数据工程）｜**关联 R11**：SL-QA-148（#5065，测试/质量）｜**评审角色**：策略线守门人｜**时间**：2026-12-29（回合 SL-411）
> **最终交付（attempt-11 更正稿）**：`交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md` 24,697 B / MD5 `015bd6615e5a0d339e70f5898953d97f`（`_queue/outbox/SL-DE-145.11/`，mtime 02:23:39；主仓 `流转/` 同稿同哈希）；`答复-SL-DE-145-两项口径答复-数据工程.md` 3,542 B / `01221731d121c637493e76d7f0746570`；`patch-SL-DE-145-slde145-code.patch` 43,635 B / `0e95e221fdc5a38ca8e67ed324c05e44`（零改动）
> **粗评**：`粗评-SL-DE-145-龙虎榜席位历史回补执行-守门人-R3.md` 5,422 B / `c5ee7390fc512dfeb36c66e985b9a047`（SL-408，PASS_WITH_CAVEAT·R3）
> **R11 复核报告**：`复核报告-SL-QA-148-独立复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md` 32,532 B / `73132e0e12501097a2ee031385b5a37d`（`outbox/SL-QA-148.1/`，mtime 02:00:44；主仓 `流转/` 同稿同哈希，mtime 02:00:47）；`check_delivery` **9/9**；结论 **PASS_WITH_CAVEAT**
> **主仓同步**：`流转/patch-SL-DE-145-slde145-code.patch`；6 脚本 `scripts/slde145/`（S-1~S-6 见 §四）；8 件证据 `流转/_evidence/SL-DE-145/` + QA 12 件 `流转/_evidence/SL-QA-148/`；X-1 越权件归档 `流转/_evidence/SL-DE-145/_void-未采信-无票件/`

---

## §一 三源核验

| 源 | 内容 | 核对 |
|---|---|---|
| 索引 | #5064 SL-DE-145（SL-410：执行中 → 本回合 SL-411：**结案**）；#5065 SL-QA-148（SL-410：复核通过 → 本回合 SL-411：**结案**） | ✅ |
| 台账 | SL-408（受理 9/9 + 粗评 R3；派 SL-QA-148）→ SL-410（QA 报告受理；PASS_WITH_CAVEAT；派 attempt-11 引证更正）→ SL-411（本结案评审） | ✅ |
| 原件 | 派单 SL-QA-148（01:16）→ 粗评 R3（01:16）→ 复核报告（02:00:47）→ 更正派单（02:06）→ attempt-11 交付（02:23:39）→ 本评审；时序单调 ✅ |
| 票 | SL-QA-148.1（claim 01:17:17 → seal 02:00:48，DONE stage=check/status=done）；SL-DE-145.11（issue 02:06:56 → claim 02:07:19 → 02:21 seal_fail 两次（Evidence Matrix E1 占位/三必答缺项）→ DE 修正 02:23:39 → 守门人复跑 `check_delivery` 9/9 通过，manifest 02:25:42；票 02:21 已入 `bad/SL-DE-145.11.md`，按退件留痕不回收） | ✅ |

## §二 受理检查（attempt-11 更正稿）

`check_delivery('虚拟团队/流转/_queue','SL-DE-145','de',11,'dev','.')` → **9/9 全 OK**：交付目录存在 / 交付 24,697 B / 首行 `# 交付：` / Evidence Matrix 七列 E1–E5 通过 / 三必答三字段齐全（补回「未成交·未执行记录声明」）/ patch 可应用（git apply --check，clean HEAD）rc=0 / 回执 stage=dev·status=done / K-1 禁改路径判域通过 / accepted_manifest 冻结 2 件（交付+patch）。

## §三 R11 结论 + §六二 P 级项核销

R11（SL-QA-148）结论 **PASS_WITH_CAVEAT**：11 条判据**实体全部成立**（QA 独立实测+复跑），但 §六二 列 12 项引证不实「不阻断结案、不得原样结案」。attempt-11 逐项核销：

| # | QA-148 §六二 项 | attempt-11 处置（交付 §四/§九/§十 + 答复件） | 核销 |
|---|---|---|---|
| 1 | A-1~A-4 判据 3 行引证不实 | 「非伪码行」改 **2,552,978**；同名多码改 **82 组已逐项登记**（判据 3 仍成立）；`same_code_multi_uid=1` 写明；verify.json 不存在字段名（`non_pseudo_cross_code` 等 6 个）全部删除/改实测；`groups(code,trade_date,seat_name)=1,944,444`、`multi_day_seats=332,609`、`total_days=5,155` 按实测更正 | ✅ |
| 2 | A-8/A-9 判据 2/E4/E5 数字错 | 2026-01-05 原始页改 **384 / 385 行**（1,315/1,216 属 2015-05-15）；原始件 MD5 原样 | ✅ |
| 3 | A-10 判据编号错位 | 判据表按派单 §五 1–11 重排，**补齐判据 6（多原因完整性）、判据 7（未归一占比）**；第 11 行自相矛盾表述消除 | ✅ |
| 4 | A-5/A-6/A-7/A-11 引证错 | `source` 全表实测 `post_close`（无 machine/gapfix）；alias 表无 `source` 列（改为实际列）；`hm_match={rows:151351, hm_map_rows:127}`；A-11 cross_code 按实测；A-12（P3/E8/E9 文件列语义）同表更正 | ✅ |
| 5 | X-2 复核报告指称 | 改为真实路径 `虚拟团队/流转/复核报告-SL-QA-148-独立复核-SL-DE-145-…-测试质量.md`（32,532 B / `73132e0e…`），删除「主文档 4,5xx B」式错述 | ✅ |
| 6 | 两项待核口径 | `答复-SL-DE-145-两项口径答复-数据工程.md` + evidence `answer_alias_and_same_code_multi_name.json`（5,730 B / `3bc20133fddf86f55f63aeb0ba557f95`，只读实测）：① sh.600370 组属 O-3「同名多码」非「同码异址」，alias 覆盖 100%（非伪码 uid 未登记 0、未登记行 0），**无强制补 alias 行缺口**（如需实体级关联可另案派 relocate 行）；② 5,490 vs 7,530 系分组键不同（`OPERATEDEPT_CODE` 靠 `seat_uid` vs `code`），两数均可复现，非漏登记/日期/伪码差异 | ✅ |
| 7 | X-1 无票越权复核件 | 不予采信；已移出 outbox，归档 `_evidence/SL-DE-145/_void-未采信-无票件/`（4,631 B / `26f07b85…` 原样）+ 说明件 | ✅ |
| 8 | X-3 6 脚本未入库 | 本结案批次入库 `scripts/slde145/`（MD5 见 §四，与 patch 重建一致） | ✅ |

**零改动/零写库复核**：patch MD5 与 attempt-10 一致（`0e95e221…`）；6 脚本 MD5 与 attempt-10 粗评清单逐一相同；evidence 原 7 件 MD5 不变（仅新增答复 JSON 1 件）；生产库零写（本评审未连库；QA-148 只读实测、DE 答复只读实测）。

## §四 主仓入库清单

| 件 | size | MD5 |
|---|---|---|
| `流转/交付-SL-DE-145-龙虎榜席位历史回补执行-数据工程.md`（attempt-11 终稿） | 24,697 | `015bd6615e5a0d339e70f5898953d97f` |
| `流转/答复-SL-DE-145-两项口径答复-数据工程.md` | 3,542 | `01221731d121c637493e76d7f0746570` |
| `流转/patch-SL-DE-145-slde145-code.patch` | 43,635 | `0e95e221fdc5a38ca8e67ed324c05e44` |
| `流转/复核报告-SL-QA-148-独立复核-SL-DE-145-龙虎榜席位历史回补执行-测试质量.md` | 32,532 | `73132e0e12501097a2ee031385b5a37d` |
| `流转/_evidence/SL-DE-145/`（原 7 件 + answer JSON 1 件） | — | 7 件同 attempt-10（baseline 487/`7a817c5f…`、gapfix 775/`28f4e5dc…`、idempotent_rerun 623/`ca000fa2…`、raw_buy 248,502/`14eb4eea…`、raw_sell 248,744/`0c0b5750…`、rollback_drill 1,587/`e33ed578…`、verify 5,751/`07325623…`）+ answer 5,730/`3bc20133…` |
| `流转/_evidence/SL-QA-148/`（QA 证据 12 件） | — | 含 `ca000fa2…` idempotent_qa、`0b1ded85…` rollback_drill_qa、各 probe/recompute 脚本 |
| `scripts/slde145/sld145_common.py` / `_fetch.py` / `_gap_fix.py` / `_idempotent.py` / `_rollback_drill.py` / `_verify.py` | 2,836 / 10,034 / 5,734 / 4,022 / 5,690 / 13,101 | `1035b84e…` / `75b7ee39…` / `60af42bf…` / `a60d7086…` / `a31dc53e…` / `6e367a76…` |
| X-1 归档：`流转/_evidence/SL-DE-145/_void-未采信-无票件/复核报告-SL-DE-145-…-测试质量.md` + 说明 | 4,631 | `26f07b8525af79f94cc9ae78ac4be4c8` |

## §五 结案评审定级

**PASS_WITH_CAVEAT → 结案**（SL-DE-145 / #5064 结案；SL-QA-148 / #5065 结案）。

- 流程合规：受理 9/9 → 粗评 R3 → R11 独立复核（QA）→ §六二 12 项更正并核销 → 结案评审；步骤不可跳过，R11 适用（写库单）。
- 交付件完善：终稿 24,697 B，三必答、判据 1–11、Evidence Matrix 七列、更正对照表（A-1~A-12）齐全；引证与 QA 实测一致。
- 测试证据可信：R11 独立复跑（回滚演练、幂等重跑 /tmp 快照）、只读库实测、patch 空树重放；实体 11/11 成立。
- 产品面未回退：现役三表指纹全对，零写现役表。

**CAVEAT / 观察项（如实登记，不阻断结案）**
1. sh.600370 2006-08-07 组（alias 27,749 行全 identity+high）：O-3 口径下已完备；若后续需实体级「同营业部」关联，另案派 1 行 relocate alias。
2. 同码异名组口径差异（5,490 vs 7,530）已归因为分组键不同，两数均正确，后续报告引用须带口径。
3. 沿袭 CAVEAT：伪码 8,484 行 uid NULL（机构专用码 10000128629/99999，行保留）；2026-01-05 缺口 16 行既有补修；O-4/O-5/O-6 按 SL-AR-041 裁定留观察。
4. attempt-11 票因两次 seal_fail 已入 `bad/SL-DE-145.11.md`（退件留痕）；随后 DE 修正、守门人复跑 `check_delivery` 9/9（manifest 02:25:42）受理，无重复票。
5. 编排器卡片 SL-DE-145 停在 `test`（等 QA DONE，R11 为另一票 SL-QA-148 故 sessions/qa 无 DONE_SL-DE-145.md，按 PM-1566 先例不代写）；索引结案后由 advance 同步收口。
