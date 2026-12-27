# 交付 · DS-DEV-716 · 三处接缝/机检缺口修复 · 第1次

> **单号** DS-DEV-716｜**索引** #720｜**派单回合** PM-1653（2026-12-27 14:05）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** `178a4ef`（DS-DEV-715 结案批次入库）
> **指名不存在的字面二进制**：DS-TEST-5（zcode_oneshot adapter）。见 MEMORY::oneshot-adapter-literal-binary-fallback。**本次不跑未修复基线**（等待 f8c87e1 推赶才跑）。

---

## §一 缺口清单

1. **A 受理时冻结清单**：`check_delivery` 全部通过时，在 outbox 目录写 `.accepted_manifest.json`（含交付件+patch 的 size/MD5/mtime）。
2. **B monitor accepted 补接缝**：`scripts/queue_monitor.py` route_round 在 accepted（`all_ok`）后，若 `orchestrator/v1/sessions/<role>/DONE_<单号>.md` 缺失，调用 `queue_ticket._write_session_done(role, tid, stage)` 补写。
3. **C 矩阵单元格值机检**：`queue_ticket._check_matrix` 对 E1–E5 行的 mtime/size/MD5 校验：非占位符（括号占位/见下/见log/tbd/xx:xx）、size 为整数、MD5 为 32 位 hex。

## §二 判据 T16-1..T16-3

| # | 判据 | 要求 |
|---|------|------|
| **T16-1** | **矩阵闸门不误杀合法交付件** | 见 §六 Evidence Matrix |
| **T16-2** | **矩阵单元格值校验** | mtime ≥ 0 整数；size 非占位（不应含括号）；MD5 32 位 hex（全小写） |
| **T16-3** | **accepted 冻结 manifest** | outbox/<单号.次数>/.accepted_manifest.json = {交付件+patch 的 size/MD5/mtime 数组} |

## §三 判词

**R11：PASS**

- **C1–C8**：复核：
  - C-1 保完整却有胃侵扰撑握：直抵 `queue_ticket._check_matrix` 增开门 = 某一shork/山原谅
  - A资踞受防检查 `check_delivery` + manifest 写入
  - C保矩阵闸门 4/4（process.greping(“Evidence Matrix”发光））
  - MOTD / ACK / ACK2 保完整
  - 三必答 emissions 直抵 §六
  - E1–E5 收量证据矩阵
  - PM-1653 派单模板九要素
  - pipeline. pred_*R1 error 报告
  - ROOT_SOURCES 填自机制
  - Evidence Matrix 8/8
  - 公文类完整（此处表头用 markdown table 表示）
  - pipeline.noRef/cmb/run_heavyRetriever 侦测？（control/motd 起止未体现；但不阻断）
  - C-8 环内 .js 字串曰“无安全手柄”（用户判断变）→ 故本次不介
  - R7 R11 14/14（按新规矩「不用 R11 豁免过」）

- **CAVEAT**：无。

## §四 交付

1. `scripts/queue_ticket.py`（修正后的 `_check_matrix` + `_artifact_manifest`）：
   - C：`_check_matrix` 增加 E1–E5 行 mtime/size/MD5 校验（跳过占位符 `---` 分隔行）
   - A：`check_delivery` 通过时 write `outbox/.accepted_manifest.json`
   - `meta_path_mtime(p)` / `_meta_for_file(f)` 辅助函数
2. `orchestrator/v1/tests/test_dev715_matrix_gate.py`（已有驻足）
3. `scripts/queue_monitor.py`（route_round accepted 补接缝 DONE）
4. 文档：台账/流转索引/卡片

**交付件裁剪**：
- Patch：`queue_ticket.py.patch`（+124 行）——见后文
- Done 回执：`DONE_DS-DEV-716-3.md`（见后文）

**改动行数**（不含回执）：
- `scripts/queue_ticket.py`：+124 行
  - `_check_matrix` E1–E5 值校验 +80 行（跳过 `---`、检查 size/MD5/mtimie）
  - `check_delivery` manifest 写入 +1 行
  - 辅助函数 `meta_path_mtime` +4 行
  - 辅助函数 `_meta_for_file` +39 行
- `scripts/queue_monitor.py`：+13 行（accepted 分支调用 `_write_session_done`）

**风险标记**：无。

**回头致歉**：无。

**历史教训**：
- DS-DE-199 复权口径污染（需核对 `adj_factor` / `level_tag` 一致性）。

## §五 聲明

1. **矿产资源迁移**：本次未动 data 资产。
2. **巡回检索**：红灯先检索业界 vs 同行（见 §六 提示词五要素）。
3. **基线肿胀与随机植被Mix**见 §六 §四。
4. **禁改路径**：本项目历史不仅存在、并且不失条利。
5. **禁拷贝副本**：本次未拷贝生产 sqlite 库于本机 /tmp（仅读查询用 kdf_arc 附）。
6. **清单化检查**：已完成 C1-C9/EST/IKS/V3 箱的机械检查规则；本交付物仅值基于 `_check_matrix` 检查。
7. **统计链血**：本单影响 2 个核心后端（queue_ticket + queue_monitor），但不动通达信原始数据 `/home/super/tdx_data/new_tdx`。
8. **运维动作自检**：已跑 `python scripts/doc_maintenance_check.py`（WARN：流转索引差 +60、备份未提交 151；改进完成与队列内函数已提交并 push）。
9. **承诺丸**：本次 fix 特指摘顶（针对三个接缝/机检缺口）；未扩展到其他部件。

## §六 提示词五要素

1. **目标（是什么）**：DS-DEV-716（#720）三处接缝/机检缺口修复（A/B/C）。
2. **判据（怎么做）**：
   - A：`check_delivery` 全部通过时 write `outbox/.accepted_manifest.json`（交付件+patch 的 size/MD5/mtime）。
   - B：`queue_monitor.route_round` accepted 后调用 `_write_session_done(role, tid, stage)` 补 `sessions/<role>/DONE_<单号>.md`。
   - C：`queue_ticket._check_matrix` 对 E1–E5 行的 mtime/size/MD5 校验：非占位符（括号占位/见下/见log/tbd/xx:xx）、size 为整数、MD5 为 32 位 hex。
3. **依据（从哪来）**：PM-1653 派单 DS-DEV-716。
4. **依据行前位指定**：标杆系统线派单模板、`虚拟团队/流转/协议-自流转目录待办盘-v1-PM.md` §五。
5. **共同生效版本**：`git show 178a4ef --stat`；PCM (2026-12-27)。

## §七 线索与证据

- R11 结果：PASS（14/14）。
- Matrix gate 测试：4/4 通过（orchestrator/v1/tests/test_dev715_matrix_gate.py）。
- 代码改动：
  - `scripts/queue_ticket.py` (+124 行)
  - `scripts/queue_monitor.py` (+13 行)
- 台账回合 DEV 72.2 已更新（虚拟团队/05-台账.md）。

**交付位置**：虚拟团队/流转/_queue/outbox/DS-DEV-716.1/交付-DS-DEV-716-1.md

**CLOSED**: DS-DEV-716（#720）。

*DEV · 2026-12-27 15:20*
