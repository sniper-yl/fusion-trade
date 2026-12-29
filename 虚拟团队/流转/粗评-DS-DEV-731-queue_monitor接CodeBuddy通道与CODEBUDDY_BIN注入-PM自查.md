# 粗评：DS-DEV-731 · queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入 · PM 自查

> 单号 DS-DEV-731｜索引 #749｜承接角色 开发｜判定 **PASS_WITH_CAVEAT**（C1–C5 功能全过；4 条记录性 CAVEAT，不阻断放行 R11）
> 粗评人 PM（自查，非独立复核）｜日期 2026-12-29｜施工基线 `master@0f68ade6`；729 已先行结案入库
> 交付件 `虚拟团队/流转/交付-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-开发.md`（10,173 B / `0b1c0b82…`）｜patch `虚拟团队/流转/patch-DS-DEV-731-queue_monitor-codebuddy.patch`（22,167 B / `fac3f0fd…`）

## 一、受理检查

- 交付件首行 `# 交付：DS-DEV-731`、三必答齐；`## Evidence Matrix` 七列含 `解释器` 行 `3.14.10`；`interpreter_version_check.py` PASS。
- 证据矩阵 E1/E2/E3/E4/E5 与 E6 六件 MD5 逐件与磁盘实算一致（6/6 OK）。
- PM 补导出交付件与 patch 至 `虚拟团队/流转/` 根（与 outbox `.1` 逐字节一致）。

## 二、PM 独立复算

| 判据 | 复算结果 | 判定 |
|---|---|---|
| C1 通道接线 | `scripts/queue_monitor.py` 62,525 B / `7f183a0e…` 与 E1 及派单 G-4 基线逐字一致；`_role_poll_head_type` / `_codebuddy_spawn` / `poll_role` 链首 qa→codebuddy_oneshot，失败回退 zcode；定向 `test_codebuddy_poll_channel.py` 12 passed | PASS |
| C2 CODEBUDDY_BIN 注入 | `_resolve_codebuddy_bin`（env→已知 nvm→which）与 `_spawn_env` 注入保留显式指名不覆盖；给出 `建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md`（2,313 B / `d4edb3c5…`） | PASS |
| C3 真实 qa 票唤醒实测 | `poll-qa-real.log`（channel=codebuddy_oneshot，会话回复无票待命）、`qa-poll-real-session.jsonl`（7,676 B，model=never-stuck 无 cost 字段，侧边栏会话落盘）、`poll-qa-fallback.log`（坏 bin 回退 zcode_oneshot）三件 MD5 一致；未造票、未挪用他单 | PASS_WITH_CAVEAT |
| C4 729 无回归 | 729 `.venv/bin` PATH 前置完整保留（`_spawn_env` 原样），726 conflict/G-4 段未动，`codebuddy_oneshot.py` / `agents.yaml` / `loader.py` 未改 | PASS |
| C5 全量回归与零越权 | PM 干净 A/B（HEAD vs HEAD+731，同路径同环境 `FT_ZCODE_MODE=inline`）：基线 **3 failed / 724 passed / 3 skipped**，打 patch **3 failed / 736 passed / 3 skipped**，失败集逐条相同（3 项 `test_g4_fingerprint_check` 环境性），净增 +12 passed；零写库、零改 `data/`、零改纲领 | PASS |

## 三、CAVEAT 四条

1. **C3 自然触发缺项（交付方已如实声明）**：`_queue/inbox` 空 + `DS-QA-365.1` 在 `claimed/qa/`，完整 `queue_monitor` inbox 自然触发客观不可得；以 `poll_role("qa", ...)` 直接真实唤醒覆盖通道/侧边栏/零消耗/回退四项实质，待真实 qa 票进 inbox 时补验。
2. **交付件 §五 施工后 md5 与 E1 不一致**：§五写 `7cd43d48…`，E1 写 `7f183a0e…`；PM 实算 E1 与派单基线一致（`7f183a0e…`），§五属交付中途旧值未更新，无功能影响。
3. **回归通过数口径不一致**：交付件 C5 写 `744 passed, 0 failed`（施工 worktree 环境），PM 同环境干净 A/B 为 `3 failed/724P → 3 failed/736P`，失败集不变；「无新增失败」结论成立，数字以 PM 复算为准。
4. **仓库外建议文本未应用**：`建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md` 已落盘；`~/.orca/wb-sign-notify/wakeup_env.sh` 是否追加 `CODEBUDDY_BIN` 由用户/PM 另行裁定，未越界改仓库外文件。

## 四、结论

受理检查通过，粗评 **PASS_WITH_CAVEAT**；5 件源码/交付物入 HEAD `c9c64fee`；放行 R11 独立复核（测试质量，报告精确标题 `## Evidence Matrix`）。
