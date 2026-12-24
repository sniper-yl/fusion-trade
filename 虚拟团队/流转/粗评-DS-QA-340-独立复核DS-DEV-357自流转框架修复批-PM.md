# 粗评 / 结案评审：DS-QA-340 · R11 独立复核 DS-DEV-357 自流转框架修复批 · PM

> **单**：DS-QA-340（#697，待复核 → **结案**）｜**回合**：PM-1578
> **被复核单**：DS-DEV-357（#696，暂缓 → **执行中 / `R11 FAIL 打回`**）
> **性质**：PM 结案评审（**自查、抽样复核，非独立复核**；不采信开发/QA 自述，关键阻断项独立复现）
> **复核报告**：`流转/复核报告-DS-QA-340-独立复核-DS-DEV-357自流转框架修复批-测试质量.md`（17,489B / 2026-12-24 07:51:52 +0800 / MD5 `0f61c2fb6a305c562e15539bccf75560`）
> **回执**：`orchestrator/v1/state/receipts/DONE_DS-QA-340.md`（4,756B / 07:52:07 +0800，`stage: test`、`status: done`、`verdict: FAIL`）
> **结论**：**接受 QA-340 的 FAIL 结论（阻断项 C4 经 PM 独立复现成立）** → #697 结案；按 `纲领/01 §三 ⑤ FAIL 回边`，#696 回「执行中」并在备注列写 `R11 FAIL 打回`，退回原交付方（开发）修复 D3/C-4 后重走 ④→⑤；**撤销 PM-1574 的「待 #697 结论后本卡直接结案」安排**。

---

## A. 流程 / 交付面（PM 亲核）

| # | 核项 | PM 实测 | 判定 |
|---|---|---|---|
| A1 | 三读一核（索引 #697 / 台账末判 / 交付件 mtime） | `three_read.check` → `ok=True, reasons=[]`；索引「待复核」，台账末判 PM-1574（level 3），报告 07:51:52 > 派单 12-23 16:52:44 | ✅ |
| A2 | 回执与三必答 | `state/receipts/DONE_DS-QA-340.md` `stage: test`（非 `done`）+ `status: done` + `verdict: FAIL`；报告 §〇 结论非 TBD，含 C1–C10 逐条、7 列 Evidence Matrix（E01–E18） | ✅ |
| A3 | 台账缺 QA 回合补记 | 报告落盘但台账无对应 QA 判词回合（`three_read` 末判仍为 PM-1574）；本回合 PM-1578 补记 QA-340 FAIL 结论并同步推索引「结案」 | ⚠️ 已在本回合补正 |
| A4 | 机械闸门形态观察（F4，不阻断 QA 报告） | `structure_gate.validate_evidence_matrix` 仅认 `E1..E5`，本报告用零填充 `E01..E18` → 报缺 E1–E5；`sign_gate._conclusion_value` 仅认 `## 结论` / `结论:`，本报告为 `## §〇 结论` → `has_blocking_verdict=False`；`close_release.py` 只找 `交付-<id>-*.md`，不认 QA 单的 `复核报告-<id>-*.md`。三处均为**骨架与派单格式口径不一致**，与 #695 存量形态同源，登记 F4，**不作为驳回 QA 报告的理由**（沿用 #692/#695 由 PM 亲核后直接写索引「结案」的先例） | ⚠️ 观察 F4 |

## B. 阻断项 C4 的 PM 独立抽样复核（可复跑命令 + 原始输出）

**独立复现，不采信 QA 自述：**

```bash
cd /home/super/workbuddy/fusion-trade
sed -n '295p' orchestrator/v1/orchestrator.py
sed -n '445,452p' orchestrator/v1/wakeup.py
grep -n 'parse_iso(str(epoch))' orchestrator/v1/wakeup.py
python3 -c "
import sys; sys.path.insert(0,'orchestrator/v1')
import wakeup
print('parse_iso(1798016549.7325392) =', wakeup.parse_iso('1798016549.7325392'))
print('parse_iso(2026-12-24T00:00:00Z) =', wakeup.parse_iso('2026-12-24T00:00:00Z'))
"
```

**原始输出（2026-12-24 08:14 +0800）：**

