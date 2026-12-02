# 复核单：DS-QA-171 · 独立复核 DS-DE-249（任务链失败可见 + postclose 不就绪不跑）

> **复核单号**：DS-QA-171　**索引**：#527　**台账回合**：PM-870
> **派发角色**：PM（系统线）　**承接角色**：测试/质量（独立会话）
> **复核对象**：`交付-DS-DE-249-任务链失败可见与postclose不就绪不跑-数据工程.md`（DE-253，2026-12-02 09:55~10:03）
> **性质**：R11 独立复核（改动监控判定与选股前置门，影响每晚链路）

---

## §零 前置

- [x] `pre_dispatch_check.sh DS-QA-171` EXIT=0；`DS-QA-171`/`QA-171` 台账与索引 0；#527 空闲
- [x] PM 粗评 PASS（PM-870）：两文件 +13/−? ；实测 monitor 对 12-01 真 failed 出 critical；postclose 就绪门 0 行 → exit 1

## §一 复核对象

| 文件 | 改动 |
|---|---|
| `scripts/monitor_tasks.py` | L364+：oneshot 增读服务 `Result/ExecMainStatus/ExecMainExitTimestamp`，`Result!=success` 且退出≥LastTrigger → critical，命中即 `continue` |
| `scripts/dsde231_postclose_refresh.py` | 新增 `ADJ_READY_MIN=5000`、`adj_ready()`、`main(check_only)`、`--check-only`；未就绪 → `not_ready_*.json` + exit 1，不跑流水线 |

**不该动**：选股/因子/信号、dsde119/dsde122、unit/timer、阈值（5000 不得调低）、数据库。

## §二 必核项（E1~E7，逐条命令+输出）

| # | 必核 | 判据 |
|---|---|---|
| **E1** | 监控识别 failed | 对真实 failed unit 或假 `systemctl show` 注入 `Result=exit-code/ExecMainStatus=1` → **critical** |
| **E2** | 不误报 | 未安装 / 首触点未到 / Result=success → **无 critical** |
| **E3** | 就绪门拦截 | 注入总数=0、filled=4999 → `[NOT_READY]` **exit 1**、写 not_ready json、流水线未执行 |
| **E4** | 就绪放行 | filled=5210 + `--check-only` → exit 0；默认路径接线正确（`main(check_only=...)`） |
| **E5** | 边界 | `git diff --name-only` 仅两文件；`config/monitor_tasks.yaml` 为 12-01 10:40 既有改动 |
| **E6** | 三必答 | 与源码/实测一致 |
| **E7** | 隔离 | 库 md5/size/mtime 不变；未 sudo；未改 unit/timer；未 git add |

## §三 自造反例（≥4，禁只用交付方用例）

| # | 反例（临时目录/临时副本，禁改仓库） | 期望 |
|---|---|---|
| **B1** | `Result=exit-code` 且退出晚于 LastTrigger | critical（含 status/时间） |
| **B2** | `Result=success` 但 gap 超阈值 | 仅 gap 告警，不得误判 failed |
| **B3** | 服务失败但退出时间**早于** LastTrigger（上一轮旧结果） | **不**判 critical |
| **B4** | filled=4999 与 5000 边界 | 4999 exit 1；5000 exit 0 |
| **B5** | `--check-only` 时确认不写库、不跑流水线 | 无 pipeline_*.json 新增 |

## §四 只读与取证

- 报告落 `虚拟团队/流转/复核报告-DS-QA-171-独立复核-DS-DE-249-任务链失败可见与postclose不就绪不跑-测试质量.md`
- 取证 `data/dsqa171/`（不入 git）；台账 **QA-171**（`grep -c '^## 回合 QA-171'`=0 自证）
- 只读：禁写库、禁改被复核文件、禁 sudo、禁 `git add/commit/push`
- 结论按「事实/推断/未知」三层，逐条附命令+输出；不符声明登记 CAVEAT

## §五 结论与后续

PASS / PASS_WITH_CAVEAT / FAIL；完成后报 PM，由 PM 结案（预取 **PM-871**）。

## §六 执行提示词

```
① 身份：FusionTrader 虚拟团队 · 测试/质量（独立会话）
② 任务：执行 DS-QA-171 —— 独立复核 DS-DE-249（监控失败态 + postclose 就绪门）
③ 性质：R11 独立复核（只读）
④ 口径：以《复核单-DS-QA-171-独立复核-DS-DE-249-任务链失败可见与postclose不就绪不跑.md》§二、§三、§四 为准；必核 E1~E7，自造 B1~B5（B3 旧结果时序不得误报、B4 4999/5000 边界），结论按事实/推断/未知三层并逐条附命令+输出；禁写库、禁改被复核文件、禁 sudo、禁 git add。
⑤ 产出：报告落 虚拟团队/流转/复核报告-DS-QA-171-…-测试质量.md；取证 data/dsqa171/；台账 QA-171（落盘前 grep 自证=0）。
```
