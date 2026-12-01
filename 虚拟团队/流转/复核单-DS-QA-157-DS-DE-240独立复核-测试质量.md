# 复核单：DS-QA-157 · DS-DE-240 独立复核（补漏重交版，测试质量）

> **单号**：DS-QA-157
> **复核对象**：DS-DE-240（监控判据配置错误修正，索引 #497；补漏重交见台账 DE-242 回合）
> **对应交付**：`交付-DS-DE-240-监控判据配置错误修正-数据工程.md` + `data/dsde240/`（含补漏 before/after + 对照表 8 条全扫版）
> **对应粗评**：`粗评-DS-DE-240-监控判据配置错误修正-PM.md`（初评不通过退回 2 处，补漏后 PM-811 复验通过）
> **派发角色**：PM　**承接角色**：测试/质量
> **派发时间**：2026-12-01　**台账回合**：QA-157（测试/质量自行追加）
> **性质**：独立复核（阈值/判据实质裁定 → R11 适用）

---

## 一、必读（按序）

1. `派单-DS-DE-240-监控判据配置错误修正-数据工程.md`（PM-798）
2. `交付-DS-DE-240-*.md` + 台账 DE-242 回合（补漏重交）
3. `粗评-DS-DE-240-*.md`（退回项两条 + PM-811 复验）
4. `config/monitor_tasks.yaml` L61-68（L62 heartbeat schedule_aware 修正区）/ L177-192（freshness 192h 区）
5. `data/dsde240/judge_vs_period_table.md`（8 条判据全扫对照表）+ `monitor_once_before/after.txt`
6. 纲领/05 §四（R11）

## 二、复核范围

### A 段：原六条验收 + 两条补漏（复跑为主）
| # | 判据 |
|---|---|
| 1 | 非周五交易日 `--once`：disclosure **不再 critical**（PM 复验 11:52 INFO 186.4h/192h，独立重跑对照）|
| 2 | fund_flow **仍报 WARNING**（真警未关，max_age_days:3 未动）|
| 3 | 对照表 8 条全扫（2 table+5 oneshot+rt）无第三处不一致——独立抽验 ≥3 条 vs `systemctl cat` 真实 OnCalendar |
| 4 | 抑制送达通道结论（无 NOTIFY_CMD=完全无感知成立）+ rt_write_delta 真警已自愈定性 |
| 5 | 只改 yaml 不改 monitor_tasks.py（git diff 复核）|
| 6 | 零写 PROD + 原型 sha256 |
| **补①** | **L62 heartbeat：`schedule_aware: true` + `next_grace_minutes: 10` + 兜底 192/216 + 注释改「每周五」**；`--task systemd_unit_heartbeat` 复跑 dsde118=INFO「首次触发待定 NEXT=12-04」（核对 schedule_aware 分支代码 L291 过渡期语义，**非**误配成永不报）|
| **补②** | `monitor_once_before.txt` 在位且内容为修正前真实 critical（150.6h/74h）|

### B 段：负向用例
| # | 输入 | 期望 |
|---|---|---|
| R1 | 真断更场景推演：disclosure age>216h（192+24）应 critical——**改阈值后真断更仍可报**（用隔离 yaml 或代码路径核 L620-627 分级，禁只信「应该能报」）| critical 可达 |
| R2 | fund_flow 停更>3 工作日仍 warning（未误关）| warning 可达 |
| R3 | dsde118 heartbeat schedule_aware 下 NEXT 不可用时兜底 gap 生效 | 不静默 |

## 三、R11 三机械 + 结案前三问
（标准同前：mtime 时序/首屏署名/可复跑证据）

## 四、禁止事项
- ❌ 非测试/质量会话不得写复核报告（R11）
- ❌ 不得改 yaml/monitor_tasks.py/PROD（只读复核）
- ❌ 不得以「PM 已复验过」代替独立复跑

## 五、交付物
复核报告：`虚拟团队/流转/复核报告-DS-QA-157-DS-DE-240独立复核-测试质量.md`；台账 QA-157。

> 📌 提示词见会话正文

*PM 派单 · 2026-12-01 · DS-QA-157*