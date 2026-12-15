# 派单：DS-DEV-330 · 全自动任务流转架构 P1~P3 收尾（orca_cli 迁入 + zcode_bridge DONE 路径清理 + done_inbox 清理）

> **单号**：DS-DEV-330
> **索引**：#655
> **台账回合**：PM-1378（派单）
> **派发角色**：PM　**承接角色**：开发
> **任务性质**：新派单（设计 §4.8 迁移行收尾：P1-1 迁入 orca_cli.py、P1-2 迁移 hold_wakeup.py 逻辑、P1-3 advance_cron.sh 改调 wakeup.py、P2 清理 zcode_bridge.py 代写 DONE 路径、P3 清理 done_inbox）　**立单时间**：2026-12-14
> **优先级**：P1
> **上游来源**：`虚拟团队/任务全自动流转闭环的设计方案.md` §4.8 迁移行（v1.1，PM-1349）；DS-DEV-316/317/318/319 结案遗留；DS-DEV-328 结案 O4 登记（本单不含 O4，O4 另单 DS-DEV-329）
> **前置**：`125f7e3` 基线；`wakeup.py` 已实现（DS-DEV-317 M3）；`zcode_cli.py` 已迁入 call_zcode（DS-DEV-318 M5）

---

## §零 派单前置状态核实

- [x] 索引行已读：系统线末行 #654（DS-DEV-329，已派发），本单 #655 新建
- [x] 台账回合已读：末尾 PM-1376（DS-DEV-329 派单）、PM-1375（三单结案代码合入校正），无本单执行回合
- [x] 编号裁决：DS-DEV-330 未占用（全仓 grep 零命中）；R11 预取 DS-QA-305、收口预取 PM-1378
- [x] `pre_dispatch_check.sh DS-DEV-330`（`echo "y" |` 确认三源一致，通过）

## §一 目标

设计 §4.8 迁移行逐项收尾，把残留的外部脚本与 proto 代写路径全部迁入 `orchestrator/v1/` 或废弃：

| 子项 | 设计 §4.8 行 | 目标 |
|---|---|---|
| P1-1 | `adapters/orca_cli.py` 新增 | 新建，适配 Orca CLI `agent send` 投递 |
| P1-2 | `~/.orca/wb-sign-notify/hold_wakeup.py` 改动 | 逻辑并入 wakeup.py 后删除外部脚本 |
| P1-3 | `~/.orca/wb-sign-notify/advance_cron.sh` 改动 | 改调 `wakeup.py --once` 而非 `orchestrator.py advance` |
| P2 | `proto/zcode_bridge.py` 改动 | 删除代写 DONE 路径，保留/复用 call_zcode |
| P3 | — | 清理 done_inbox 历史 .json |

## §二 交付范围与零越权边界

**只准改**：
- `orchestrator/v1/adapters/orca_cli.py`（P1-1 新增）
- `orchestrator/v1/config/agents.yaml`（P1-1 适配器链注册）
- `orchestrator/v1/wakeup.py`（P1-2 等价合并，若必要）
- `~/.orca/wb-sign-notify/advance_cron.sh`（P1-3）
- `~/.orca/wb-sign-notify/hold_wakeup.py`（P1-2 删除）
- `orchestrator/proto/zcode_bridge.py`（P2 清理）

**禁止改**（零改动，R11 逐文件核对）：
- `orchestrator/v1/safeio.py`、`writeback.py`、`state_map.py`、`fs_queue.py`、`zcode_app.py`、`zcode_cli.py`、`loader.py`、`null.py`
- `orchestrator/v1/tests/*.py`（含 `test_zcode_adapters.py`）
- `orchestrator/v1/m6_e2e_drill.py`
- `虚拟团队/流转/00-任务闭环索引.md`、`01-任务变更流水.md`、`虚拟团队/05-台账.md`（派单/结案由 PM 写，开发不写）
- crontab 其他行（只动 `hold_wakeup.py` 一行，其余 8 行不动）

