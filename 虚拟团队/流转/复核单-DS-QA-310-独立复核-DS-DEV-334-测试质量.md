# 复核单｜DS-QA-310（独立复核 DS-DEV-334）· 测试/质量

> **单号**：DS-QA-310 · **被复核单**：DS-DEV-334（#659，唤醒投递改为可触发执行 · idle 会话补踢策略）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-15 · **索引**：#659（待复核）· **台账**：PM-1395

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DEV-334-唤醒投递改为可触发执行-idle会话补踢策略-开发.md`（19:00:38，11743B）
- patch：`虚拟团队/流转/DS-DEV-334.patch`（19:00:29，6842B；MD5 `bca12ef373548435adad2c4056d3719d`；zcode_app.py +42 + test_zcode_adapters.py +44，共 2 文件 86 行）
- 证据：`data/dsdev334/`（9 件 + MANIFEST，不入库；含 e2e_* 取证件）
- 派单：`虚拟团队/流转/派单-DS-DEV-334-唤醒投递改为可触发执行-idle会话补踢策略-开发.md`
- 基线：`1388e71`；dev worktree `/tmp/dev334-wt`（detached @1388e71）

## 二、PM 粗评结论（PM-1395，供 R11 参考，不替代独立复核）

**转待复核**（未直接定档）——交付物真实、范围无越权、观察期未扰、新测试真实通过；但 **C1 核心判据证据不足**、C3 跨进程未验证，判定留 R11。

| PM 粗评项 | 实测 |
|---|---|
| patch MD5 = `bca12ef…3719d` 与交付件一致 | ✅ |
| `git apply --check --3way` @ HEAD 521e468 → rc=0 | ✅ |
| worktree 仅 2 文件 +86；主仓 orchestrator/v1 实现层零改动 | ✅ |
| advance_cron.sh / wakeup.py / crontab 未动（source=1 仍在） | ✅ |
| 定向复跑 3 新测试 : 3 passed（40.3s） | ✅ |
| dev 自报全量 216 passed（213+3）、violations md5 不变 | 转本单复跑确认 |

## 三、R11 独立复核要点（测试/质量亲跑，不采信 PM 粗评与开发自述）

1. **C1 核心判据（必核，决定分档）**：派单 §三.1 硬判据「idle 会话经 cron/wakeup 真实链路投递后真起 main_turn（finishReason=tool-calls、updatedAt 跳动）」是否闭环。dev 自评**未干净闭环**（dev 会话当时本就活跃、turnCount 无法唯一归因；跨进程 sessionNotFound；仅机制级证明+时间线旁证）。R11 须：① 复核对 dev 取证件 `e2e_*` 的原始返回是否与声称一致；② 自行设计**可归因的实验**（如 PM 主仓外一个纯 idle 子代理会话、或隔离 probe 会话）被投后是否起回合；③ 给出「证据已足可判」或「需补证」的明确结论。
2. **C3 跨进程差异（必核）**：本单机制基于「子进程内 create 的会话回合承载在子进程上」。但 wakeup 真实链路 resume 的是**长驻宿主会话**——存活窗口对「宿主会话」是否也有效，dev 未验证。R11 须实测或明确标注「未查证·待核」。
3. **dev 的 important 更正（须独立核验）**：基线 1388e71 的 `zcode_app.py` 第 46 行已应答 `session/requestRuntimePreferences`（`git show 1388e71:orchestrator/v1/adapters/zcode_app.py`）。R11 须确认：此答复存在 → 「ensureReadyOperationFailed 冷启动死循环」假说不成立 → 「投而不醒」真因是否在宿主层（长驻 app-server 未轮询子进程入队？），本单存活窗口是否为必需项。**若否，本单可能无需合入**。
4. **C2 性能**：全量 12s→92s（mode=ok 用例各多耗 20s 上限）→ R11 复跑确认耗时与回归。
5. **k5 flake 基线对照**：`test_k5_dispatched_must_move` dev 实测 1/8 基线失败 → 确认非本单引入。
6. **合入影响评估（必报）**：合入=改 live 适配器。观察期至 12-22，R11 须评估「合入时机」：立即合入（观察期内行为变化）vs 观察期满后合入（12-22 后）。
7. **分档判定**：PASS / PASS_WITH_CAVEAT / FAIL 三选一（FAIL 按纲领 01 §三⑤ 回边）。报告落 `虚拟团队/流转/复核报告-DS-QA-310-独立复核-DS-DEV-334-测试质量.md`，台账自取 QA 线号。

## 四、报告边界

- 不判 gate、不结案、不改索引状态（QA 只复核，结案归 PM）。
- 若 R11 判 FAIL / 需补证 → 报告写清补证动作清单，PM 回边派单（或补证并入本单）。
- 若 R11 判 PASS_WITH_CAVEAT 且 C1 未闭环 → PM 结案评审时裁定「机制级证明+时间线旁证是否可接受」或补证。