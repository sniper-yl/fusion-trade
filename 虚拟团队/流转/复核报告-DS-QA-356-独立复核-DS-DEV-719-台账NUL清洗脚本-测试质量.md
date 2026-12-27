# 复核报告：DS-QA-356 · 独立复核 DS-DEV-719 台账 NUL 字节清洗脚本 · 测试质量

> **单号** DS-QA-356｜**索引** #729｜**被复核单** DS-DEV-719（#724）attempt 1｜**基线** 施工 `9cd2fd0`
> **派单回合** PM-1668（2026-12-27 20:30）｜**角色** 测试/质量（QA）｜**性质** R11 独立复核（纯只读：不写库、不改码、不 commit、不碰生产库目录）
> **结论**：**PASS**（C1–C9 全部通过；另记 1 项非阻断性派单文本勘误，见 §一末）

## 一、结论与判词

**PASS**。被复核交付物 `DS-DEV-719` 的只读扫描 + 可回滚清洗脚本，其四项验收（默认只读、备份前置与失败中止、后置校验与原子回滚、四路径单测）在**本次独立环境**全部复现一致；patch 在干净 HEAD `9cd2fd0` 上 `git apply --check` 与实落地均通过，落地字节与工作树逐字节一致；真实台账只读扫描前后 SHA-256 完全不变，零写入、零写库、零 commit。未发现红线或约束违背。

**非阻断性勘误（记录备查，不影响判词）**：派单 §一 第 3、4 项给出的 patch / DONE 回执 MD5（`1753831b75b634b4f7f3f32e5015f424`、`44874f5444f2264d8d324d194801e0d6`）与实物不符；实物为 patch `b983b22994b602b9794490197b3c784e`、DONE 回执 `c9e6ad817ae2af806c1a79644028bbdb`。两处 **size 完全一致**（14,979 B / 251 B），且实物 MD5 与盖章时机械写入的 `.accepted_manifest.json` 以及证据 E5 逐字节吻合，判定为**派单文本陈旧/笔误**，非交付物缺陷。派单 §一 的「三项指纹」门禁（被复核交付件 MD5 `f88c6881…` / 产物目录前缀 `DS-DEV-719.1` / 证据 5 件集合）全部相符，不构成「复核错单」。建议 PM 回改派单 §一 第 3、4 项 MD5 文本。

## 二、取件自检五要素

| # | 要素 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| 1 | 单号 attempt | DS-QA-356 第 1 次 | `claim` 返回 DS-QA-356（qa，第 1 次） | PASS |
| 2 | 被复核交付件 MD5 | `f88c6881293e81d3cf5542b46b895253` | `f88c6881293e81d3cf5542b46b895253`（6,941 B） | PASS |
| 3 | patch 2 文件 | 新建 `scripts/ledger_nul_clean.py` + 新建测试文件 | patch 头两处 `new file mode 100644`，blob `7cc919c`/`86873bb`，共 2 个 hunk | PASS |
| 4 | DONE 回执 | 存在 | `DONE_DS-DEV-719.md`（251 B） | PASS |
| 5 | 证据 5 件 | E1–E5 齐 | E1–E5 齐，size/MD5 见 §五 | PASS |

> 第 3、4 项 MD5 与派单文本不符，见 §一末勘误；以实物 + 机械 manifest + E5 为准。

## 三、判据 C1–C9 逐条

