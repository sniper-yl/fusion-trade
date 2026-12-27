# 派单 · DS-DEV-721 · seal 失败原因回传到票面（下个会话不再盲转）· 开发

> **单号** DS-DEV-721｜**索引** #726｜**派单回合** PM-1662（2026-12-27 19:32）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** 以派单当日 HEAD 为准（PM 派单时贴 commit）
> **依据**：现网实证 `SL-DE-145` 18:31/18:34/18:36 连续 3 次 `seal_fail`（失败项：交付目录存在 / 交付文件存在>200B / 首行前缀 / Evidence Matrix 七列 / 三必答），每次失败只写 `_log`，**票面上没有任何痕迹** → 下一个领票会话仍按同样方式写交付件，形成盲转。

---

## §一 缺口（现状实测）

`scripts/queue_ticket.py` `cmd_seal` 失败分支（约 :853-856）：

```python
print("[seal] 失败：检查未过 → 不写 DONE、不删产物（fail-closed）", file=sys.stderr)
log_line(q, "seal_fail", tid=args.tid, role=role, attempt=attempt,
         failed=[r["item"] for r in results if not r["ok"]])
return 1
```

只有 `_log/<date>.jsonl` 留痕；`_queue/claimed/<role>/<tid>.<att>.md`（票）与回盘后的 `inbox` 票正文都没写「上次为什么没过」。

## §二 判据 T21-1..T21-4

| # | 判据 | 要求 |
|---|---|---|
| T21-1 | 失败写回票面 | seal 失败时，若票仍在 `claimed/<role>/<tid>.<att>.md`，在其 front-matter 写 `seal_fail_count`（整数，累加）与 `last_seal_fail`（失败项以 `; ` 连接，总长 ≤200 字符）；同时 stderr 打印一行「已回传票面」提示 |
| T21-2 | 成功清除 | seal 通过时把 `seal_fail_count` 置 0、`last_seal_fail` 清空（或移除两字段），DONE 照常写 |
| T21-3 | best-effort | 票文件不存在/不可写时不抛异常，只 `log_line(..., "seal_fail_note_skip")`，seal 仍按原逻辑 return 1 |
| T21-4 | 沙箱单测 | tempfile 造票 + 造失败交付件：跑 3 次失败 → `seal_fail_count=3`、`last_seal_fail` 含首个失败项；补齐后 seal 通过 → 字段归零 |

## §三 交付要求

- **patch 文件域白名单**：`scripts/queue_ticket.py`、新建 `orchestrator/v1/tests/test_dev721_seal_fail_note.py`。**禁碰** `scripts/queue_monitor.py`（另单在改）、`data/`、`虚拟团队/`、卡片、台账、索引。
- **交付件**：首行 `# 交付：DS-DEV-721 …`；三必答三字段；`## Evidence Matrix` 七列 E1–E5 实值。
- **交付落点**：`虚拟团队/流转/_queue/outbox/DS-DEV-721.1/` + `seal --tid DS-DEV-721 --role dev --repo-root /home/super/workbuddy/fusion-trade`。
- 零写库；C8 双树 `^FAILED|^ERROR` diff 为空；不 commit。

*PM · 2026-12-27 · PM-1662 · 派单 DS-DEV-721*
