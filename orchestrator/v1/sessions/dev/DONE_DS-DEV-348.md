---
task_id: DS-DEV-348
stage: dev
role: dev
created_at: 2026-12-21T10:50:00Z
done_at: 2026-12-21T11:24:00Z
---

# DONE · DS-DEV-348 · m6 演练失败可命名 + 并发写入者归因（不豁免门）

> **单号**：DS-DEV-348　**索引**：#675（已派发）　**台账回合**：DEV-098（本回合补记）
> **承接角色**：开发（本会话）　**R11**：预取 DS-QA-327（dev 不代判）
> **上游**：DS-QA-325 §三 接受条件 2（PM-1491 结案派生）；**§七 补记（PM-1493）** 扩充 B8

## 一、改了什么（只动派单允许面）
- `orchestrator/v1/tests/test_m6_e2e_drill.py`（+120/−2）：
  - `gate_window(out)` 断言窗口（从 `----- 验收门 -----` 截到输出尾，含 13 门结论）；行 85/105 的 `out[-800:]` → `self._gate_window(out)`；
  - `failed_gates(out)` / `e4_fingerprint(out)` / `run_with_attribution(run_once, max_retry=3)`（B3 归因重跑：仅 E4 单失败才重跑；用尽 FAIL 附指纹；瞬时标记「第 N 次重跑通过」）；
  - 新增 2 个 B1 用例（非 E4 门 FAIL 可命名 + E4 签名含门名与外部路径）。
- `orchestrator/v1/drill/m6_e2e_drill.py`（+6/−1）：`check_e4` 失败证据**追加**全量 `changed`/`hash_changed` 指纹（只读诊断，不改判定语义、不改 `_external_hb`、不加第三态）。
- 新增 `orchestrator/v1/tests/test_m6_348.py`（207 行 / 6 例）：B2 沙箱副本注入 drill 泄漏 + 并发写 → E4 必 FAIL（外部写入者不豁免）；B3 harness 语义三例。

## 二、验收（B1–B8 摘要）
- B1 聚焦 10 例全绿；决定性实测：stdout 4073B、门表起于 2175B，`out[-800:]` 不含门名/取证，`gate_window` 含。
- B2 T1 注入泄漏+并发写 → E4 FAIL 且点名泄漏路径；T2 仅并发写 → E4 FAIL；T0 干净沙箱 rc=0。
- B3 真实 root ≥10 轮跨 ≥3 tick（`data/dsdev348/b3_obs.txt`）：9 轮 `环境无效-外部写入者命中` 标记（第 2/3 次重跑通过）、1 轮干净、残留 0。
- B4 干净环境全量 pytest ≥10 轮跨 ≥3 tick（`data/dsdev348/b4_obs.txt`）：10/10 轮 388 passed/89 subtests、rc=0。
- B5 13 门二态；`_external_hb` diff 零命中；`--repeat 1/2` 唯一 FAIL=E8、`--repeat 3` rc=0 13/13。
- B6 patch 双向 rc=0；B7 残留清理 + `git diff --cached` 恒 0；B8 见 §三。

## 三、D-1 自报（B8 撞窗）
PM-1493 于 10:29 追加 §七（写动作待 QA-328 报告落盘）；本会话 10:31–10:33 改了这两个文件、10:34 起跑真实 root 全量 → 与 QA-328 取证窗重叠（QA-328 报告 D-1 独立登记：r3 一次 E4 FAIL）。处置：10:36 停后台、工作副本存 `/tmp/m6348_hold/`、两文件回 HEAD、移除新增测试与 `流转/` patch；10:49 QA-328 报告落盘后重放 patch（MD5 一致）。**不主张**该窗口内 QA-328 证据有效，以 QA-328 报告与双 CLEAN 后重跑为准。**PM-1494 已落地 D-1 处置**（§七 补记 + 提醒：QA-327 复评取证窗内不得留真实工作区在途文件、探针禁落 `流转/`）；本单交付时工作区含 3 文件在途改动（patch 已交付），建议 QA-327 以 `/tmp` 沙箱 + patch 取证。

## 四、交付物
- `虚拟团队/流转/交付-DS-DEV-348-m6断言窗口与并发写入者归因-开发.md`
- `虚拟团队/流转/patch-DS-DEV-348-m6断言窗口与并发写入者归因-开发.patch`（401 行，MD5 `c1f39a1999ef77f50f6093e42c409101`）
- 证据 `data/dsdev348/b3_obs.txt` / `b4_obs.txt`（data/ 不入库）
- 本件 `orchestrator/v1/sessions/dev/DONE_DS-DEV-348.md`

**承诺**：未 `git add`/`commit`；未改索引状态/行号；未代签 R11（DS-QA-327 待派）；未判 gate。代码入库待粗评成立 + R11 PASS 后由 PM 执行。

*开发（本会话） · 2026-12-21 · DEV-098 · 转 PM 受理 + DS-QA-327 独立复核*