```text
    disk.setdefault("pending_at", {})[stage] = time.time()
    try:
        threshold = parse_iso(str(epoch))
    except (TypeError, ValueError):
        return None
    if threshold is None:
        return None
446:        threshold = parse_iso(str(epoch))
490:        threshold = parse_iso(str(epoch))
parse_iso(1798016549.7325392) = None
parse_iso(2026-12-24T00:00:00Z) = 2026-12-24 00:00:00+00:00
```

**判定**：生产写入端 `orchestrator.py:295` 落 epoch float，而消费端 `wakeup.py:446`（`_done_any_stage_mtime_after`，D3-1 `done` 守卫）与 `wakeup.py:490`（`_artifact_after_pending`，D2/D3 无回执有产物守卫）均以 `parse_iso(str(epoch))` 解析，恒得 `None` 并提前 `return None` → 两条守卫在生产格式下空转，仅 `claim` / `paused` 有效。**QA-340 的 C4 FAIL 结论成立、可信、必须阻断 DS-DEV-357 放行。**

## C. 定级与处置

| 单 | 状态处置 | 依据 |
|---|---|---|
| **#697 DS-QA-340** | 待复核 → **结案** | R11 复核报告在案、证据可信、抽样复核成立；FAIL 是**被复核单**的结论，不是 QA 交付质量缺陷（沿用 #692/#695 先例） |
| **#696 DS-DEV-357** | 暂缓 → **执行中**，备注列 `R11 FAIL 打回` | `纲领/01 §三 ⑤ FAIL 回边`：不得直接结案或终止，退回原交付方（开发）修复 D3/C-4 后重走 ④→⑤。修复面：`wakeup.py:446/490` 兼容 epoch float（或在 `orchestrator.py:295` 统一落 ISO 并同步卡片读取口径，择一且禁引入第三套时间口径）+ 补 `done` / `no_receipt_but_artifact` 两条守卫的生产格式用例 |

**三必答**：①代码/写库/阈值判据：无（纯文档评审 + 只读探针）；②受影响面：索引 #696/#697 状态列与台账 PM-1578，不触及任何源码或 `data/`；③可复跑证据：B 节命令与原始输出、QA-340 报告 `/tmp/qa340r/` 证据链。

**域合规**：仅写 `虚拟团队/流转/` PM 评审件 + 索引 + 台账；未改源码、未写库、未碰 `SL-*`、未改纲领正文。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `sed -n '295p' orchestrator/v1/orchestrator.py` | `disk.setdefault("pending_at", {})[stage] = time.time()`（epoch float） | `orchestrator/v1/orchestrator.py` | 2026-12-23 17:37:59 +0800 | 62704 | — |
| E2 | `grep -n 'parse_iso(str(epoch))' orchestrator/v1/wakeup.py` | 446（`_done_any_stage_mtime_after`）、490（`_artifact_after_pending`）两处 | `orchestrator/v1/wakeup.py` | 2026-12-23 18:14:27 +0800 | 50282 | — |
| E3 | `python3 -c "… import wakeup; parse_iso('1798016549.7325392')"` | `None`（ISO 字符串对照组正常返回 datetime） | 本文件 §B 原始输出 | 2026-12-24 08:15:30 +0800 | 6598 | — |
| E4 | `stat` + `md5sum` 复核报告 | 17,489B / `0f61c2fb6a305c562e15539bccf75560` | `流转/复核报告-DS-QA-340-独立复核-DS-DEV-357自流转框架修复批-测试质量.md` | 2026-12-24 07:51:52 +0800 | 17489 | `0f61c2fb6a305c562e15539bccf75560` |
| E5 | `stat` + `md5sum` DONE 回执 | `stage: test` / `verdict: FAIL` | `orchestrator/v1/state/receipts/DONE_DS-QA-340.md` | 2026-12-24 07:52:07 +0800 | 4756 | `58b7d7d8707a08fad7e880c967e6538d` |
| E6 | `python3 -c "import three_read; three_read.check(card)"` | `ok=True, reasons=[]`，索引「待复核」 | `orchestrator/v1/tasks/test-review/DS-QA-340.json` | 2026-12-24 08:15:03 +0800 | 841 | — |
