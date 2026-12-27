# 派单 · DS-DEV-718 · 接缝 A 收口：受理清单按角色 `DOC_GLOB` 收录 · 开发

> **单号** DS-DEV-718｜**索引** #723｜**派单回合** PM-1658（2026-12-27 19:12）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** `8b4ae60`
> **依据**：DS-QA-353（#721）报告 C-3 + 结案评审 §六 观察项 2（qa/ar/de 受理清单空转）。

---

## §一 缺口（现状实测）

`queue_ticket._artifact_manifest(outbox_dir, tid)` 把主交付件 glob 写死成 `交付-{tid}-*.md`：

- qa 的交付件是 `复核报告-{tid}-*.md`、ar 是 `裁定-{tid}-*.md` → **受理清单为空 `[]`**（DS-QA-353.1 的 `.accepted_manifest.json` 实测就是 `[]`，等于没冻结任何东西）；
- `patch-{tid}-*.patch` 只对 dev/de 有意义，对 qa/ar 是空转。

仓库已有唯一口径 `DOC_GLOB`（`scripts/queue_ticket.py:344`，seal/体检复用），受理清单应与它同源，不能第二套。

## §二 判据 T18-1..T18-3

| # | 判据 | 要求 |
|---|---|---|
| T18-1 | 四角色收录正确 | dev/de → `交付-<tid>-*.md` + `patch-<tid>-*.patch`；qa → `复核报告-<tid>-*.md`；ar → `裁定-<tid>-*.md`。用沙箱造四角色 outbox，断言 manifest 的 `item` 名与数量 |
| T18-2 | 空转即拒 | 主交付件按 `DOC_GLOB` 一个都没匹配到时，受理**不得**写空清单 `[]`：`check_delivery` 判失败并给出原因（与 seal 同口径），不得静默通过 |
| T18-3 | 清单自身与回执不入册 | `.accepted_manifest.json`、`DONE_<tid>.md` 仍被排除；清单项仍含 size/MD5/mtime 三字段且为实值 |

## §三 交付要求

- **patch 文件域白名单**：`scripts/queue_ticket.py`、`orchestrator/v1/tests/test_dev718_manifest_roles.py`（新建）。**禁碰** `scripts/queue_monitor.py`（另单在改）、`data/`、`虚拟团队/`、卡片、台账、索引。
- **交付件**：首行 `# 交付：DS-DEV-718 …`；三必答三字段；`## Evidence Matrix` 七列 E1–E5 实值。
- **交付落点**：`虚拟团队/流转/_queue/outbox/DS-DEV-718.1/` + `seal --tid DS-DEV-718 --role dev --repo-root /home/super/workbuddy/fusion-trade`。
- 零写库；C8 双树 `^FAILED|^ERROR` diff 为空；不 commit。

*PM · 2026-12-27 · PM-1658 · 派单 DS-DEV-718*
