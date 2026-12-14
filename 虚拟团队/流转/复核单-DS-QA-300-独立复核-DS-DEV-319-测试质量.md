# 派单：DS-QA-300 · 独立复核 DS-DEV-319（自流转适配层 M6：定时器接线切换到 wakeup.py + 端到端演练）

**派单方**：项目经理（PM）
**执行方**：测试质量（QA）
**单号**：DS-QA-300（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（文档 + 离线演练脚本 + 薄壳样例；不改核心、不跑真实 24h）
**上游**：DS-DEV-319（#647，PM-1366 转正派单；交付 PASS_WITH_CAVEAT 2026-12-14 13:01）
**PM 粗评结论**：PASS_WITH_CAVEAT（`流转/粗评-DS-DEV-319-自流转适配层M6定时器接线与端到端演练-PM.md`，PM 亲跑四模式复核 13/13）
**派单时点**：2026-12-14

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-319-自流转适配层M6-定时器接线与端到端演练-开发.md` + `流转/接线说明-DS-DEV-319-M6定时器切换wakeup-开发.md` + `流转/DS-DEV-319.patch` + 代码 `orchestrator/v1/drill/m6_e2e_drill.py`（实测 41,150 B / MD5 `b491a3c3f6d133ff0b6908e6b49051f4`）+ `orchestrator/v1/config/cron_wakeup.sh.example`（1,829 B / MD5 `2bd3e1d111fc4492939036caa83250a7`）
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**，结论必须附你自己重跑的命令与输出
- **性质**：本单以离线演练 + 文档交付为主，不造数、不碰 `data/`、不改核心六文件、不跑真实 24h crontab

## 二、判据（取源派单 §三-A / §三-B 原文）

### 正向门槛
- **E1** 接线说明完整性：cron 行写法 / 薄壳样例 / env 注入项 / 用户侧步骤 / 回滚方案五项齐全（接线说明 §2~§6）。
- **E2** 演练链路跑通：注入固定 `--now`，15 步序列 `inbox→check→check→check→pm-review→pm-review→pm-review→test→test→test→test→test→test-review→test-review→done`，fs_queue/null/explode 三模式一致。
- **E3** 离线无平台依赖：新增代码零命中平台专名/绝对路径（词表定义行自指除外）；null 模式推送面全缺仍跑通全链路。
- **E4** 状态隔离：实盘零写入——沙箱子目录 sha256 逐文件一致 + 变更集 ⊆ 开工前基线（注意生产 advance_cron 外部归档写入须免疫）。
- **E5** DONE guard：沙箱内 `v1_write("sessions/dev/DONE_guard_probe.md")` 抛 `SafeWriteError`；真实 `sessions/*/DONE_*` 零新增。
- **E6** 薄壳样例纯净：仅 env + 一行 wakeup 调用 + 日志重定向；无 `DONE_`/`sessions/`/`虚拟团队/`/`00-任务闭环索引`/`05-台账`/`git add`/`advance_cron.sh`；含 `wakeup.py`。
- **E7** 回归：既有套件全绿（`tests.test_adapters` 41 + `test_done_guard` 12 + `test_min_loop_contract`/`test_wakeup`/`test_writeback`/`test_validate_deliverable_head` 合计 94 OK）；`wakeup.py`/`orchestrator.py`/`proto/`/`adapters/` git diff 为空。
- **E8** 可重跑与清理：同 `--now` 连跑 ≥3 次结果一致；沙箱根 `shutil.rmtree` 清理无残留。

### 反例门槛
- **R1** 注入非法 `--now`（`not-a-date`）→ `main()` 返回 2、stderr 报错、零写入、E4 仍 PASS。
- **R2** 交付件缺「未成交」必答（`--mode fail-delivery`）→ `sign(accept)` rc=1 打回 dev，`sign(close)` rc=2 闸门拒，**未进 done**。
- **R3** 适配器抛异常（`--mode explode`）→ 不阻塞 advance，降级落 fs_queue 投递成功。
- **R4** 演练误指向真实 state 路径 → 守卫拒绝 / 自动改投临时目录；E4 前后快照一致佐证真实 state 零写入。
- **R5** 真实 24h 未取证 → 如实标 CAVEAT、登记缺口（结论分档 PASS_WITH_CAVEAT + 三条缺口 §四-C）。

## 三、必须独立实证（不采信自述）

1. 在**你自己的干净环境**跑四模式正式命令：`cd orchestrator/v1 && for m in fs_queue null explode fail-delivery; do python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode $m --repeat 3; done`，逐门核 E1–E8 预期 PASS、13/13。
2. **反例独立实证**：R1（非法 now rc=2）、R2（fail-delivery 未进 done）、R3（explode 降级 fs_queue）各自重跑核输出。
3. **E7 回归**：独立跑 `python3 -m unittest test_done_guard tests.test_adapters tests.test_min_loop_contract tests.test_wakeup tests.test_writeback tests.test_validate_deliverable_head`，核 94 OK；`git diff` 核 `wakeup.py`/`orchestrator.py`/`proto/`/`adapters/` 零改动。
4. **E4 隔离**：核沙箱前后 sha256 逐文件一致 + 变更集 ⊆ 基线，确认演练未污染实盘 `state/`/`tasks/`/`sessions/`。
5. **MD5 独立核（PM 粗评 C3）**：交付报告 §一 #1 / §六记 `m6_e2e_drill.py` = 39,769 B / `07f41a2f581c4f7376a05a3384cdbf6c`，PM 实测 = **41,150 B / `b491a3c3f6d133ff0b6908e6b49051f4`**，patch 内嵌 blob 与实测一致。请独立 `md5sum`/`wc -c` 复核，判定是「报告字段 stale、交付物自洽」还是「交付物被篡改」，并作为 CAVEAT 写入你的报告。
6. **交接完整性**：核 patch + 交付件 + 接线说明 + 代码文件均在 PM 主仓（非 PM worktree 交接硬规则）；核 `DS-DEV-319.patch.new` 为 0 字节残留（PM 粗评 C4，不入库）。

## 四、约束

- 只读复核，**禁改交付代码**、禁 commit/push（结案批次由 PM 统一做）。
- 禁替开发补交付件；禁代写 DONE 回执；`复核报告-*.md` 是你唯一合法产出。
- 复核报告 mtime 必须晚于本复核单与交付件（R11.1）。
- 红线 R1–R12 + R11.1、约束 C1–C8 逐条核对；数据/指标/口径抽查若不适用须写明理由。

## 五、产出

- 复核报告：`流转/复核报告-DS-QA-300-独立复核-DS-DEV-319-测试质量.md`，首屏含「产出会话：测试/质量」+ 复核对象 + 本复核单 + PASS/FAIL 结论。
- 回执：`sessions/qa/DONE_DS-DEV-319.md`（front-matter：`task_id: DS-DEV-319` / `stage: test` / `role: qa`），由**执行方会话自己**落盘。
- 结案评审（test-review/close）须对照本报告结论。
