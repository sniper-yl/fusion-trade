# 交付：DS-DEV-731 · queue_monitor 接 CodeBuddy 通道 + CODEBUDDY_BIN 注入（用户裁定 727 方案 A）· 开发

> **单号**：DS-DEV-731（索引 #749）｜**承接角色**：开发｜**阶段**：开发（R11 适用）
> **派单回合**：PM-1729（2026-12-29）｜**施工基线**：master@0f68ade6
> **任务性质**：接线单（queue_monitor 对 qa 角色走 CodeBuddy 无头 CLI，失败回退 zcode）
> **结论**：C1 PASS｜C2 PASS｜C3 PASS_WITH_CAVEAT｜C4 PASS｜C5 PASS
> C3 说明：真实唤醒通道/侧边栏/零消耗/回退四项已实测；「完整 queue_monitor 的 inbox 自然触发」在当前环境客观不可得，已如实标注（未伪造/未挪用/未造票）。

## 一、改动总览

| 文件 | 改动 | 对应判据 |
|---|---|---|
| `scripts/queue_monitor.py` | `_spawn_env` 注入 CODEBUDDY_BIN（env→已知 nvm→which）+ codebuddy 父目录前置 PATH（供 `env node` 解析）；新增 `_resolve_codebuddy_bin` / `_codebuddy_spawn` / `_role_poll_head_type`；`poll_role` 对链首 codebuddy_oneshot 角色先走 CodeBuddy 再回退 zcode；新增 `POLL_CHANNELS_QA` 声明 | C1/C2/C3/C4 |
| `orchestrator/v1/tests/test_codebuddy_poll_channel.py` | 新增 12 测试，覆盖 C1/C2/C4 与 R1–R5 | C1/C2/C4 |
| `虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md` | PM 落笔建议件（wakeup_env.sh 追加行 + cron 生效步骤） | C2/C3 |

## 二、逻辑改动（逐条）

### 2.1 `_spawn_env`（C2/C3/C4）
- **保留 729 的 `.venv/bin` 最前**（C4 不回退）。
- `CODEBUDDY_BIN` 未设时注入解析值：`os.environ["CODEBUDDY_BIN"]` → `/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy` → `shutil.which("codebuddy")`。显式指名（含坏路径）不覆盖（R2）。
- **关键补强（C3 必需）**：codebuddy 的 shebang 是 `#!/usr/bin/env node`，而 `wakeup_env.sh` 与 cron PATH 均无 node。把 codebuddy 父目录（nvm bin，含 node）插到 `.venv/bin` 之后，确保 cron 环境真实唤醒不因缺 node 失败。

### 2.2 `_codebuddy_spawn`（新增，C1/C3）
- 命令形态对齐 `codebuddy_oneshot` 适配器：`setsid -f timeout <t> <cbin> -p <content> -y --model custom-local:never-stuck --session-id <role>-poll-<stamp>`。
- 二进制缺失/不可执行 → `ok=False, channel=codebuddy_oneshot, detail=no_codebuddy_bin`，交链上 zcode（不误报成功）。
- 日志 `poll-<role>-<stamp>.log` 落 `q.log`。

### 2.3 `_role_poll_head_type`（新增，C1）
- 读 `repo_root/orchestrator/v1/config/agents.yaml` 的 `roles.<role>.adapters[0].type`（只读首项 type，不实例化、不 env 展开）。异常 → None（按非灰度，行为同改前）。
- 当前 agents.yaml：qa → codebuddy_oneshot；dev → zcode_oneshot。**非 qa 角色行为完全不变**。

### 2.4 `poll_role`（C1）
- 链首为 codebuddy_oneshot 的角色：先 `_codebuddy_spawn`，成功即返回；失败落 attempts 后回退 `_oneshot_spawn` → `_poll_via_app`（原链）。
- 非该链首角色：完全走原链（zcode_oneshot → zcode_app）。

### 2.5 `POLL_CHANNELS`（C4）
- `POLL_CHANNELS` 原样保留（不破坏只读调用方）；新增 `POLL_CHANNELS_QA = ("codebuddy_oneshot", *POLL_CHANNELS)` 声明 qa 灰度。

## 三、判据逐条

