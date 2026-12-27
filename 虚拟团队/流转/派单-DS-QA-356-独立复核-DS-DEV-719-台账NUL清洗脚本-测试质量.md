# 派单 · DS-QA-356 · 独立复核 DS-DEV-719 台账 NUL 字节清洗脚本（只读扫描 + 可回滚清洗）· 测试质量

> **单号** DS-QA-356｜**索引** #729｜**派单回合** PM-1668（2026-12-27 20:30）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-719（#724）attempt 1｜**基线** 施工 `9cd2fd0`
> **前序**：PM-1668 粗评 **PASS**（无 CAVEAT；证据 5/5 复算一致；clean 树 7 passed；脚本只读扫描前后台账 SHA-256 不变）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-356`（票 `_queue/inbox/DS-QA-356.1.md`，领票后核对 attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-719.1/交付-DS-DEV-719-台账NUL清洗脚本-开发.md`（6,941 B / MD5 `f88c6881293e81d3cf5542b46b895253`）——**先复算 MD5，不符即停手回报**；
3. **patch**：`_queue/outbox/DS-DEV-719.1/patch-DS-DEV-719-台账NUL清洗脚本-开发.patch`（14,979 B / MD5 `1753831b75b634b4f7f3f32e5015f424`，2 文件：新建 `scripts/ledger_nul_clean.py` + 新建 `orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`）；
4. **回执**：`_queue/outbox/DS-DEV-719.1/DONE_DS-DEV-719.md`（251 B / MD5 `44874f5444f2264d8d324d194801e0d6`）；
5. **证据件**：`虚拟团队/流转/_evidence/DS-DEV-719/E1..E5-*.txt`（**5 件 / 4,041 B**）——逐件复算 MD5 与交付件 §四 表对拍（5/5）：
   - `E1-T19-sandbox.txt` 1,521 B `3cd8e1e91a51b924ffe59a4a61abc74e`
   - `E2-real-ledger-readonly.txt` 974 B `23b363a61a0d89a8b46bf1dad76377cd`
   - `E3-C8-double-tree.txt` 213 B `4d11f25f6fbeb0518eefd6ffdd5da304`
   - `E4-patch-apply-check.txt` 251 B `be41b4c44b7b369f94acd07decb5b103`
   - `E5-file-domain.txt` 842 B `ccd13a90745f65428739965c86fb6f86`

> 三项指纹（被复核交付件 MD5 `f88c6881…` / 产物目录前缀 `DS-DEV-719.1` / 证据 5 件集合）任一不符 → 判「复核错单」，停手回报。

## §二 判据 C1–C9（逐条给 PASS/FAIL + 证据）

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE 回执 / 证据 5 件均存在，size 与交付件 §三 表一致 |
| C2 | 证据 MD5 复算 | E1–E5 逐件 `md5sum` 与交付件 §四 表逐行对拍（5/5） |
| C3 | patch 解出物 | `+++` 两行 = 新建 `scripts/ledger_nul_clean.py` + 新建 `orchestrator/v1/tests/test_dev719_ledger_nul_clean.py`；在**干净 HEAD worktree**（`9cd2fd0`）`git apply --check` rc=0；无 717/718 的 hunk 夹带（grep `_session_done_path(role, tid, repo_root)` 与 `_artifact_manifest(outbox_dir, tid, role)` 应为 0） |
| C4 | T19-1 默认只读 | 沙箱造含 NUL 文件跑 `python scripts/ledger_nul_clean.py`（不传 `--apply`）→ 只打印 NUL 数/行号区间/前 40 字节上下文，**不写任何文件**（mtime/内容不变） |
| C5 | T19-2 清洗可回滚 | `--apply` 前必须 `--backup`（或 `--backup-dir`）；备份缺失/写失败即中止、原文件不动（exit≠0） |
| C6 | T19-3 后置校验 | 清洗后 `sha256(before.replace(b"\x00",b"")) == sha256(after)` 且 `after.count(b"\x00")==0`；任一不成立 → 用备份**原子回滚** + exit≠0 |
| C7 | T19-4 沙箱四路径单测 | `test_dev719_ledger_nul_clean.py` 覆盖 只读/apply/备份缺失中止/校验失败回滚 四路径，**clean worktree 全绿**（不得依赖真实台账或 `_queue`） |
| C8 | 零写库 + 台账未动 | patch 全文 `data/`、`.sql`、写台账 调用 0 命中；复核前 `sha256sum 虚拟团队/05-台账.md` 记录、复核后再取一次必须不变（**本单禁 `--apply` 真实台账**） |
| C9 | 报告格式 | 首行 `# 复核报告：DS-QA-356`；含 `## Evidence Matrix` 七列（size/MD5 实值禁占位符）；结论段写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；判 PASS_WITH_CAVEAT 时每条 CAVEAT 写明是否阻断结案 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-356.1/`，文件 `复核报告-DS-QA-356-独立复核-DS-DEV-719-台账NUL清洗脚本-测试质量.md`，随后 `seal --tid DS-QA-356 --role qa --repo-root /home/super/workbuddy/fusion-trade`。
- 纯只读：不写库、不改码、不 commit、不碰 `data/`；**禁止对真实 `虚拟团队/05-台账.md` 跑 `--apply`**（清洗由 PM 在本单 PASS 后手动执行，属 C-8 红线）；临时产物只放 `/tmp/qa356/`。
- 会话正文回报一行（结论 + 关键计数 + C-8 前后 SHA-256）。

*PM · 2026-12-27 · PM-1668 · 派单 DS-QA-356（R11）*
