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

## R8 · PM-1691 基线漂移注记（用户裁定 (a)，2026-12-28 16:45；本注记优先于 §二 C4 原「仅限直属」口径）

> 用户按 `纲领/03-开发规范.md` §⑥-A 第 6 条裁定：⑥-A 按脚本名定线、**未限制层级**；
> 仓内已入库先例 `scripts/sldev053/run_drift_recalibration.py`、`scripts/sldev054/run_dscr.py`；
> SL-DE-145 attempt 6 因 `scripts/slde145/` 下 6 个本线 .py 被 K-1 误拦（4h23m 饥饿）。

- **以新口径为准**：`SL_OWN_SCRIPT_RE` 改为 `^scripts/(?:slde|sld)[^/]*(?:/[^/]+)*\.py$`，
  放开 `scripts/slde*/**、scripts/sld*/**` 下 `.py`；任意命名子目录（scripts/sub/）与非 `.py` 仍拦。
- **首轮已过项不重跑**：C1–C3、C5–C10 及 C4 中已过的直属/红线/跨线项沿用首轮结论
  （首轮报告 `outbox/DS-QA-359.1/`，R7 PM-1684 仅因形式问题撤回放行依据、不撤已复算数值）；
  仅补核 **R8 delta**：正则新边界 4 例回归（slde/sld 命名子目录过、多层过、非 .py 拦）
  与任意子目录仍拦、SL-DE-145.6 真实 patch `_forbidden_path_hits` 为空。
- **基线漂移说明**：现网 `scripts/queue_ticket.py` 已按 R8 判 seal，但尚未入库
  （DS-DEV-722 attempt-2 代码待 R11 放行后立即提交）；复核报告须显式注明
  「现网代码 ≠ HEAD 入库基线，按 PM-1691 R8 口径验收」，不得据此误判基线不一致为越权改动。

## R9 · PM-1692 attempt 3 重派取件指纹（优先于 §一 attempt 1 旧指纹）

> #733 attempt 3 已重交、seal 9/9 并 queue accepted（`pm_inbox/_accepted/DS-DEV-722.md` attempt=3），粗评 PASS；本节指纹覆盖 §一 全部旧值，§一 其余取件流程不变。

- 交付：`_queue/outbox/DS-DEV-722.3/交付-DS-DEV-722-K1改路径判域-开发.md`（**4962 B / `9b441c77aa9590ae15dcac011d8960ec`**）
- patch：`patch-DS-DEV-722-K1改路径判域-开发.patch`（**15471 B / `f5adecfb55857d695cb36d14c400df8a`**，310 行 +212/−33，2 文件；对 clean HEAD `git apply --check rc=0`）
- 回执：`DONE_DS-DEV-722.md`（**251 B / `14ee8992300901ffac6a5979bfca3b29`**，stage=dev / attempt=3）
- 证据 7 件实算指纹：E1 `54b46e943004077d769935c8f7ceb55b`、E1b `8bfd58f3f3ccd45c113b0eb2fbae620f`、E1c `65e407fc09dfe0e326f64a5745a63794`、E2 `93147ebec86a9728d643a83ca5f48488`、E3 `052c940c407abed52fedd352beb585a6`、E4 `42c41a7cb6e7eaa2077a83e58a7da6f3`、E5 `a52f5d3e6377437990232b8656b03f9b`
- 报告落点不变：`_queue/outbox/DS-QA-359.2/复核报告-DS-QA-359-R11独立复核-DS-DEV-722-K1改路径判域-测试质量.md`；票 `_queue/inbox/DS-QA-359.2.md`；R8 delta 补核 + 首轮已过项不重跑仍按 R8 注记执行。

## R10 · PM-1694 attempt 4 重派取件指纹（C2 补正；优先于 R9 attempt 3 指纹）

> QA-359 attempt 2 R11 FAIL（C2 722.3 patch 漏新测文件）；#733 attempt 4 已按最小补正补交 2 文件自足 patch，seal 9/9 + queue accepted（attempt=4），粗评 PASS。本轮**仅补核 C2/C3 与 E6**，C1、C4–C10 及 R8 delta 10/10 沿用 attempt 2 已过结论，不重跑无关项。

- 交付：`_queue/outbox/DS-DEV-722.4/交付-DS-DEV-722-K1改路径判域-开发.md`（**4371 B / `caac5be884de029bc41c9c4d35d9c814`**）
- patch：`patch-DS-DEV-722-K1改路径判域-开发.patch`（**33890 B / `7375309773ef3a5387c2ef6e76524e18`**，698 行 +594/−33；`git apply --numstat` = `scripts/queue_ticket.py` 212/33 + `orchestrator/v1/tests/test_dev722_k1_path_domain.py` 382/0；clean HEAD `d93f942` apply --check rc=0）
- 回执：`DONE_DS-DEV-722.md`（**251 B / `6140805069745d9a38d7e999c9f22ffc`**，stage=dev / attempt=4）
- E1–E5/E1b/E1c 沿用 attempt 3 原指纹（见 R9）；新增 E6 `证据-E6-两文件patch自足性.log`（**621 B / `c40a60fda05b4b6d717fa17881b878fc`**，clean 树 apply + 两文件 cmp IDENTICAL + 仅凭 patch 跑新测 30 passed）。
- 报告落点：`_queue/outbox/DS-QA-359.3/复核报告-DS-QA-359-R11独立复核-DS-DEV-722-K1改路径判域-测试质量.md`；票 `_queue/inbox/DS-QA-359.3.md`。
