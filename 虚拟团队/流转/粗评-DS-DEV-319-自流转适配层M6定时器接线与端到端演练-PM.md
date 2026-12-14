# 粗评：DS-DEV-319 · 自流转适配层 M6：定时器接线切换到 wakeup.py + 端到端演练

> 单号：DS-DEV-319　索引 #647　台账回合 PM-1366　承接角色：开发
> 基线：`358c3e0`（PM-1364/1365 结案 commit）
> 粗评人：PM（本会话）　粗评日期：2026-12-14
> 结论：**PASS_WITH_CAVEAT → 派 R11（DS-QA-300）**

---

## 一、受理检查（三读一核）

| 项 | 结果 |
|---|---|
| 索引 #647 状态 | **已派发**（【PM-1366 转正派单】，R11 预取 DS-QA-300、收口预取 PM-1367、基线 358c3e0） |
| 台账回合 | PM-1366 派单回合（转正派单，三源水位一致） |
| 交付件落盘 mtime | 交付报告 13:01 / 接线说明 12:25 / patch 12:58 / 代码文件 m6_e2e_drill.py 12:49、cron_wakeup.sh.example 11:17 |
| 非 PM worktree 交接 | patch + 交付件 + 接线说明 + 薄壳样例 + 代码文件均已在 PM 主仓 `虚拟团队/流转/` 与 `orchestrator/v1/`；`待转发清单.md` 唯一未处置项为历史监督报告，与本单无关 |
| 三源一致 | ✅ 索引 / 台账 / 交付件 mtime 一致，判定已交付 |

## 二、粗评核验（对照派单 §三 E1–E8 + R1–R5）

PM 亲跑，按交付件 §五正式取证命令复核（`cd orchestrator/v1 && python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode <m> --repeat 3`）：

| 门槛 | 判据 | PM 复核结果 |
|---|---|---|
| E1 | 接线说明完整（cron/薄壳/env/步骤/回滚） | PASS——接线说明 §2~§5 五项齐全 |
| E2 | 注入固定 `--now`，全阶段跑通 | PASS——15 步序列 `inbox→…→done`，fs_queue/null/explode 三模式一致 |
| E3 | 离线无平台专名/绝对路径 | PASS——新增代码零命中（词表自指除外）；null 模式推送面全缺仍跑通 |
| E4 | 状态隔离（实盘零写入） | PASS——沙箱子目录 sha256 逐文件一致 + 变更集 ⊆ 开工前基线 |
| E5 | DONE guard | PASS——沙箱内 `v1_write(DONE_*)` 抛 SafeWriteError，真实 DONE_* 零新增 |
| E6 | 薄壳样例纯净 | PASS——仅 env + 一行 wakeup + 日志重定向；无 DONE_/sessions/虚拟团队/git add 等禁止词 |
| E7 | 回归全绿 + 核心零改动 | PASS——94 OK（41+12+其余）；wakeup.py/orchestrator.py/proto/adapters git diff 为空 |
| E8 | 可重跑与清理 | PASS——四模式各 `--repeat 3` 阶段序列逐次一致；沙箱 rmtree 清理 |

**反例门槛**：R1 非法 `--now` rc=2、R2 缺必答打回 dev 且 sign(close) rc=2 未进 done、R3 适配器异常降级 fs_queue、R4 误指真实路径被 guard 拒、R5 如实标 CAVEAT + 三条缺口——全部 PASS。

四模式 `--repeat 3` PM 独立重跑 **13/13 全过**，逐门输出与交付件 §四一致。

## 三、非阻断项（caveat，如实登记）

- **C1 真实 24h 常驻运行未取证（开发已登记，L2）**：真实 crontab 未改、未跑满 24h；fs_queue 为假 watcher、null 验证推送面缺失时数据面仍推进，均非真实平台投递。派单 §一.1 明确排除仓库外 crontab 改动，本单只交付接线说明 + 演练脚本 + 验收报告。**符合派单 §四「真实 24h 未取证标 PASS_WITH_CAVEAT」的正常落点**，是否降档由 R11 与 PM 结案裁定。
- **C2 safeio 白名单内容校验加固另立单（挂账，派单 §一.5 排除）**：`test_done_guard`/`tests.test_writeback` 运行会向真实 `state/violations.jsonl` 追加记录（DS-DEV-052 时代既有行为，非本单引入）；本单 E5 探针已在沙箱内规避，不修复既有行为。建议另立单。
- **C3 交付报告 MD5/字节 stale（文档瑕疵，非交付物缺陷）**：交付报告 §一 #1 与 §六 Evidence Matrix 记 `m6_e2e_drill.py` 为 39,769 字节 / `07f41a2f581c4f7376a05a3384cdbf6c`；PM 实测文件为 **41,150 字节 / `b491a3c3f6d133ff0b6908e6b49051f4`**，且 patch 内嵌 blob MD5 与实测一致（`b491a3c3…`）——即交付物本体自洽，仅报告字段为旧值。`cron_wakeup.sh.example` 1,829 / `2bd3e1d111fc4492939036caa83250a7` 一致。**不影响功能判据**，但要求开发会话更正报告 §一/§六数值（或在 R11/结案时出更正说明），避免证据链字段与实物不符。
- **C4 0 字节残留文件 `DS-DEV-319.patch.new`（12:51，0 字节）**：非交付清单文件，疑似 patch 生成中间残留。结案批量 add 时**不纳入**，建议清理；不影响交付物本身。

## 四、结论

**PASS_WITH_CAVEAT。** 离线 13/13 全过（PM 四模式独立重跑复核）、回归 94 OK、核心零改动、状态隔离自证、非 PM worktree 交接完整；C1–C4 非阻断项如实登记。C3 要求报告字段更正、C4 残留文件不入库。

**下一步**：R11 独立复核（预取 **DS-QA-300**，测试质量会话）→ 结案评审（预取 **PM-1367**）→ 入库。

*PM（本会话） · 2026-12-14 · DS-DEV-319 · 粗评 PASS_WITH_CAVEAT · C1-C4 非阻断登记 · C3 要求报告字段更正 · C4 残留不入库*
