# 粗评：DS-DEV-721（#726）· seal 失败原因回传票面 · PM

> **单**：DS-DEV-721（#726）｜**开发交付**：`_queue/outbox/DS-DEV-721.1/交付-DS-DEV-721-seal失败原因回传票面-开发.md`（4,727 B / MD5 `5e3a7637cfba180684882d34c4cc3f67`，37 行 / 见 §一）
> **派单**：`派单-DS-DEV-721-seal失败原因回传票面-开发.md`（PM-1669）
> **结论**：**PASS**（无阻断 CAVEAT；1 项登记提示见 §三 C-1）
> **口径**：本节为 PM 独立复核，不采信交付件自述

---

## §一 四件齐全性 + 指纹（逐件实算）

| 件 | 实测 |
|---|---|
| 交付件 | `交付-DS-DEV-721-seal失败原因回传票面-开发.md` 4,727 B / `5e3a7637cfba180684882d34c4cc3f67` |
| patch | `patch-DS-DEV-721-seal失败原因回传票面-开发.patch` 11,844 B / `39c82ad85c1ef62c4b8629cf11cb42c5`（2 文件：`queue_ticket.py` + 新测） |
| DONE | `DONE_DS-DEV-721.md` 251 B / `18131dfeb5e5e525216101fa35a658c6` |
| 证据 | 5 件 E1–E5 齐（MD5 见 §二 E2/E4 复算） |
| 台账 | PM-1669 派单回合在案；721 21:07 seal → 受理；台账 dev 回执由本回合登记 |

## §二 PM 亲核（实跑，非采信自述）

1. **clean HEAD 独立 apply（最关键）**：`/tmp/cl721b`（clean `eb52d52`）`git apply --check` rc=0 → `git apply` rc=0 → `pytest test_dev721_seal_fail_note.py` **5 passed in 0.48s**。patch 域只落 `scripts/queue_ticket.py`（M）+ `orchestrator/v1/tests/test_dev721_seal_fail_note.py`（新），与派单白名单一致。
2. **与 718 同文件共存无冲突**：`/tmp/cl721`（718 定稿 `b695c0a4…` + 718 R7 `6a9fb9d4…` + 721 三 patch 顺序 apply）全部 rc=0，`git diff` 只在 `queue_ticket.py` 与两个新测；**721 单独 apply 于 clean HEAD 亦 rc=0**（说明 721 不依赖 718 未定稿改动，入库顺序自由）。
3. **主仓工作区一致性**：主仓 `queue_ticket.py` 与「718+718R7+721 三 patch 顺序 apply」结果**逐字节相同**（`diff -q` 无差异），`test_dev721_seal_fail_note.py` 同样一致 → 临时落码与 patch 完全对应。
4. **功能实测（T21-1..T21-4）**：沙箱 `unittest` 实跑 5 例全过；失败累加 1/2/3、`last_seal_fail` 以 `; ` 连接且 ≤200 字符、seal 通过归零、无历史痕免写、缺票/只读票 best-effort 不阻断。**pm 侧另做行为抽检**：`grep -n 'seal_fail_count' scripts/queue_ticket.py` 7 处命中，覆盖 `_note_seal_fail_on_ticket`、`cmd_seal` 失败/成功两分支、常量定义，与设计一致。
5. **回归**：主仓 `test_dev716_seam_gates` + `test_dev718_manifest_roles` + `test_dev719_ledger_nul_clean` + `test_dev720_pm_inbox_archive` + `test_dev721_seal_fail_note` + `test_pm1656_status_board` 共 **41 passed**（1.75s）。
6. **零越界**：patch 域内无 `data/`、无 `queue_monitor.py`、无台账本体；K-1 禁改路径零命中（E4 复算）。

## §三 CAVEAT

| # | 内容 | 性质 | 处置 |
|---|---|---|---|
| C-1 | 交付件 §一 自称 4,727 B，盘上交付件为 4,727 B（一致）；**DONE 回执 `18131dfe…` 与磁盘实测一致** —— 此处仅记一笔：交付件 §四 表中 E1–E5 的 `size` 与盘上一致，但 `MD5` 列在 §四 表内为截断显示（行宽所限），**不影响验收** | 登记提示，非缺陷 | 不返工；R11 以盘上实物复算为准 |

## §四 下一步

- 派 R11 **DS-QA-358**（#731），判据含：四件齐 + 证据 5/5 MD5 复算 + patch 2 文件解出物 + **clean 树独立 apply 与 5 passed** + 与 718 三 patch 顺序共存 + 失败累加/归零/best-effort 三路径 + 回归无新增 FAILED + 零写库。
- 718（#723）结案待 DS-QA-355 attempt 3。

*PM · 2026-12-27 · PM-1677 · 粗评 DS-DEV-721*
