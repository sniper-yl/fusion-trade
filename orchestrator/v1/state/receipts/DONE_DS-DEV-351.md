---
task_id: DS-DEV-351
stage: dev
role: dev
created_at: 2026-12-21T18:20:00Z
done_at: 2026-12-21T18:55:00Z
---

# DONE · DS-DEV-351 · R11.1 mtime 污染型表观倒挂判据根治

> **单号**：DS-DEV-351　**索引**：#678（已派发）　**台账回合**：DEV-100
> **承接角色**：开发（本会话）　**R11**：预取 DS-QA-331（dev 不代判）
> **上游**：PM-1502（用户点名评估派发；前单 DS-DEV-350 已撤销）

## 一、改了什么（只动派单允许面）
- `orchestrator/v1/three_read.py`（+151/−5）：
  - 新增 `_mtime_pollution()` 证据采集（`_git_bytes/_git_text/_git_toplevel/_first_add/_reset_epochs/_sha256_file`）：报告首次入库 epoch + 工作区 sha256 == 入库 blob sha256 + 复核单 `mtime < 首次入库 epoch`（写入时必未跟踪）+ `mtime` 落在 reflog `reset: moving to` ≤300s 非负邻域；任一缺失/失败/超时 → `polluted=False` 回退原判据。
  - `check()` R11.1 改三向：污染 → warning（含「元数据污染/非真实倒挂/报 PM 追核」，不进 reasons）→ 名单内 warning → 名单外 hold（原两向文案逐字保留）。
  - docstring 同步。
- 新增 `orchestrator/v1/tests/test_r11_mtime_pollution_DS-DEV-351.py`（232 行 / 8 例，E1–E5 + E4c 跟踪态反例）。
- **未动**：`justified_exceptions.json`/`load_exceptions`/`read_ledger`/`read_index`/`r11_exempt`/`_is_genuine_rollback`/索引/台账既有回合/流水/`state_map.py`；未 touch mtime、未手删 hold。

## 二、验收（§三-A/§三-B）
- A1/A6 真实对象 DS-DEV-318（DS-QA-297 案）：`ok=True`、`reasons=[]`、warning 含污染说明（reset 邻域 2s、报告入库 sha 一致）。
- A2 P1 不削弱：E2a/E2b/E4b/E4c 全 hold。
- A3 回退：E4a 非 git 仓 → hold 且不抛异常。
- A5/E6：`env -i` 全量 **396 passed / 89 subtests / rc=0**（基线 388 + 本单 8）。
- A6 实机收敛：`three_read.py` 10:35:44Z 写入 → 10:40:27Z **hold_resolved**（首 tick）；10:45 tick 无新 hold；alarm 最后 10:35:25Z，10:40/10:45 两 tick 停刷。
- patch 双向 `apply --check --cached` / `-R --check` 均 rc=0。

## 三、如实登记（详见交付件 §三）
1. **派单「复核单未跟踪」与现状不符**：该复核单已由 PM-1498 `226c5dd`（12-21 14:15:30）入库；其被污染的 mtime（12-20 13:15:44）早于首次入库 → 用「mtime < 首次入库 epoch」作确定性等价判据（写入时必未跟踪），判据强度由 E2/E4c 守住。请 PM 确认口径。
2. A5 基线 388 → 实测 396（含本单 8 例），无回归。
3. 无 reflog 痕迹的污染机制仍从严 hold（A3）；`justified_exceptions` 未登记 DS-QA-297（派单禁止）。

## 四、交付物
- `虚拟团队/流转/交付-DS-DEV-351-R11.1-mtime污染判据根治-开发.md`
- `虚拟团队/流转/patch-DS-DEV-351-R11.1-mtime污染判据根治-开发.patch`（434 行，MD5 `470b19c4d299b1c3c0e790082e8c84b8`）
- 证据 `data/dsdev351/`（4 文件，均非零）
- 本件 `orchestrator/v1/sessions/dev/DONE_DS-DEV-351.md`

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未判 gate；未代签 R11（DS-QA-331 待派）。

*开发（本会话） · 2026-12-21 · DEV-100 · 转 PM 受理 + DS-QA-331 独立复核*