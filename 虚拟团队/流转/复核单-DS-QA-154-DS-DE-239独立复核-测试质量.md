# 复核单：DS-QA-154 · DS-DE-239 独立复核（测试质量）

> **单号**：DS-QA-154
> **复核对象**：DS-DE-239（每日数据链编排器 run_daily_chain + 体检单表 + 清单驱动，索引 #496）
> **对应交付**：`交付-DS-DE-239-数据链编排器-数据工程.md`（DE-239）
> **对应粗评**：`粗评-DS-DE-239-数据链编排器-PM.md`（PM 自查 PASS_WITH_CAVEAT）
> **派发角色**：PM　**承接角色**：测试/质量
> **派发时间**：2026-12-01　**台账回合**：QA-154（测试/质量自行追加）
> **性质**：独立复核（新增编排器 + 体检单表 + 写库 → R11 适用）

---

## 一、必读（按序）

1. `派单-DS-DE-239-数据链编排器-数据工程.md`（PM-797 派）
2. `交付-DS-DE-239-数据链编排器-数据工程.md`（DE-239 交付）
3. `粗评-DS-DE-239-数据链编排器-PM.md`（PM 粗评 PASS_WITH_CAVEAT）
4. `scripts/run_daily_chain.py` + `config/daily_chain.yaml` + `data/daily_chain/health.db`
5. `data/dsde239/` 取证（acceptance_results.json / final_health_3day.db / final_report_3day/ / testcfg/）
6. 前置① DS-DE-237（到达戳 `data/_ready/`）② DS-DE-238（派生脚本路径可移植）
7. 纲领/04（R1 禁造数、R11）、纲领/05 §四（R11 三机械 + 结案前三问）

---

## 二、复核范围（**以六条验收为主判据**，不接受"退出码 0"类正向证据）

### A 段：六条验收（派单 §四，缺一不结案）

| # | 复核项 | 判据 |
|---|---|---|
| 1 | **删戳不启动** | 移走 `data/_ready/<交易日>.done` → `run --trade-date <日>` → status=blocked_no_stamp，不启动 S1~S5、不写体检单、不发告警 |
| 2 | **人为改早日期后 lag 归 0** | freshness 以 expected=预期交易日对照 latest_date → lag=0（齐平）落 info |
| 3 | **S1 失败时 S2 标 skipped 且告警** | S1 cmd=exit 1 → S2/S3 status=skipped（上游未成功）+ S4/S5 仍执行（must_run）+ alerts 含 critical/warning |
| 4 | **非交易日不写快照不发告警** | 周六（不在 trade_calendar）→ 静默退出 rc=0，health.db 未创建、alerts 未创建 |
| 5 | **连续 3 日全绿** | 3 交易日各造戳跑 → 9 条 freshness 全 passed=1、level=info |
| 6 | **一条命令 10 日红黄绿** | `run_daily_chain.py report --days 10` → 输出红黄绿汇总 + json/md 落 report 目录 |

### B 段：清单驱动可扩展（硬要求，专项）

| # | 复核项 | 判据 |
|---|---|---|
| R-B-1 | 不硬编码 S0~S5 | 源码无硬编码阶段串；逐条读 `config/daily_chain.yaml` steps 按 `depends_on` 拓扑执行 |
| R-B-2 | 加链=改清单不改代码 | 验证：向 yaml 加一条 dummy step（隔离测试 config），编排器不改代码即可识别 |
| R-B-3 | 三情形注释 + 三纪律 | yaml 注释含情形 A/B/C + 幂等/失败传播/禁新旧并行 |

### C 段：三条已定口径 + 缺数据 null 不 0

| # | 复核项 | 判据 |
|---|---|---|
| R-C-1 | 事件驱动 + 21:30 兜底 | `--wait-stamp` 阻塞 + 越 `deadline_local` 兜底告警后退出 |
| R-C-2 | 交易日判定 = trade_calendar 存在性 | 源码禁 `is_open`、禁 `weekday<5` 判定（grep 确认） |
| R-C-3 | S4/S5 must_run | 任一步失败仍执行体检单+告警 |
| R-C-4 | 缺数据 null 不 0 | min_bar `latest_date=null`、`lag=null`；detect_only 落 info（尊重守门人 SL-265 不开裁定） |
| R-C-5 | 分钟线只检测不入库 | S3 无任何写 min_bar 路径 |

### D 段：边界守卫

| # | 复核项 | 判据 |
|---|---|---|
| R-D-1 | 零写 PROD（交付时窗） | `data/dsde239/prod_md5_before/after.txt` 均 `7cc9f484…`（当前 `1c2602dd…` 系 11-30 20:00 dsde155 正常写 11-30 日线，PM-798 已查明，**不计本单违规**，但复核须独立确认交付时窗证据自洽） |
| R-D-2 | 原型 sha256 不变 | `b1988677…51675b` |
| R-D-3 | monitor_tasks.py 未改 | git diff 零命中 |
| R-D-4 | 体检单写独立 health.db | `data/daily_chain/health.db`，非 fusiontrader.db |
| R-D-5 | 不判 gate/OOS/admission | 交付件边界声明确认 |

### E 段：粗评 CAVEAT 核实（不阻断，登记）

- 生产 health.db 空 → 报告暂「0 交易日」（测试数据在 testcfg/test_health.db 归档）；backfill 未批量实测（归第 4 件）——核实交付件如实登记。

---

## 三、R11 三机械（必须全过）

1. 报告 mtime > 复核单 > 粗评 > 交付 > 派单
2. 首屏「产出会话：测试/质量」+ 复核对象 DS-DE-239 + 对应复核单 DS-QA-154
3. 指向可复跑证据（acceptance_results.json / 命令重跑 / 源码 Read）

---

## 四、交付物
- 复核报告：`虚拟团队/流转/复核报告-DS-QA-154-DS-DE-239独立复核-测试质量.md`
- 台账回合：QA-154（测试/质量自行追加）

---

## 五、禁止事项
- ❌ 不得由 PM/开发/数据工程/架构/守门人创建或修改 `复核报告-*.md`（R11 硬条）
- ❌ 不得以「退出码 0 / 文件存在」代替六条验收实测
- ❌ 不得碰原型 HTML / monitor_tasks.py / 写 PROD / 碰分钟线 yaml / 代守门人判 minute 开关
- ❌ 不得手写 SQL 造体检数据（R1）

---

## 六、结案前三问（任一为否则不结案）
1. 报告 mtime 晚于派单/复核单　2. 首屏「产出会话：测试/质量」且非 PM　3. 报告指向可复跑证据

## 七、补救
发现代写 → 立即 R11 降级 + 台账记账；重做须测试/质量会话独立重跑另写报告。

---

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-QA-154*