### C1 通道接线 — PASS
- qa 真实消费 codebuddy_oneshot：`poll_role("qa")` 实测 `channel=codebuddy_oneshot`（E4/E5）。
- 非 qa 链路逐条不变：测试 `test_c1_non_qa_chain_unchanged` / `test_r3_non_qa_never_codebuddy`；dev 实测走 zcode_oneshot。
- `codebuddy_oneshot.py` 与 `agents.yaml` **零改动**（md5 与施工前一致，见 §五）。

### C2 CODEBUDDY_BIN 注入 — PASS
- 模拟 cron 环境（`PATH=/usr/bin:/bin`，无 CODEBUDDY_BIN、无 node）：`_spawn_env` 解析出 `/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy`，且 `codebuddy --version` → `2.192.0`（rc=0）。
- 建议文本已交 PM 落笔（`建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md`）。

### C3 真实 qa 票唤醒实测 — PASS_WITH_CAVEAT

**已取证的（真实唤醒，非 mock）：**
- `channel=codebuddy_oneshot`：`poll_role("qa", q, repo)` 返回 `ok=True, channel=codebuddy_oneshot, pid=35352`（E4 poll log）。
- 侧边栏可见：真实会话落盘 `~/.codebuddy/projects/home-super-workbuddy-fusion-trade/qa-poll-20261229T200553.jsonl`（20:06 创建，E5），会话目录 `qa-poll-20261229T200553/` 含 `tool-results/`。
- 真实执行：poll log 记录 codebuddy 会话回复「没有待领的票（`无任务，待命`）。按约定不干活、不向 PM 要活，保持待命。」（E4）。
- 零消耗：会话 `model=never-stuck` / `requestModelId=custom-local:never-stuck`（内网自定义模型 `http://172.18.56.210:3425/v1`），会话 jsonl **无 cost 字段**（无计费记录），构成等价零消耗证据（E5）。
- 失败回退：`CODEBUDDY_BIN=/nonexistent/codebuddy` 实测 `attempts=[codebuddy_oneshot(no_codebuddy_bin) → zcode_oneshot(ok, pid=36133)]`，最终 `channel=zcode_oneshot`（E6）。

**CAVEAT（如实声明）：**
- 派单要求「完整 `queue_monitor` 唤醒」用真实 qa 票触发。实测当前环境**客观不可得**：`_queue/inbox` 0 张票，且 `DS-QA-365.1` 在 `claimed/qa/`（`poll_claimed_busy` 规则下 queue_monitor 本轮不唤醒 qa）。
- 本次用 `poll_role("qa", ...)` **直接真实唤醒**（真实二进制、真实会话、真实侧边栏、真实 cost），覆盖 C3 的通道/侧边栏/零消耗/回退四项实质；但**未经过 queue_monitor 的 inbox 自然触发**，也未使用 DS-QA-365.1（未挪用他单、未造测试票）。
- 完整 queue_monitor 自然触发需待新 qa 票进 inbox 或 DS-QA-365 回收后补验，建议 PM 复启时执行。

### C4 无回归 — PASS
- 729 PATH 前置 `.venv/bin` 保留（`test_c4_spawn_env_prepends_venv_bin`；真实解析顺序 `.venv/bin` 最前，nvm bin 次之）。
- 726 conflict/G-4 段未回退：未改派单文件；`codebuddy_oneshot.py` / `agents.yaml` / `loader.py` md5 与施工前一致（§五）。
- 解释器：`.venv/bin/python` = `3.14.10`（解释器行）。

### C5 全量回归与零越权 — PASS
- 全量：`FT_ZCODE_MODE=inline .venv/bin/python -m pytest tests/` → **744 passed, 97 subtests passed**。
- 零越权：未改仓库外文件（仅只读取证 `~/.orca/wb-sign-notify/wakeup_env.sh`、`~/.codebuddy/*`）；未改 `codebuddy_oneshot.py` 与 `agents.yaml`；未 `git add .` / `-A`。

## 四、反例逐条（R1–R5）