| # | 判据 | 要求 | 实测 | 判定 |
|---|---|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE / 证据 5 件存在，size 与交付件 §四 表一致 | 四件齐；E1–E5 size 1,521 / 974 / 213 / 251 / 842 与 §四 表逐行一致 | PASS |
| C2 | 证据 MD5 复算 | E1–E5 逐件 `md5sum` 与交付件 §四 表对拍 5/5 | 5/5 全中（见 §五 MD5 列） | PASS |
| C3 | patch 解出物 | `+++` 两行 = 两新建文件；干净 HEAD `9cd2fd0` `apply --check` rc=0；无 717/718 hunk 夹带 | 两处 `new file mode`；干净 worktree `apply --check` 与 `apply` 均 rc=0；夹带 grep `_session_done_path`/`_artifact_manifest` = **0** | PASS |
| C4 | T19-1 默认只读 | 沙箱含 NUL 文件跑（不传 `--apply`）→ 只打印统计/区间/上下文/建议动作，零写入 | 7 项单测含 `test_t19_1_default_readonly_*`，实跑全绿 | PASS |
| C5 | 备份前置/中止 | 备份缺失、写失败、目标已存在 → 中止且原文件不动 | `prepare_backup` 先于 `apply_clean`；目标已存在抛 `RuntimeError`；单测覆盖「无备份中止」「备份目录不可写中止」「目标已存在中止」三路径 | PASS |
| C6 | 后置校验/回滚 | `sha256(before.replace(NUL))==sha256(after)` 且 NUL=0；失败用备份原子回滚 | `apply_clean` 写前写后双校验；失败走 `atomic_write(ledger, backup_bytes)` 回滚；单测 `test_t19_3_post_verify_failure_rollback` 注入失败并逐字节恢复 | PASS |
| C7 | 四路径单测实跑 | T19-4 命令实跑全绿 | 本次在干净 `9cd2fd0` 应用 patch 后 `pytest -v` → **7 passed** | PASS |
| C8 | 无越界写 | 无生产库目录直接写、无 `.sql`、真实台账前后 SHA-256 不变 | patch 无 `data/`、无 `.sql`、无 sqlite；脚本写路径仅备份文件与目标台账（仅 `--apply`）；真实台账只读扫描前后 SHA-256 均 `ab033896…` | PASS |
| C9 | 测试文件权限 | 普通可读文件 | `-rw-rw-r--`，UTF-8 Python 脚本，可读 | PASS |

## 四、独立复算命令与实值

1. **patch 干净 HEAD 校验**：`git worktree add --detach 临时目录 9cd2fd0` → `git -C 临时目录 apply --check patch 文件` rc=0；`apply` 后 `diff -q` 两文件与工作树一致（`APPLIED_MATCHES_WORKTREE=YES`）。
2. **7 项沙箱单测**：在临时 worktree 的 `orchestrator/v1` 下 `.venv/bin/python -m pytest tests/test_dev719_ledger_nul_clean.py -v` → **7 passed**。
3. **真实台账只读扫描**：`.venv/bin/python scripts/ledger_nul_clean.py` → rc=0，`NUL 字节数: 2529`，`所在行号区间: 84874`；`sha256sum 虚拟团队/05-台账.md` 前后均为 `ab0338961e9ab07b4cf26b88e951b6afd97bffdb48a9cbf92faed84bba4deba3`；`git status --porcelain` 对台账与备份目录零变更。
4. **文件域**：`git status --porcelain -- scripts/ledger_nul_clean.py orchestrator/v1/tests/test_dev719_ledger_nul_clean.py` → 仅两条 `??`；`git log --all --grep=DS-DEV-719` 仅见 PM 粗评提交，无开发侧 commit。

