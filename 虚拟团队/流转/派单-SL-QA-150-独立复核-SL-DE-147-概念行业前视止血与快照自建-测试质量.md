# 派单 · SL-QA-150 · 独立复核 SL-DE-147 概念行业前视止血与快照自建 · 测试质量

> **单号** SL-QA-150｜**索引** #5072｜**派单** 策略线守门人（2026-12-28，回合 SL-402）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改现役表、不重抓外部源、不跑回测/OOS、不消耗 R3）
> **被复核单**：SL-DE-147（#5068，数据工程，attempt-3）｜**台账** SL-402｜**票** `_queue/inbox/SL-QA-150.1.md`

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-150`（票 `_queue/inbox/SL-QA-150.1.md`，领票后核对 attempt=1）；
2. **被复核件**：`虚拟团队/流转/_queue/outbox/SL-DE-147.3/交付-SL-DE-147-概念行业前视止血与快照自建-数据工程.md`（14,501 B / MD5 `c573864e8eb3ed48e82ce05010a212b1`；主仓 `流转/` 同稿）——**先复算 MD5，不符即停手回报**；
3. **守门人粗评**：`虚拟团队/流转/_queue/outbox/SL-DE-147.3/粗评-SL-DE-147-概念行业前视止血与快照自建-数据工程.md`（MD5 `4a1009d2fd3c16ef9f2e6bac090b5f23`；**粗评为「自查，非独立复核」，R11 须独立重跑，不采信其结论**）；
4. **派单原文**：`虚拟团队/流转/派单-SL-DE-147-概念行业前视止血与快照自建-数据工程.md`（8,459 B / MD5 `94f7a4ebac4faef95bc57dcef501580c`，含 R7 追加三轮）；
5. **补丁与证据**：`虚拟团队/流转/_evidence/SL-DE-147/patch-SL-DE-147-weekly_snapshot.patch`（20,740 B / `5ffe7a65af8a23b630ecd198dba54d09`）；证据 E1–E5 在 `虚拟团队/流转/_evidence/SL-DE-147/`（E1 `ae304265…` 100 B、E2 `b9b9317e…` 2,953 B、E3 `8fde12ea…` 970 B、E4 `710c5b11…` 447 B、E5 `a8d51a58…` 1,478 B）。

## §二 复核范围（只读）

- 脚本：`scripts/slde147_weekly_snapshot.py`（20,121 B / `f233d4033def0c31538278530757e4ef`）、`scripts/slde147_schedule_check.py`（6,311 B / `cc2bf670…`）、`scripts/slde147_asof_compare.py`（9,067 B / `407267c2…`）、`scripts/tests/test_slde147_weekly_snapshot.py`（15,728 B / `f99901e4…`）、`config/weekly_snapshot.yaml`（1,986 B / `685285ea…`）。
- 生产库：仅只读 URI `file:...?mode=ro`（可加 `immutable=1`）；禁写、禁改现役行、禁全表扫大表。
- 测试：允许在 `/tmp` 或 pytest `tmp_path` 建隔离夹具库（事后删除），不触碰生产库。

## §三 必核项（8 条）

1. **输入校验**：交付/粗评/派单/patch/E1–E5 的 size+MD5 复算；`check_delivery` 回执 stage=check 与交付一致。
2. **补丁重放**：`git archive HEAD` 空树中 `git apply --check` + `git apply`，重建 `scripts/slde147_weekly_snapshot.py` 的 MD5 应为 `f233d403…`。
3. **测试独立重跑**：`.venv/bin/python -m pytest scripts/tests/test_slde147_weekly_snapshot.py`，确认 30 passed 与 E1 一致；不得只看 E1 文本。
4. **F1（前视止血核心）**：独立审核 source_tag 锚点日并键方案（`{前缀}_c{源件数据日}_a{锚点日}`）——同源跨周快照共存不冲突、不删改历史 snapshot_date 行、PK/DDL 未改；读取侧 selector 只按 `snapshot_date <= t` 取最近快照（step-function PIT）；构造隔离夹具验证「信号日 t 不得读 >t 的成分」与跨周冲突场景。
5. **F2（调度与配置）**：核对 `config/weekly_snapshot.yaml` 字段（DB/证据/新鲜度/重试/日志）、`slde147_schedule_check.py` 的 cron 解析与 next_fire（croniter 与标准库 fallback 一致）、dry-run 只读；**核实判据 3「每周快照定时任务已上线」未落地的真实状态**（交付如实披露需用户/PM 宿主 crontab 注册）——如仍未上线，在报告明确记为部署前置，不得当作已交付上线。
6. **F3（as-of 对拍）**：独立核对 E3 JSON 与 `slde147_asof_compare.py` 输出（requests=0、concept `diff_concept_vs_base` 0/0、industry 行数/标签；只读 URI）。
7. **生产库只读核对**：`concept_membership` / `stock_industry` 各 snapshot_date 行数、去重成员、标签、历史行未动；与交付 §六/E5 数字逐项一致。
8. **红线**：R1–R12 + C1–C8 核对（零写库、零改现役行、只读、无第三套复权、无 `_scratch` 交付路径）；粗评 CAVEAT 1–4 逐条复核。

## §四 产出与回执

- 复核报告落 `outbox/SL-QA-150.1/复核报告-SL-QA-150-独立复核-SL-DE-147-概念行业前视止血与快照自建-测试质量.md`，首行 `# 复核报告：SL-QA-150`，含三必答声明 + Evidence Matrix（E 项 size/mtime/MD5/路径）；同稿复制到主仓 `虚拟团队/流转/`；全量证据件（如有）落 `虚拟团队/流转/_evidence/` 规范路径。
- 结论二选一：`PASS` / `PASS_WITH_CAVEAT` / `FAIL`（带明确缺陷编号与复现命令）；封票执行 `seal`，回执 stage=check、status=done。
- 禁写库、禁改交付件/派单/台账/索引/纲领；不代写守门人产出。
