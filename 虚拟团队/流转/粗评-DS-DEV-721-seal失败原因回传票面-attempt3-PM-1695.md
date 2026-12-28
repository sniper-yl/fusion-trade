# 粗评：DS-DEV-721 seal 失败原因回传票面 attempt 3（PM-1685 补证）· PM

> **单号** DS-DEV-721｜**索引** #726｜**粗评回合** PM-1695（2026-12-28 23:58）
> **结论**：**PASS（重派 R11 DS-QA-358 / #731）**

## 一、取件核对（attempt 3，queue accepted）

| 件 | size | MD5 |
|---|---:|---|
| `_queue/outbox/DS-DEV-721.3/交付-DS-DEV-721-seal失败原因回传票面-开发.md` | 3430 | `f267b0d183865688a490b1a97dc14f9c` |
| `patch-DS-DEV-721-seal失败原因回传票面-开发.patch`（1 文件新测 210 行） | 8803 | `b9d06718509bbe536d5534780c1eef8e` |
| `DONE_DS-DEV-721.md` | 251 | `2a23d3e95dd3677c5f37b4464aa2736a` |
| `证据-E4-双树六件套回归.txt` | 1690 | `c93ee4eced486148db556c243279c114` |
| `证据-E6-正式矩阵机检.log` | 544 | `b1a3e7c031e52c6a15fa8e2015dfbdf7` |

E1/E2/E3/E5 沿用 attempt 2 机出实物（指纹不变）；patch 与 attempt 2 同一版本，未重套生产补丁。

## 二、PM-1685 补证逐项

1. **E4 双树六件套**：明确列 716/718/719/720/721/pm1656_status_board；baseline 5 共有文件 `33 passed, 3 skipped`，dev 六文件 `38 passed, 3 skipped`（+5 来自本单新测）；FAILED/ERROR 节点集合差空；3 skipped 如实披露，不以 unittest 未收集用例或 skip 算通过（§三.4）。
2. **E5 正式机检**：交付落盘后 `_check_matrix=True` 且 `orchestrator.validate_evidence_matrix=(True, [])`（E6），不以 seal 替代（§三.5）。
3. **边界**：patch 仅 `orchestrator/v1/tests/test_dev721_seal_fail_note.py` 1 文件，生产增量已随 `fe7ccbb` 入库；未夹带 722/723，未改 `queue_monitor.py` / 台账/索引/纲领/检查器；clean HEAD `git apply --check rc=0`，K-1 禁改域零命中。
4. **首轮/二轮兼容**：交付首行 `# 交付：DS-DEV-721`、首屏产出会话声明与 `## Evidence Matrix` 标题合规；QA-358 首轮 C1–C11 技术项已 PASS，本轮补其形式与双树缺口。

## 三、放行

- **#726 执行中 → 待复核**；**#731 暂缓 → 已派发**（派单尾追加 R2 attempt 3 指纹，票 `_queue/inbox/DS-QA-358.2.md`）。
- 与 722 同文件两单按序提交：721 新测 patch（1 文件）+ 722 attempt 4 patch（2 文件）顺序共存 `rc=0`；禁 `git add .` / `git add -A`。

*PM · PM-1695 · 2026-12-28*
