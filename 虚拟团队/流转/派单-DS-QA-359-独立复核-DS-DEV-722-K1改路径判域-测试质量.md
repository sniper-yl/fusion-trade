# 派单 · DS-QA-359 · 独立复核 DS-DEV-722 K-1 禁改路径改「patch 目标路径判域 + 本线豁免」· 测试质量

> **单号** DS-QA-359｜**索引** #734｜**派单回合** PM-1682（2026-12-28 06:50）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-722（#733）attempt 1｜**基线** 施工 `087f138`；现 HEAD `139a8fd`
> **前序**：PM-1682 粗评 **PASS**（patch 对 clean HEAD 独立 apply rc=0、解出物与工作区逐字节一致、新测 16/16；G-4 工具 `.log` 扫描域缺陷已修并复跑 PASS）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-359`（票 `_queue/inbox/DS-QA-359.1.md`，attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-722.1/交付-DS-DEV-722-K1改路径判域-开发.md`（**7,145 B / `8da44cbcc99f689c4bf6fd1a2916743b`**）——先复算 MD5，不符即停手回报；
3. **patch**：`_queue/outbox/DS-DEV-722.1/patch-DS-DEV-722-K1改路径判域-开发.patch`（**22,510 B / `2fcff0aab9597449cbfb5b3b9d12a772`**；2 文件 = `scripts/queue_ticket.py` + 新测 `orchestrator/v1/tests/test_dev722_k1_path_domain.py`）；
4. **回执**：`_queue/outbox/DS-DEV-722.1/DONE_DS-DEV-722.md`（**251 B / `071c3f91a3270d427e793f9147b0834f`**）；
5. **证据**：`_queue/outbox/DS-DEV-722.1/证据-E1..E5-*.log` 5 件（机出，`scripts/fingerprint_check.py dump --tid DS-DEV-722`）：
   E1 `7aa4d8678fa9229ea7209683d06e0b5b`／E1b `a4634f8b7d19d0380b301384a2e406f7`／E2 `e5b6563e6b823fb00322deb9d94dac1d`／E3 `af1b6a60e694f93427e8ad1e136b51e9`／E4 `5c1c818074c2f7d760f988c0d276b277`／E5 `348bf4ccade0fd7e34318c2cfff53047`。

> 上述 5 项任一不符 → 判「复核错单」，停手回报，**不要**按记忆或邻单件继续。

## §二 判据

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 | 交付件 / patch / DONE / 证据 6 件齐全，且 §一 五要素指纹全部复算一致 |
| C2 | patch 解出物 | `git apply --numstat` = `queue_ticket.py`（M）+ 新测（new file）；无第三个文件；**不得出现** `queue_monitor.py` / `data/` / 台账本体 |
| C3 | clean 树独立 apply | clean HEAD（`139a8fd`）worktree 内 `git apply --check` rc=0 → `git apply` rc=0 → `pytest test_dev722_k1_path_domain.py` **0 FAILED**（预期 16 passed），须自跑贴输出 |
| C4 | K-1 判域三态 | 沙箱实跑 seal 机械体检三态：①SL 票（正文/patch 提及 `data/` 与 `SL-*`、patch 目标 `src/factors/`）→ **通过仅告警**；②纯文档无 patch → **不拦**；③DS 票 patch 目标命中禁改域（`data/**` / `config/*_connector.json` / 跨线代码）→ **判失败**。三态全部按设计口径 |
| C5 | 契约兼容 | `check_delivery` 签名与调用方兼容（向后兼容，无破坏性签名变更）；`_patch_target_paths` 解析覆盖 `diff --git` / `---` / `+++` / rename 行，rename/copy 目标路径纳入判域 |
| C6 | 线别豁免 | `ticket_line()` 线别口径对齐 `orchestrator/v1/state_map.py::line_section`（DS/SL 前缀）；SL 票正文提及 `SL-*` 单号与 `data/` 路径**不判失败** |
| C7 | 零写库与零越界 | 全流程不写 `data/`、不写生产库；patch 白名单与派单一致 |
| C8 | 回归 | 本单新增测试 + dev7xx 相关（716/718/719/720/721/722/status_board）**无新增 FAILED**（clean 树与主仓两口径都报数） |
| C9 | 报告格式 | 首行 `# 复核报告：DS-QA-359`；`## Evidence Matrix` 七列（E 项/命令/输出摘要/产物路径/mtime/size/MD5）实值；结论写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL` |
| C10 | 独立性 | 不采信交付件 §三/§四 自述与 PM 粗评结论，须自行复现后判 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-359.1/复核报告-DS-QA-359-R11独立复核-DS-DEV-722-K1改路径判域-测试质量.md`，随后 `seal --tid DS-QA-359 --role qa --repo-root /home/super/workbuddy/fusion-trade`。
- 纯只读；临时产物只放 `/tmp/qa359/`。
- 会话正文回报一行（结论 + clean 树计数 + C4 三态判定）。

*PM · 2026-12-28 · PM-1682 · 派单 DS-QA-359（R11）*
