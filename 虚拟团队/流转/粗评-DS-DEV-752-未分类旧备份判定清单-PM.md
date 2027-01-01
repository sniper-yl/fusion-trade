# 粗评：DS-DEV-752 · 未分类旧备份判定清单（只读盘点）（PM 亲跑）

- 单号：DS-DEV-752｜索引 #798｜派单回合 PM-1834｜粗评回合 PM-1838（2027-01-02）｜承接角色：开发｜粗评人：PM
- 交付：outbox `DS-DEV-752.1`（attempt 1，de 主进程代 seal，manifest 2/2）
- 结论：**PASS（阻塞 0）**；交付结论「四目录未分类旧备份判定完成，均与 backup_guard『未分类跳过 4 项』逐项对账，只读零写入」经 PM 独立复现成立。

## 一、机器门槛（PM 实测）

| 项 | 实测 | 结果 |
|---|---|---|
| manifest 对齐 | outbox 交付 14,718 B / `99dc186850a3201c6ae95f1d227d0a1a`；patch 15,688 B / `32d31c5a6c4b48d2b80a4797c44d32b3`；DONE 与 `.accepted_manifest.json` 一致 | ✅ |
| evidence_gen --check | rc=0 | ✅ |
| evidence_precheck | 放行（无提示项） | ✅ |
| 交付件首行 | `# 交付：DS-DEV-752 · 未分类旧备份判定清单-开发` | ✅ |
| 三答 | 数据口径声明 / 指标来源声明 / 未成交·未执行记录声明 均在场 | ✅ |
| patch 基线 | patch 对干净 HEAD 可干净套用（git apply --check rc=0），产物 `盘点报告-DS-DEV-752-未分类旧备份判定-开发.md`（`71914e368508d45503504ff816b655b8`）与 patch 正文逐字节一致（cmp OK）；流转根盘点报告在位 | ✅ |
| 任务性质 | 只读盘点：未删任何文件、未改 data/ 下 .db、未跑 `--apply`；PM 未见越界写入 | ✅ |

## 二、PM 亲跑（独立复现）

| # | 亲跑项 | 实测 | 结果 |
|---|---|---|---|
| 1 | backup_guard cleanup dry-run 复现 | `backup_guard.py cleanup --dry-run` 输出「保留 19 / 候选 0 / 未分类跳过 4 项」，4 项跳过路径与理由与交付 §一 逐项一致；末行 `dry-run：未删除任何文件` | ✅ |
| 2 | 四目录 du -sb | 28,135,940,278（backup_dsde264）/ 9,378,953,781（backup_milestone）/ 9,378,932,026（dsde242 主备份 2 件）/ 9,378,030,977（dsde242 其余）——与交付 §一 表逐字节一致 | ✅ |
| 3 | 重复副本 MD5 | `data/backup_dsde264/BACKUP_MD5.txt` 记 `cf04045bb9b029969adee61affca4a11`（fusiontrader_before_20261231_220017.db，9,378,918,400 B）；`data/backup_milestone/*.db` 实测 MD5 同值——跨目录重复副本主张成立 | ✅ |

## 三、形式代改登记（受理人补齐，不改实质）

- outbox patch 声明新增 `虚拟团队/流转/盘点报告-DS-DEV-752-…md`，已按干净 HEAD 套用后落盘流转根（`71914e36…`）；patch 副本入流转根（`32d31c5a…`，与 outbox 同 MD5）；流转根交付副本（14,860 B / `004b45cbe8a42dee213a5827d9cfdc97`）在 `> **单号**` 行后插入 `> **patch**：` 指针行。outbox 原件未动（MD5 按 manifest 不变）。

## 四、Caveats（不阻断）

1. **处置全部待人工/后续单裁定**：本单是判定清单非执行单；应清理释放（约 46 GiB 级）须按派单后续动作另行立项，任何人不得据本清单直接删文件。
2. **backup_milestone 为里程碑快照（PM-1833）**：非任务单产物、manifest 齐全（mode=full，bytes 与实物一致），是否保留属 PM 里程碑策略裁定，不在本单自动处置范围。
3. 库容口径：AGENTS 记迁移基线 81.4 GiB，现库 96.92 GiB 为含增长后的现值，口径差异不属本单纠正范围。
4. dsde242 两件 8.73G 级整库副本互为重复、BACKUP_MD5 体系跨目录同值：后续清理单应按「同 MD5 保一」原则裁定。
5. 证据留档：`虚拟团队/流转/_queue/outbox/DS-DEV-752.1/_evidence/`。
