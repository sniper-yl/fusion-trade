```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: []
  parallel_ok: true
```

# 派单：DS-QA-367 · R11 独立复核 DS-DEV-731 queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入 · 测试质量

> **单号** DS-QA-367｜**索引** #753｜**派单回合** PM-1737（2026-12-29）
> **承接角色**：测试质量（R11 独立复核，只读）｜**优先级** P1
> **被复核单**：DS-DEV-731（#749）· 第 1 次交付
> **施工基线**：`master@0f68ade6`；729 已先行结案入库（HEAD `8f3d6988`），本单入库 HEAD `c9c64fee`

## §零 前置状态核实表

| 核查项 | 核查命令 | 核查结果 | 核查人/时间 |
|---|---|---|---|
| 被复核单状态 | 索引 #749 | 已派发 → 本单受理通过 → 待复核（PM-1737） | PM 2026-12-29 |
| 交付件 | `虚拟团队/流转/交付-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-开发.md` | 10,173 B / `0b1c0b82878d074655b238cdd5a70c6c` | PM 2026-12-29 |
| patch | `虚拟团队/流转/patch-DS-DEV-731-queue_monitor-codebuddy.patch` | 22,167 B / `fac3f0fd0f1af5fa4cc78993961e730d` | PM 2026-12-29 |
| PM 粗评 | `虚拟团队/流转/粗评-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-PM自查.md` | PASS_WITH_CAVEAT（C1–C5 功能全过，4 条 CAVEAT） | PM 2026-12-29 |

## §一 取件指纹（被复核单交付物，只读）

| 文件 | size(B) | MD5 |
|---|---|---|
| `虚拟团队/流转/交付-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-开发.md` | 10173 | `0b1c0b82878d074655b238cdd5a70c6c` |
| `虚拟团队/流转/patch-DS-DEV-731-queue_monitor-codebuddy.patch` | 22167 | `fac3f0fd0f1af5fa4cc78993961e730d` |
| `虚拟团队/流转/粗评-DS-DEV-731-queue_monitor接CodeBuddy通道与CODEBUDDY_BIN注入-PM自查.md` | 3723 | `8bb50cd070ea3b0365521ee9f5f5dc5d` |

## §二 复核判据（C1–C5 + R1–R5，须独立复算，不采信交付件/PM 自述）

1. **C1 通道接线**：`_role_poll_head_type` / `_codebuddy_spawn` / `poll_role` 仅 qa 链首走 codebuddy_oneshot、失败回退 zcode；非 qa 链路逐条不变；定向 `test_codebuddy_poll_channel.py` 12 passed。
2. **C2 CODEBUDDY_BIN 注入**：`_resolve_codebuddy_bin`（env→已知 nvm→which）在 cron 环境解析真实二进制；显式指名（含坏路径）不覆盖；729 `.venv/bin` PATH 前置完整保留。
3. **C3 真实唤醒实测**：`poll-qa-real.log` channel=codebuddy_oneshot、侧边栏会话 `qa-poll-real-session.jsonl` 落盘且无 cost 字段、`poll-qa-fallback.log` 回退 zcode；独立核 MD5 与会话原文，禁 mock/造票。
4. **C4 证据矩阵与解释器**：交付件 `## Evidence Matrix` 七列含 `解释器` 行 `3.14.10`，`interpreter_version_check.py` PASS；E1–E5 与 E6 MD5 逐件实算一致。
5. **C5 全量回归与边界**：干净 A/B 失败集逐条相同（PM 实测 `3 failed/724 passed` vs `3 failed/736 passed`，净增 +12）；零写库、零改 `data/`、零改纲领正文、`codebuddy_oneshot.py`/`agents.yaml`/`loader.py` 未改。
6. **反例 R1–R5**：无 bin 回退、坏 bin 回退留痕、非 qa 绝不投 codebuddy、侧边栏不可见不得判 PASS、cost>0 不得判 PASS。

## §三 CAVEAT 四条（须独立核实，不得采信自述）

1. 完整 `queue_monitor` inbox 自然触发未执行（inbox 空 + qa claimed）；以 `poll_role("qa", ...)` 真实唤醒替代四项实质覆盖。
2. 交付件 §五 施工后 queue_monitor.py md5 `7cd43d48…` 与 E1 `7f183a0e…` 不一致（PM 实算 E1 正确）。
3. 交付件 C5 写 `744 passed, 0 failed`，PM 干净 A/B 为 `3 failed/724P → 3 failed/736P`，结论「无新增失败」成立但数字以独立复算为准。
4. 仓库外 `wakeup_env.sh` 注入建议仅出文本、未改仓库外文件。

## §四 纪律

- R11 只读；报告标题须精确 `## Evidence Matrix`，含 `解释器` 行 `3.14.10`；结论字段 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`；三必答齐全。
- 不采信开发/PM 自述，全部命令独立实跑并把输出落盘留证；禁写库、禁改 `data/`、禁代签结案。
- 五步流程：受理检查 → PM 粗评 → R11 独立复核 → 结案评审 → 结案/闭环 → git 逐文件点名提交。
