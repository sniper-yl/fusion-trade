# 派单 · DS-DEV-719 · 台账 NUL 字节清洗脚本（只读扫描 + 可回滚清洗）· 开发

> **单号** DS-DEV-719｜**索引** #724｜**派单回合** PM-1659（2026-12-27 19:14）
> **角色**：开发（DEV）｜**优先级** P2｜**线**：系统线 DS
> **基线** `8b4ae60`
> **依据**：DS-QA-353（#721）报告 C-5（实测 `虚拟团队/05-台账.md` 含 **2,529 个 NUL 字节**，8.4 MB）。

---

## §一 缺口

`虚拟团队/05-台账.md` 混入 NUL 字节（并行会话整文件重写/截断遗留），后果：

- 通用文本工具（Read 工具、部分编辑器）把它判为二进制 → 读不到；
- 下游 grep/sed 表现不稳定。

**本单只写脚本，不动台账**：清洗执行由 PM 在脚本验收后手动跑（台账是唯一权威，改它必须人闸）。

## §二 判据 T19-1..T19-4

| # | 判据 | 要求 |
|---|---|---|
| T19-1 | 默认只读 | `python3 scripts/ledger_nul_clean.py` 不传 `--apply` 时只打印：NUL 字节数、所在行号区间、每处前 40 字节上下文（NUL 以 `\x00` 转义显示）、建议动作；**不写任何文件** |
| T19-2 | 清洗可回滚 | `--apply` 前必须先 `--backup <路径>`（或 `--backup-dir <目录>`，默认 `虚拟团队/.backup/`）；备份缺失/写失败即中止，不动原文件 |
| T19-3 | 后置校验 | 清洗后自检：`sha256(before.replace(b"\x00", b"")) == sha256(after)` 且 `after.count(b"\x00") == 0`；任一不成立则用备份**原子回滚**并 exit≠0 |
| T19-4 | 沙箱单测 | 用 tempfile 造含 NUL 的假台账跑 4 条路径（只读 / apply / 备份缺失中止 / 校验失败回滚），断言字节级结果 |

## §三 交付要求

- **patch 文件域白名单**：`scripts/ledger_nul_clean.py`（新建）、`orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`（新建）。**禁碰** `虚拟团队/05-台账.md` 本体、`scripts/queue_*.py`、`data/`、卡片、索引。
- **交付件**：首行 `# 交付：DS-DEV-719 …`；三必答三字段；`## Evidence Matrix` 七列 E1–E5 实值。
- **交付落点**：`虚拟团队/流转/_queue/outbox/DS-DEV-719.1/` + `seal --tid DS-DEV-719 --role dev --repo-root /home/super/workbuddy/fusion-trade`。
- 只读扫描真实台账可跑（不改文件），把实测 NUL 数写进交付件；零写库；C8 双树 `^FAILED|^ERROR` diff 为空；不 commit。

*PM · 2026-12-27 · PM-1659 · 派单 DS-DEV-719*