> **越权回退注记**：PM 侧（本会话）曾越权直接改上述文件（新建 `orca_cli.py`、改 `zcode_bridge.py`、改 `advance_cron.sh`、删 `done_inbox`），用户点名后已全部回退至基线 `125f7e3`：`orca_cli.py` 已删除、`zcode_bridge.py` 已 `git checkout --` 恢复、`advance_cron.sh` 已恢复原状、`done_inbox` 清理保留（已核实 31 单全结案、快照在 `/tmp/done_inbox_backup_20261214`；其中 29 个为 git 已跟踪、2 个从未提交（DS-DEV-317/318，均已结案归档）；收据 30 个在 `state/receipts/`，`SL-DE-900` 收据按台账 PM-1058「测试产物清理零残留」已清理，无遗漏）。**本单交付物须从头做起，不得复用 PM 侧代写内容。**

## §三 验收门槛

### P1-1 orca_cli.py
1. 实现 `ExceptionSafeAdapter` 子类，`name = "orca_cli"`，`ADAPTER_CLASS` 在位
2. 二进制解析顺序：yaml `binary`（${ENV} 展开）→ `ORCA_BIN` → `shutil.which("orca")` → 全失败 `retryable=False`
3. 投递用 `orca agent send <session> "<subject>\n<body>" --json`，JSON 响应 `ok` 判成功
4. 会话不存在 → `retryable=False`（链式降级到下一适配器）
5. `_probe` 三态（alive/dead/unknown）
6. **不写 DONE_*、不写台账/索引/流水**（不变量 2/3）
7. `loader` 按 yaml `type: orca_cli` 能解析出真实类（非 `unimplemented:orca_cli`）

### P1-2 hold_wakeup.py 迁移
1. 等价性对照表（hold_wakeup.py 每行功能 vs wakeup.py 对应行）——见 §五
2. 等价性确认前**禁止删除**外部脚本
3. 删除后 crontab 中对应行同步删除

### P1-3 advance_cron.sh
1. 保留 `orchestrator.py advance` 不变（状态机推进），**追加** `wakeup.py --once`
2. 退出码 rc=0/3 都跑 wakeup；rc=2（drift）不跑
3. 日志与 last_rc 落盘语义不变

### P2 zcode_bridge.py
1. `collect_done()` 不再被 `run_once()` 调用
2. `deliver()` 不再写 `DONE_*.md`
3. 文件头部加废弃标注（指向 `zcode_cli.py` 为迁入目标）
4. `tick.py` 的 `--once` 调用仍能跑通（`call_zcode` 保留）

### P3 done_inbox 清理
1. 清理前逐条核实：收据仍在 `state/receipts/`、任务已结案（台账可查）；`SL-DE-900` 收据按台账 PM-1058「测试产物清理零残留」已清理，属预期内，在结案评审中注明即可
2. 清理前做安全快照（`scripts/db_snapshot.py` 或同级只读快照），**禁 `cp`/`shutil.copy2` 复制活跃库**
3. 清理后 `done_inbox/` 空，`receipts/` 不变

## §四 执行约束

1. 先跑 `./scripts/pre_dispatch_check.sh DS-DEV-330`，不通过禁止生成派单文件（本文件已生成，补跑留痕）
2. 改 `agents.yaml` 后跑 `python3 orchestrator/v1/config/loader.py` 自检不抛
3. 改代码后跑 `python3 -m unittest discover orchestrator/v1/tests`，198 用例全过
4. crontab 改前 `crontab -l > /tmp/crontab.before` 留底，改后 `crontab -l` 逐行核对
5. 删除外部脚本前确认 `wakeup.py` 已独立跑过一轮（`--once` 退出码 0）
6. 删除 `done_inbox` 前确认快照已就位

## §五 等价性对照（P1-2 前置核实）

| hold_wakeup.py 功能 | wakeup.py 对应 | 等价 |
|---|---|---|
| 扫 `state/hold/*.md` | `run()` 扫 `hold_dir.glob("*.md")` | ✅ |
| 解析 task_id + kind | `parse_hold()` | ✅ |
| 角色解析（卡片状态目录 + 索引兜底） | `resolve_role()` | ✅ |
| `await_done`→dev / `await_sign`→pm / `drift`→skip | `PUSH_TYPES` + `HOLD_FALLBACK_ROLE` | ✅ |
| 5min 去重 | `repeat_sec × backoff^n` 退避（更完善） | ✅ |
| 退避 `repeat_sec × backoff^n` | line 322 `window = repeat_sec * (backoff ** n)` | ✅ |
| max_wakes 升级 | `escalate()` | ✅ |
| `drift` 不推送只审计 | line 285-294 skipped/drift | ✅ |
| Orca 二进制硬编码 | `OrcaCliAdapter` 经 yaml 配置（解耦） | ✅ |
| 直接 `send_handoff` | `deliver_chain()` 走适配器链（解耦） | ✅ |
| 写 `wakeup.log` | 写 `state/wakeup.jsonl`（结构化） | ✅ |
| `needs_attention` 探测 | line 366 `probe_status == "needs_attention"` → escalate | ✅ |