> 说明：交付件 §四 记录台账 SHA-256 为 `29db8f92…`（交付时刻 19:38 的值）；本次复核时刻台账已正常增长为 `ab033896…`。C8 只判「同一次只读扫描前后不变」，本次实测前后一致，故 C8 成立；台账跨时刻变化属多会话并发写入的正常现象，不作为缺陷。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 沙箱 pytest -v 四路径 | 7 passed，只读/清洗/备份失败中止/后置失败回滚全过 | `虚拟团队/流转/_evidence/DS-DEV-719/E1-T19-sandbox.txt` | 1798371898 | 1521 | 3cd8e1e91a51b924ffe59a4a61abc74e |
| E2 | 真实台账只读扫描 + 前后 sha256 | rc=0，NUL=2529，行 84874，前后 sha256 一致 | `虚拟团队/流转/_evidence/DS-DEV-719/E2-real-ledger-readonly.txt` | 1798371899 | 974 | 23b363a61a0d89a8b46bf1dad76377cd |
| E3 | 干净归档 vs 工作树双树对拍 | 658 passed vs 672 passed，失败差异为空 | `虚拟团队/流转/_evidence/DS-DEV-719/E3-C8-double-tree.txt` | 1798372104 | 213 | 4d11f25f6fbeb0518eefd6ffdd5da304 |
| E4 | 干净 9cd2fd0 apply --check | rc=0，仅白名单两文件 | `虚拟团队/流转/_evidence/DS-DEV-719/E4-patch-apply-check.txt` | 1798372110 | 251 | be41b4c44b7b369f94acd07decb5b103 |
| E5 | 文件域 + 台账 sha256 + stat/md5sum | 仅两新建文件，台账 sha256 未变，三产物指纹齐备 | `虚拟团队/流转/_evidence/DS-DEV-719/E5-file-domain.txt` | 1798372114 | 842 | ccd13a90745f65428739965c86fb6f86 |

> 上表 E1–E5 为被复核单 `DS-DEV-719` 的证据件；本次复核已逐件 `md5sum` 复算，5/5 与交付件 §四 表一致。

## 六、四项反证逐条

1. **只读性反证**：默认分支 `if not args.apply: print_scan 后 return 0`，扫描路径无任何写模式 `open` 或 `atomic_write`；真实台账扫描前后 SHA-256 不变，反证不成立（脚本确为默认只读）。
2. **刷白反证**：清洗语义为逐字节 `before.replace(b"\x00", b"")`，后置校验断言 `sha256(before.replace(b"\x00", b"")) == sha256(after)` 且 `after.count(b"\x00") == 0`，等价于「仅删 NUL、不重排/不改行尾/不解码」；单测以字节级断言覆盖，反证不成立。
3. **落点反证**：写路径仅两处——备份文件（默认 `虚拟团队/.backup/`）与目标台账（仅 `--apply`）；无生产库目录写入、无 `.sql`、无 sqlite；patch 域仅两新建文件。落点无越界，反证不成立。
4. **C-1 越界反证**：patch 在干净 HEAD `9cd2fd0` 应用后与工作树逐字节一致，无 717/718 的 `_session_done_path`/`_artifact_manifest` hunk 夹带（grep=0），未触碰他单文件。反证不成立。

## 七、三必答三字段

- **数据口径声明**：唯一数据对象为 `虚拟团队/05-台账.md` 原始字节流；清洗口径为逐字节剔除 `\x00`（`before.replace(b"\x00", b"")`），不解码、不重排、不改行尾、不触碰任何其他文件；本次实测真实台账 NUL = 2,529，行号 84874，只读扫描前后 SHA-256 均为 `ab0338961e9ab07b4cf26b88e951b6afd97bffdb48a9cbf92faed84bba4deba3`。
- **指标来源声明**：NUL 字节数、行号区间、每处前 40 字节上下文均由 `scripts/ledger_nul_clean.py` 的 `scan_nul()` 对台账实际字节流实跑得出；沙箱断言与后置校验取自 `apply_clean`/`post_verify` 实跑；E1–E5 为对应实跑产物，非人工改写。
- **未成交·未执行记录声明**：本次复核无交易动作、无写库、无 commit、未对真实台账执行 `--apply`（派单 §二 要求只读扫描实测，清洗须由 PM 人闸执行）；生产库目录零写入。

## 八、R11 复核声明（签字）

本报告由测试/质量角色**独立完成**：结论不采信开发方文字自述，全部判据以本次独立复跑（干净 HEAD 应用 patch、7 项单测、真实台账只读扫描、逐件 MD5 复算）的实测值为准；未读取被复核单之外的他人结论作为依据，未改动被复核件与生产库。复核过程为纯只读，未写库、未改码、未 commit。

*测试/质量 · 2026-12-27 · DS-QA-356 · R11 复核第 1 次*
