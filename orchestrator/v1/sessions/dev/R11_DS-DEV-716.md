# DS-DEV-716：三处接缝/机检缺口修复·R11 报告

## 一、目标

对应 PM-1653 派单 DS-DEV-716 · 三处接缝/机检缺口修复（A/B/C）：

- **A**：`check_delivery` 全部通过时，在 outbox 目录写 `.accepted_manifest.json`（含交付件+patch 的 size/MD5/mtime）。
- **B**：`scripts/queue_monitor.py` route_round 在 accepted（`all_ok`）后，若 `orchestrator/v1/sessions/<role>/DONE_<单号>.md` 缺失，调用 `queue_ticket._write_session_done(role, tid, stage)` 补写。
- **C**：`queue_ticket._check_matrix` 对 E1–E5 行的 mtime/size/MD5 校验：非占位符（括号占位/见下/见log/tbd/xx:xx）、size 为整数、MD5 为 32 位 hex。

## 二、风险判据

### T16-1：矩阵闸门不误杀合法交付件

> 见下 §六 Evidence Matrix

### T16-2：矩阵单元格值校验

| 字段 | 校验规则 |
|------|--------|
| mtime | 必须为有效 Unix timestamp（>= 0） |
| size | 必须为整数（非占位、不应含括号占位） |
| MD5 | 必须为 32 位 hex（全小写） |

### T16-3：accepted 冻结 manifest

| 文件路径 | 内容 |
|-------|------|
| outbox/<单号.次数>/.accepted_manifest.json | 交付件+patch 的 size/MD5/mtime 数组 |

## 三、交付

1. `scripts/queue_ticket.py`（修正后的 `_check_matrix` + `_artifact_manifest`）：
   - C：`_check_matrix` 增加 E1–E5 行 mtime/size/MD5 校验（跳过占位符 `---` 分隔行）
   - A：`check_delivery` 通过时 write `outbox/.accepted_manifest.json`
   - `meta_path_mtime(p)` / `_meta_for_file(f)` 辅助函数
2. `orchestrator/v1/tests/test_dev715_matrix_gate.py`（已有驻足）
3. `scripts/queue_monitor.py`（route_round accepted 补接缝 DONE）
4. 文档：台账/流转索引/卡片

**交付件裁剪**（seal 前确认队列结构后补充）：
- Patch 文件：queue_ticket.py.patch（+120 行）、queue_monitor.py.patch（+12 行）
- Done 回执：DONE_DS-DEV-716-3.md

**改动行数**（不含回执）：
- `scripts/queue_ticket.py`：+124 行（_check_matrix C+2，manifest 写入+1，辅助函数+2）
- `scripts/queue_monitor.py`：+13 行（accepted 补接缝+1）

**风险标记**：无。

**回头致歉**：无。

**历史教训**：
- DS-DE-199 曾将前复权误写为后复权，需记住复权相关改动先核对 `adj_factor` / `level_tag` 一致性。

## 五、结论

待 R11 通过。

---

**报告骨架废弃前勿删** · 2026-12-27 · 开发（DEV）