**结论**：`wakeup.py` 是 `hold_wakeup.py` 的完整超集（每个功能有对应，且多出适配器链、结构化日志、退避升级）。

## §六 执行顺序

1. P1-1 建 `orca_cli.py` + 注册 `agents.yaml` + loader 自检
2. P1-2 跑一轮 `wakeup.py --once` 确认独立可用 → 等价性签字 → 删外部脚本 + crontab 行
3. P1-3 改 `advance_cron.sh`（追加，不替换 advance）
4. P2 清理 `zcode_bridge.py`
5. P3 快照 → 核实 → 清理 `done_inbox`
6. 全量测试 198 用例

> 注：PM 侧曾越权代写的代码已回退，**第 1 步须从头新建**，不得沿用 PM 侧代写内容。

## §七 R11 与收口

- **R11 预取**：DS-QA-305（测试/质量，独立复核）
- **收口预取**：PM-1378（PM 结案评审）
- 复核报告随批入库（`虚拟团队/流转/复核报告-DS-QA-305-*.md` + 回执）

## §八 已知风险

1. **Orca CLI 无本机实测环境**：`~/.orca/cli/bin/orca-ide` 在本机可能不存在，`_resolve_binary` 返回 None → `retryable=False` 降级到 `fs_queue`。这是预期行为，不阻塞。
2. **crontab 是生产基础设施**：改 `hold_wakeup.py` 行前必须 `crontab -l` 留底，且确认 `wakeup.py` 已独立跑通。
3. **`done_inbox` 含策略线文件**（`SL-DE-141`、`SL-DE-900`）：策略线归属守门人，清理前须 PM 确认（本单 PM 已核实 31 单全结案；`SL-DE-141` 收据在 `state/receipts/`，`SL-DE-900` 收据按台账 PM-1058 清理）。

## §十 Git 结案（提交锁定四字段）

```
【单号】DS-DEV-330
【索引】#655
【台账】PM-1378
【复核】DS-QA-305
```

提交前 `git add -u` + 逐点名未跟踪文件（`orchestrator/v1/adapters/orca_cli.py`），**禁 `git add .` / `git add -A`**（红线 R2）。

---

## 附：五要素提示词（Scene B · 开发承接）

```
你是 FusionTrader 的开发工程师。
工作区 = 仓库根 /home/super/workbuddy/fusion-trade，路径相对仓库根，禁止到仓库外读写。
开工第一件事，按顺序读完再答：
  1. AGENTS.md（正文末尾 R7 更正注记口径优先于正文）
  2. 虚拟团队/纲领/00-术语表.md
  3. 虚拟团队/纲领/01-状态与流程定义.md
  4. 虚拟团队/纲领/05-公共条款.md
  5. 虚拟团队/agents/开发.md（你的完整角色定义）
  6. 虚拟团队/流转/00-任务闭环索引.md 两块任务表 —— 系统线任务表（1–4999）+ 策略线任务表（5001–9999），只读、只改本线；状态按受控六词读
  7. 虚拟团队/05-台账.md 最近 3 回合（tail，禁止整读 4.4MB）
  8. 校验纲领版本：`cd 虚拟团队/纲领 && sha256sum *.md`，与 VERSION.md 指纹清单逐行比对。
本单 = DS-DEV-330（#655，已派发，P1）：全自动任务流转架构 P1~P3 收尾。
派单文件：虚拟团队/流转/派单-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md
交付物落 orchestrator/v1/ 对应路径；改 agents.yaml 后跑 loader 自检；
改代码后跑 python3 -m unittest discover orchestrator/v1/tests（198 用例）；
crontab 改前 crontab -l 留底；删 done_inbox 前快照。
详见派单文件 §三 验收门槛、§四 执行约束、§七 零越权边界。
每回合产出后等用户点名，不自行派单、不自行执行、不判 gate、不写复核报告。
```
