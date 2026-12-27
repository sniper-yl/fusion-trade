# 交付：DS-DEV-719 · 台账 NUL 字节清洗脚本（只读扫描 + 可回滚清洗） · 开发 · 第 1 次

> **单号** DS-DEV-719｜**索引** #724｜**票** `_queue/claimed/dev/DS-DEV-719.1.md`（attempt=1，stage=check）
> **承接角色** 开发（系统线）｜**优先级** P2｜**线**：系统线 DS
> **派单基线** `8b4ae60`；施工时 HEAD = `9cd2fd0`（PM-1663 临时落码 717 接缝 B；本 patch 已在 clean HEAD 归档上 `git apply --check` 通过）
> **结论**：T19-1 / T19-2 / T19-3 / T19-4 全部满足；实测真实台账 NUL = **2,529**（行号 84874，8,416,876 字节），只读扫描前后台账 SHA-256 不变；零写库；不 commit。

## §一 三必答三字段

- **数据口径声明**：唯一数据对象为 `虚拟团队/05-台账.md` 原始字节流；清洗口径为逐字节剔除 `\x00`（`before.replace(b"\x00", b"")`），不解码、不重排、不改行尾、不触碰任何其他文件；实测原台账 2,529 个 NUL 全部集中在第 84874 行（offset 7963481–7966009），只读扫描前后 SHA-256 均为 `29db8f92da05f8962bcded0d292f5a37f97d37b8a5fcbc649ffbec1da978cfbe`。E1–E5 实值见 §四。
- **指标来源声明**：NUL 字节数、行号区间、每处前 40 字节上下文均由 `scripts/ledger_nul_clean.py` 的 `scan_nul()` 对台账实际字节流实跑得出；沙箱断言与后置校验（`sha256(before.replace(b"\x00", b"")) == sha256(after)` 且 `after.count(b"\x00") == 0`）由 `orchestrator/v1/tests/test_dev719_ledger_nul_clean.py` 7 条 pytest 实跑；C8 双树 `^FAILED|^ERROR` diff 由 clean HEAD 归档与当前工作树对跑得出。全部为本机实跑命令输出，见 §三/§四。
- **未成交·未执行记录声明**：无交易动作、无写库、无 commit。未执行项：未对真实台账跑 `--apply`（派单 §三要求只读扫描实测 + 人闸执行清洗，脚本已实现完整 `--apply`/备份/校验/回滚能力并在沙箱四路径验证）；生产库零写入。

## §二 改动清单

| # | 文件 | 改动 | 判据 |
|---|---|---|---|
| 1 | `scripts/ledger_nul_clean.py`（新建，204 行） | 默认只读扫描：打印 NUL 字节数、行号区间、每处前 40 字节上下文（NUL 转义为 `\x00`，换行/制表符单行转义）、建议动作，零写入；`--apply` 强制先 `--backup <路径>` 或 `--backup-dir <目录>`（默认 `虚拟团队/.backup/`），备份目标已存在/写失败/回读不一致即中止且不动原文件；清洗走同目录临时文件 + fsync + `os.replace` 原子写；后置自检 `sha256(before.replace(b"\x00", b"")) == sha256(after)` 且 `after.count(b"\x00") == 0`，失败用备份原子回滚并 exit≠0 | T19-1 / T19-2 / T19-3 |
| 2 | `orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`（新建，7 条单测） | 全部在 `tmp_path` 沙箱假台账上跑：①默认只读打印统计/区间/上下文/建议动作且零写入；②`--apply --backup` 显式备份 + 备份目录模式 + 哈希/NUL 字节级断言；③备份写失败与备份目标已存在中止且原文件不变；④注入落盘后校验失败逼出备份原子回滚并逐字节恢复；⑤`scan_nul`/`post_verify` 辅助断言 | T19-4 |

## §三 验收命令与实测值