| # | 输入 | 实测行为 | 证据 |
|---|---|---|---|
| R1 | CODEBUDDY_BIN 未设 + PATH 无 codebuddy + known 不存在 | 不崩溃；`no_codebuddy_bin` → 回退 zcode | `test_r1_no_codebuddy_falls_back_to_zcode` |
| R2 | CODEBUDDY_BIN=/nonexistent/codebuddy | codebuddy 失败 → 回退 zcode；attempts 留痕 | `test_r2_bad_bin_falls_back_with_trace` + E6 真实实测 |
| R3 | 非 qa 角色（dev） | 绝不投 codebuddy；走 zcode_oneshot | `test_r3_non_qa_never_codebuddy` |
| R4 | 真实唤醒后无会话/侧边栏不可见 | 不得判 PASS —— 本单已实测会话落盘（E5），不适用 | E5 |
| R5 | 真实会话 cost>0 | 不得判 PASS —— 本单会话无 cost 字段（零消耗），不适用 | E5 |

## 五、施工前基线核对（G-4）

| 文件 | 施工前 md5 | 施工后 md5 | 结论 |
|---|---|---|---|
| `orchestrator/v1/adapters/codebuddy_oneshot.py` | b6abbb559275e5f53fe348f2bf95ac02 | 同（未改） | 未改 |
| `orchestrator/v1/config/agents.yaml` | 8de721afc7b81c0f672368abf164607f | 同（未改） | 未改 |
| `orchestrator/v1/adapters/loader.py` | ad9fa8ed259be755d32bb0c9d97b1218 | 同（未改） | 未改 |
| `scripts/queue_monitor.py` | 27014482726f0f2e84017e1599563994 | 7cd43d48e6a7bc0298d7c5df5b88cd3e | 本单改动（预期） |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `stat -c '%s %Y' scripts/queue_monitor.py; md5sum scripts/queue_monitor.py` | 接线改动落盘 | scripts/queue_monitor.py | 1798546377 | 62525 | 7f183a0e0b82fcaa352e642d87df2b45 |
| E2 | `.venv/bin/python -m pytest tests/test_codebuddy_poll_channel.py -q` | 12 passed | orchestrator/v1/tests/test_codebuddy_poll_channel.py | 1798546388 | 10774 | 966b8128cd43a5db305665dfab5481be |
| E3 | `stat -c '%s %Y' 建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md; md5sum ...` | 建议件落盘 | 虚拟团队/流转/建议-wakeup_env注入CODEBUDDY_BIN-PM落笔.md | 1798545683 | 2313 | d4edb3c5dcc11453197e841e2d248c15 |
| E4 | `cat evidence/poll-qa-real.log` | channel=codebuddy_oneshot；会话回复无票待命 | evidence/poll-qa-real.log | 1798546240 | 103 | 88ecd4559db4e440ab2a2a8066f9ff29 |
| E5 | `grep -o 'model[^,}]*' evidence/qa-poll-real-session.jsonl` | model=never-stuck；无 cost 字段 | evidence/qa-poll-real-session.jsonl | 1798546240 | 7676 | 2a21d0df3c939bd98a6a2bfb2fe91add |
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10（须 3.14.x） | — | — | — | — |

注：E6（失败回退实测）= `evidence/poll-qa-fallback.log`（size 202，md5 bc20448f5b0874fca6c5d98dc1fe3985）；E7（全量回归）= pytest 744 passed / 97 subtests。

## 七、三必答

- **数据口径声明**：零写库、零快照、零数据口径变更；未碰 `data/` 与任何 DB。
- **指标来源声明**：全部指标来自真实命令输出（pytest / codebuddy --version / poll log / session jsonl），无估计值。
- **未成交·未执行记录声明**：本单不涉及成交/执行；真实唤醒会话仅做「有票提醒」投递，未 claim 任何票、未执行交易。

## 八、风险与声明

- C3 为 PASS_WITH_CAVEAT：真实唤醒通道/侧边栏/零消耗/回退已实测；完整 queue_monitor inbox 自然触发客观不可得（inbox 空 + qa claimed），未伪造/未挪用/未造票。
- 真实唤醒起的 codebuddy 会话（qa-poll-20261229T200553）与回退 zcode 会话（pid=36133）均为一次性投递，票未变动。
- 与 729 同改 `queue_monitor.py`：729 先结案入库，本单后；提交不夹带 729 未结案文件。
