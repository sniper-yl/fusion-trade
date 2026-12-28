# 派单 · DS-QA-361 · 独立复核 DS-DEV-315 文档自检的远端核对修正 · 测试质量

> **单号** DS-QA-361｜**索引** #737｜**派单回合** PM-1696（2026-12-29 00:08）
> **角色**：测试/质量（QA）｜**优先级** P2｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-315（#642）attempt 1｜**基线** master `d93f942`
> **前序**：PM-1696 粗评 **PASS**（A–E 全过，10 例新测 + 全仓 651 passed/0 failed）

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-361`（票 `_queue/inbox/DS-QA-361.1.md`，attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-315.1/交付-DS-DEV-315-文档自检远端核对修正-开发.md`（**4108 B / `80572ea915ee9609c606abcedd8be27f`**）——先复算 MD5，不符即停手回报；
3. **patch**：`_queue/outbox/DS-DEV-315.1/patch-DS-DEV-315-文档自检远端核对修正-开发.patch`（**13449 B / `6c0cee9165f1af908d93196ca63f6afa`**，2 文件 = `scripts/doc_maintenance_check.py` 110+/17− + 新测 `orchestrator/v1/tests/test_dev315_doc_remote_check.py` 132+/0−）；
4. **回执**：`_queue/outbox/DS-DEV-315.1/DONE_DS-DEV-315.md`（**251 B / `633a488982cc9537c0161f6cf23428fc`**，stage=dev / attempt=1）；
5. **证据**：E1 `9a11eb585d999e16720f1c78a4135792`／E2 `90d7469eb3663c007a043d6ba5a95000`／E3 `376820cc953871d089c396c530ee3c85`／E4 `8850b090caaeb8840aa9586531a8fd2c`／E5 `5a0bc454e3f20409200cea26f759e37f`，全实算指纹。

> 任一不符 → 判「复核错单」，停手回报，不按记忆或邻单件继续。

## §二 判据 C1–C9

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 + 实算矩阵 | 交付/patch/DONE/E1–E5 指纹全一致；`_check_matrix=True` |
| C2 | patch 解出物 | `git apply --numstat` = §一 2 文件，clean HEAD apply 后逐字节与现网一致；无 `data/`、台账/索引/纲领 |
| C3 | 独立 apply 与自跑 | clean HEAD 独立树 apply rc=0；自跑 `test_dev315_doc_remote_check.py` 10 passed |
| C4 | 本机识别与降级 | 本机 `--with-remote` 直接本地核对不走 ssh；无凭据/不可达标「未核对」，状态不升 WARN/FAIL；Gitea 镜像分支/HEAD 可读 |
| C5 | token 安全 | 仅读 `GITEA_TOKEN` 或 `~/.config/fusiontrade/gitea.env`（用户 PM-1346 豁免仅该文件本身）；stdout/日志/交付件/台账/git 零明文 token |
| C6 | 只读零越界 | 脚本仍零写文件/零写库；复核纯只读，临时目录限 `/tmp/qa361/`；K-1 禁改域零命中 |
| C7 | 回归 | 全仓 pytest 无新增 FAILED（交付口径 651 passed/97 subtests/0 failed） |
| C8 | 报告格式 | 首行 `# 复核报告：DS-QA-361`；`## Evidence Matrix` 七列实值；结论 `PASS`/`PASS_WITH_CAVEAT`/`FAIL`；含产出会话声明 |
| C9 | 独立性 | 不采信交付件自述与 PM 粗评，自行复现后判 |

## §三 输出与 §十 锁定

- 报告落 `_queue/outbox/DS-QA-361.1/复核报告-DS-QA-361-R11独立复核-DS-DEV-315-文档自检远端核对修正-测试质量.md`，随后 `seal --tid DS-QA-361 --role qa --repo-root .`。
- ① 归属线：协调线（PM）；② 预取结案号按取号规则；③ 判据：C1–C9 全过；④ 交付物边界：本单复核报告 + DONE，禁扩缩、禁 `git add .` / `git add -A`。

*PM · PM-1696 · 派单 DS-QA-361（R11）*
