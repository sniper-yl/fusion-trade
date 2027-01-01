# 粗评：DS-DEV-751 · doccheck A类游离件分类清单（只读盘点）（PM 亲跑）

- 单号：DS-DEV-751｜索引 #797｜派单回合 PM-1834｜粗评回合 PM-1838（2027-01-02）｜承接角色：开发｜粗评人：PM
- 交付：outbox `DS-DEV-751.1`（attempt 1，de 主进程代 seal，manifest 2/2）
- 结论：**PASS（阻塞 0）**；交付结论「A 类 312 条冻结快照四桶分类（可入库 104 / 应归档 181 / 应删 2 / 归守门人 25），应删 2 条有字节级 MD5 重复证据」经 PM 独立抽查成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | outbox 交付 80,896 B / `7188a5f7613329734dd9402f6ae34ac9`；patch 82,136 B / `bcf7dc09b623588129d91ca0a88492b6`；DONE 255 B / `eb4b832da99802e4c0e1be4fc22d1bfe`，与 `.accepted_manifest.json` 一致 | ✅ |
| evidence_gen --check | rc=0 | ✅ |
| evidence_precheck | 放行（1 条提示：E2 输出摘要含 rc≠0 ['1']，见 §二.3 与 caveat ②） | ✅ |
| 交付件首行 | `# 交付：DS-DEV-751 · doccheck A类游离件分类清单-开发` | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| patch 基线 | patch 对干净 HEAD（`git archive HEAD` 导出 /tmp）可干净套用（git apply --check rc=0），产物 `盘点报告-DS-DEV-751-doccheck-A类游离件分类-开发.md`（`ce5e98c8a0fc227f3445c2a9a46c1ab9`）与 patch 正文逐字节一致（cmp OK）；流转根盘点报告在位 | ✅ |
| 任务性质 | 只读盘点：交付声明未 add/rm/move、未写库、未处理 SL-*；PM 未见越界写入 | ✅ |

## 二、PM 亲跑（独立抽查）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | 应删桶 MD5 重复证据 4 件复算 | `tasks/archive/DS-QA-370_20261230035047.json` 与 `_evidence/PM-1758-370结论行误打回审计/card-after.json` 同 MD5 `f15521df047ef44631e063a01e5a1e2c`（1,141 B）；`tasks/rejected/DONE_DS-QA-371.md` 与 `state/receipts/DONE_DS-QA-371.md` 同 MD5 `30dcea2873ea45a16da732459947d4ac`（217 B）——与交付 §2.3 逐字一致 | ✅ |
| 2 | A 类 pattern 数 | `doc_maintenance_check._policy_patterns()` 编译 A 类 = **39** 条，与交付声明一致 | ✅ |
| 3 | E2 rc=1 根因 | policy 文件含「类别 A」2 处、含「A 类」0 处：E2 `grep "A 类"` 空结果 → pipefail rc=1。探针 pattern 失配，非交付实质缺陷；39 条计数由亲跑第 2 项补核 | ✅ |
| 4 | 归守门人桶单线归属 | §2.4 计 25 条，逐行含 `SL-`（25/25），无 DS 件混入 | ✅ |
| 5 | 可入库抽样 | `patch-DS-DE-301-….patch`（22,028 B）、`tasks/rejected/DONE_DS-QA-369.md`（217 B）实物存在且 size 与表一致 | ✅ |
| 6 | CSV 四桶计数复算 | evidence `free_files.csv`（02:19 重捕）317 行 = 可入库 107/139,632 B + 应归档 183/10,448,219 B + 应删 2/1,358 B + 归守门人 25/69,951 B，与证据矩阵 E4/E5 完全一致 | ✅ |

## 三、形式代改登记（受理人补齐，不改实质）

- outbox patch 声明新增 `虚拟团队/流转/盘点报告-DS-DEV-751-…md`，已按干净 HEAD 套用后落盘流转根（`ce5e98c8…`）；patch 副本入流转根（`bcf7dc09…`，与 outbox 同 MD5）；流转根交付副本（81,042 B / `bdd08387d21367cd333975dac33c7fda`）在 `> **单号**` 行后插入 `> **patch**：` 指针行，指向 patch 副本。outbox 原件未动（MD5 按 manifest 不变）。

## 四、Caveats（不阻断）

1. **正文与证据时点漂移**：交付正文口径为冻结快照（01:37:31）A=312 / 四桶 104+181+2+25；证据矩阵 E1/E4/E5 为 02:19 重新捕获 A=317 / 107+183+2+25（并发新增 5 条流转件，含本单受理前的形式件）。**清单口径以正文冻结快照为准**（快照内自校验 delta=0）；证据时点数仅证明脚本运行正确。 remediation 落地前须重跑 capture，不得按本清单条数直接执行。
2. **E2 rc=1**：见 §二.3；后续派单若以 policy 措辞取证，grep 应用「类别 A」或直接调 `_policy_patterns()`。
3. 归守门人 25 条 SL-* 件本单仅标记未处理，交策略线守门人另行裁定（不在本单范围）。
4. 证据留档：`虚拟团队/流转/_queue/outbox/DS-DEV-751.1/_evidence/DS-DEV-751/`。
