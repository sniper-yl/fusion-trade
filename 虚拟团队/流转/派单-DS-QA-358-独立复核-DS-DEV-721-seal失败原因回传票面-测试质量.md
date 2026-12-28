# 派单 · DS-QA-358 · 独立复核 DS-DEV-721 seal 失败原因回传票面 · 测试质量

> **单号** DS-QA-358｜**索引** #731｜**派单回合** PM-1677（2026-12-27 21:40）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-721（#726）attempt 1｜**基线** 施工 `eb52d52`；clean 树 `eb52d52`
> **前序**：PM-1677 粗评 **PASS**（clean 树独立 apply + 5 passed；与 718 三 patch 顺序共存 rc=0）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-358`（票 `_queue/inbox/DS-QA-358.1.md`，attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-721.1/交付-DS-DEV-721-seal失败原因回传票面-开发.md`（**4,727 B / `5e3a7637cfba180684882d34c4cc3f67`**）——先复算 MD5，不符即停手回报；
3. **patch**：`_queue/outbox/DS-DEV-721.1/patch-DS-DEV-721-seal失败原因回传票面-开发.patch`（**11,844 B / `39c82ad85c1ef62c4b8629cf11cb42c5`**；2 文件 = `scripts/queue_ticket.py` + 新测 `orchestrator/v1/tests/test_dev721_seal_fail_note.py`）；
4. **回执**：`_queue/outbox/DS-DEV-721.1/DONE_DS-DEV-721.md`（**251 B / `18131dfeb5e5e525216101fa35a658c6`**）；
5. **证据**：`_queue/outbox/DS-DEV-721.1/证据-E1..E5-*.txt` 5 件（机出，`scripts/fingerprint_check.py dump --tid DS-DEV-721`）：
   E1 `087def5bc3ee2f762e657eaf4141be6a`／E2 `a6c8479203868ac9c9ac3ea7b61f4d35`／E3 `fb17d93910a30961bf660bc6b0496e85`／E4 `5be1deeb124e17a0b6969b0b2786a6db`／E5 `c17450b3deb9c00b0fe813e7c77035d3`。

> 上述 5 项任一不符 → 判「复核错单」，停手回报，**不要**按记忆或邻单件继续。

## §二 判据

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE / 证据 5 件齐全，且 §一 五要素指纹全部复算一致 |
| C2 | patch 解出物 | `git apply --numstat` = `queue_ticket.py`（M，约 34+/0− 级）+ 新测（new file）；无第三个文件；**不得出现** `queue_monitor.py` / `data/` / 台账本体 |
| C3 | clean 树独立 apply | clean HEAD（`eb52d52`）worktree 内 `git apply --check` rc=0 → `git apply` rc=0 → `pytest test_dev721_seal_fail_note.py` **0 FAILED**（预期 5 passed），须自跑贴输出 |
| C4 | 与 718 共存 | 同树按 `718 定稿 b695c0a4…` → `718 R7 6a9fb9d4…` → `721 39c82ad8…` 顺序 apply 三次 rc=0（721 不依赖 718 未定稿内容） |
| C5 | T21-1 失败回传 | 沙箱实跑：连续 3 次 seal 失败 → 票面 `seal_fail_count` 累加 1/2/3、`last_seal_fail` 以 `; ` 连接且 **≤200 字符**、stderr 含「已回传票面」 |
| C6 | T21-2 成功归零 | seal 通过后 `seal_fail_count=0`、`last_seal_fail` 清空；无历史痕时**不写**任何字段（避免空转写盘） |
| C7 | T21-3 best-effort | 票缺失 / 票不可写时失败不阻断 seal 返回码，只落 `seal_fail_note_skip` 日志 |
| C8 | 零写库与零越界 | 全流程不写 `data/`、不写生产库；patch 白名单与派单一致；K-1 禁改路径 grep 零命中 |
| C9 | 回归 | 本单新增测试 + dev7xx 相关（716/718/719/720/721/status_board）**无新增 FAILED**（clean 树与主仓两口径都报数） |
| C10 | 报告格式 | 首行 `# 复核报告：DS-QA-358`；`## Evidence Matrix` 七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5）实值；结论写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL` |
| C11 | 独立性 | 不采信交付件 §三/§四 自述与 PM 粗评结论，须自行复现后判 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-358.1/复核报告-DS-QA-358-R11独立复核-DS-DEV-721-seal失败原因回传票面-测试质量.md`，随后 `seal --tid DS-QA-358 --role qa --repo-root /home/super/workbuddy/fusion-trade`。
- 纯只读；临时产物只放 `/tmp/qa358/`。
- 会话正文回报一行（结论 + clean 树计数 + C6/C7 判定）。

*PM · 2026-12-27 · PM-1677 · 派单 DS-QA-358（R11）*

## R2 · PM-1695 attempt 3 重派取件指纹（PM-1685 补证；优先于 §一 attempt 1 与 R7 旧指纹）

> PM-1685 打回首轮（形式与双树缺口），非 R11 技术 FAIL；#726 attempt 3 已补齐 E4 双树六件套与 E6 正式矩阵机检，seal 9/9 + queue accepted，粗评 PASS。本轮重点复核 **首屏产出会话声明、E4 双树六件套差分、E6 `validate_evidence_matrix=(True,[])`、C9 全组双树**；其余 C1–C8/C10/C11 可沿用技术结论但须复算指纹。

- 交付：`_queue/outbox/DS-DEV-721.3/交付-DS-DEV-721-seal失败原因回传票面-开发.md`（**3430 B / `f267b0d183865688a490b1a97dc14f9c`**）
- patch：`patch-DS-DEV-721-seal失败原因回传票面-开发.patch`（**8803 B / `b9d06718509bbe536d5534780c1eef8e`**，仅 1 文件新测 `orchestrator/v1/tests/test_dev721_seal_fail_note.py` 210+/0−；生产增量已随 `fe7ccbb` 入库）
- 回执：`DONE_DS-DEV-721.md`（**251 B / `2a23d3e95dd3677c5f37b4464aa2736a`**，stage=dev / attempt=3）
- 证据 6 件：E1 `ae69ae32308270ec77c899b3e1a0a91c`、E2 `e006acb102e160469b04b28ef7fade18`、E3 `b0668a43570bb46c09279dda5c99f270`、E4 `c93ee4eced486148db556c243279c114`（双树六件套 33P/3S → 38P/3S，FAILED/ERROR 集合差空）、E5 `6c7bde4f3a452bfb88ed5db9ee9cf8d6`、E6 `b1a3e7c031e52c6a15fa8e2015dfbdf7`（`_check_matrix=True`、`validate_evidence_matrix=(True,[])`）。
- 报告落点：`_queue/outbox/DS-QA-358.2/复核报告-DS-QA-358-R11独立复核-DS-DEV-721-seal失败原因回传票面-测试质量.md`；票 `_queue/inbox/DS-QA-358.2.md`。