| # | 命令 | 实测结果 |
|---|---|---|
| T19-1 | `.venv/bin/python scripts/ledger_nul_clean.py` | rc=0；`NUL 字节数: 2529`、`所在行号区间: 84874`、`每处前 40 字节上下文` 输出 2,529 行 `ctx=...\x00` + `建议动作`；台账 SHA-256 前后一致（只读，未写任何文件） |
| T19-2 | 沙箱 `--apply --backup <路径>` / `--apply --backup-dir <目录>`；`--backup-dir <不可写路径>`；`--backup <已存在文件>` | 正常路径备份字节 == 原台账、清洗后字节 == `before.replace(b"\x00", b"")`；备份写失败/目标已存在路径 rc≠0 且原台账逐字节未变 |
| T19-3 | 沙箱 `apply_clean(..., verifier=broken_verify)`（二次调用注入失败） | rc=1、`rollback=True`、错误信息含 `injected post-verify failure`，台账逐字节恢复为含 NUL 的原文件，备份完整 |
| T19-4 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/test_dev719_ledger_nul_clean.py -v` | **7 passed in 1.01s** |
| C8 双树 | clean HEAD 归档 vs 工作树分别跑 `env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest -q --tb=no` | baseline **658 passed**，工作树 **672 passed**（+14），两树 `^FAILED|^ERROR` diff 为空（`EMPTY_DIFF_OK`） |
| patch | `git archive HEAD \| tar -x -C <tmp> && git -C <tmp> apply --check <patch>` | PASS（rc=0），仅含白名单两文件 |
| 文件域 | `git status --porcelain -- scripts/ledger_nul_clean.py orchestrator/v1/tests/test_dev719_ledger_nul_clean.py` | 仅 `??` 两新建文件；台账本体 SHA-256 未变；`scripts/queue_*.py`、卡片、索引未触碰；零写库；不 commit |

## §四 Evidence Matrix（七列 E1–E5 实值）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/test_dev719_ledger_nul_clean.py -v` | 7 passed in 1.01s；沙箱只读/清洗/备份失败中止/后置校验失败回滚四路径全过 | `虚拟团队/流转/_evidence/DS-DEV-719/E1-T19-sandbox.txt` | 1798371898 | 1521 | 3cd8e1e91a51b924ffe59a4a61abc74e |
| E2 | `.venv/bin/python scripts/ledger_nul_clean.py` + `sha256sum 虚拟团队/05-台账.md` 前后对拍 | rc=0，NUL=2529，行号区间 84874，2,529 行转义上下文，台账 SHA-256 前后一致（YES） | `虚拟团队/流转/_evidence/DS-DEV-719/E2-real-ledger-readonly.txt` | 1798371899 | 974 | 23b363a61a0d89a8b46bf1dad76377cd |
| E3 | clean HEAD 归档 vs 工作树 `env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest -q --tb=no` 双树对拍 | 658 passed vs 672 passed；`^FAILED|^ERROR` diff 为空 `EMPTY_DIFF_OK` | `虚拟团队/流转/_evidence/DS-DEV-719/E3-C8-double-tree.txt` | 1798372104 | 213 | 4d11f25f6fbeb0518eefd6ffdd5da304 |
| E4 | `git archive HEAD \| tar -x -C <tmp> && git -C <tmp> apply --check <patch>` | PASS（rc=0）；patch 含 `scripts/ledger_nul_clean.py`、`orchestrator/v1/tests/test_dev719_ledger_nul_clean.py` 两文件 | `虚拟团队/流转/_evidence/DS-DEV-719/E4-patch-apply-check.txt` | 1798372110 | 251 | be41b4c44b7b369f94acd07decb5b103 |
| E5 | `git status --porcelain -- <白名单两文件>` + `sha256sum 虚拟团队/05-台账.md` + `stat`/`md5sum` | 仅两新建文件；台账 SHA-256 未变；script mtime=1798371480 size=8440 md5=eff7ad75797e304b6672c2a80b7e3bef；test mtime=1798371541 size=5748 md5=27ddc24b325d20e0d36fd7260a8edd28；patch mtime=1798371884 size=14979 md5=b983b22994b602b9794490197b3c784e | `虚拟团队/流转/_evidence/DS-DEV-719/E5-file-domain.txt` | 1798372114 | 842 | ccd13a90745f65428739965c86fb6f86 |

*开发 · 2026-12-27 · DS-DEV-719 · 交付第 1 次*
