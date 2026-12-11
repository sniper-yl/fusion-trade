# 派单：DS-DE-289 · 数据新鲜度维护机制（自动更新 + 图表仪表盘）

**派单方**：项目经理（PM）
**执行方**：数据工程
**单号**：DS-DE-289（索引新增行，系统线数据工程，P1）
**R11 类型**：R11 适用（写库/定时任务变更）
**缺陷来源**：DS-DE-288 暴露系统性问题——数据新鲜度无维护机制，当前只检测不更新，依赖人工响应

## 一、任务说明

- **背景**：DS-DE-288 核收发现数据新鲜度不够（stock_limit_up/stock_lianban/stock_zhaaban 2026-12-04 落后 3 交易日、position_snapshot PROD 2026-11-03 落后 25+ 交易日、account_equity_daily 为空），PM 协助用户执行 F1 systemd 安装后，用户提出建立系统性维护机制
- **目标**：建立数据新鲜度自动维护机制，检测到不够新鲜时自动触发更新，并建立图表形式仪表盘可视化监控
- **判据 E1~E6**（见下）
- **R11 预取**：DS-QA-253（测试/质量独立复核）
- **结案预取**：PM-1202

## 二、分三阶段交付

### 阶段 1：扩展检查覆盖（短期，1-2 天）

**任务**：
1. 添加 stock_lianban、position_snapshot、account_equity_daily 到 `config/daily_chain.yaml` freshness check
2. 定义分级阈值（核心表 critical_lag: 1，辅助表 critical_lag: 2-3）
3. 部署后立即检查当前新鲜度，触发告警（如有 stale 表）

**判据**：
- E1.1：三个表已添加到 daily_chain.yaml freshness check
- E1.2：分级阈值已定义并部署
- E1.3：跑一次 daily_chain.py --check-only，输出三个表的当前新鲜度状态

### 阶段 2：建立自动更新机制（中期，3-5 天）

**任务**：
1. 开发 freshness-driven update 模块（`scripts/freshness_update.py` 或扩展 run_daily_chain.py）
2. 检测到 stale 后自动触发对应表的更新脚本：
   - 核心表（stock_daily）：自动重跑 S1_daily_increment
   - 派生表（stock_limit_up、stock_lianban）：自动重跑 S2_derived_tables
   - 持仓快照（position_snapshot）：自动触发 S_refresh_position_snapshot
   - 账户权益（account_equity_daily）：自动触发 S_sync_account_snapshot
3. 处理并发锁（proc_lock）、失败重试、告警通知（Slack/邮件）
4. 部署到 systemd timer（每日自动检查+更新）

**判据**：
- E2.1：freshness_update.py 模块已开发，支持 --auto-update 模式
- E2.2：检测到 stale 表自动触发更新脚本，处理并发锁/失败重试
- E2.3：告警通知已实现（Slack/邮件），更新失败时告警
- E2.4：systemd timer 已部署，每日自动运行

### 阶段 3：建立新鲜度仪表盘（图表形式，2-3 天）

**任务**：
1. 将 `DataView.tsx` 的"数据集新鲜度矩阵"表格改为图表形式（用户明确要求更直观）
2. 图表类型建议（可组合使用）：
   - **甘特图/时间轴**：显示每个表的新鲜度历史（近 30 天，每天一格，红黄绿三色）
   - **状态仪表盘**：红黄绿三色圆形指示器（当前状态一目了然）
   - **趋势图**：最近 7-30 天落后交易日数变化趋势
3. 保留表格作为补充（图表下方折叠面板，点击展开看明细）

**判据**：
- E3.1：图表形式仪表盘已实现（甘特图/时间轴 + 状态指示器 + 趋势图，至少一种）
- E3.2：图表数据来自 /api/monitor/freshness 实值，禁造数
- E3.3：表格保留为补充（折叠面板）

## 三、判据 E1~E6（汇总）

- **E1**：阶段 1 扩展检查覆盖完成（三个表已添加、分级阈值已定义、当前状态已检查）
- **E2**：阶段 2 自动更新机制完成（freshness_update.py 已开发、自动触发更新、处理并发锁/失败重试、告警通知、systemd timer 已部署）
- **E3**：阶段 3 图表仪表盘完成（图表形式实现、数据来自实值、表格保留为补充）
- **E4**：实测验证（跑 daily_chain.py --auto-update，验证自动更新机制生效）
- **E5**：取证齐全（命令 + 实际输出，落 `data/dsde289/` 逐文件非零）
- **E6**：不动红线（不造数、不写死示意值、不污染既有数据、不改既有清洗规则）

## 四、反例门槛 R1~R5（必填，≥3 条）

- **R1 造数禁令**：缺失「—」不填 0，禁造示意值
- **R2 过度实现**：禁新增未规定的功能（如用户未要求的 ML 预测新鲜度）
- **R3 并发安全**：自动更新机制须处理并发锁（proc_lock），禁并发写库
- **R4 失败降级**：自动更新失败时降级为告警（不阻塞其他表更新），禁静默失败
- **R5 红线 R1~R6**：禁改台账/索引/流水（§五.1）、禁伪造证据凑 ok=true、禁倒果为因改台账

## 五、交付要求

- **交付件**：`虚拟团队/流转/交付-DS-DE-289-数据新鲜度维护机制-数据工程.md`
- **取证**：`data/dsde289/`（daily_chain.yaml 改动、freshness_update.py、DataView.tsx 图表代码、systemd timer 配置、实测输出）
- **R11 派单**：DS-QA-253（测试/质量独立复核）
- **结案预取**：PM-1202

**派单时间**：2026-12-09 · PM-1200