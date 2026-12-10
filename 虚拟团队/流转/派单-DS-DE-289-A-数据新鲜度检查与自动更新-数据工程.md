# 派单：DS-DE-289-A · 数据新鲜度检测 + 受控自动写库（数据侧）

**派单方**：项目经理（PM）
**执行方**：数据工程
**单号**：DS-DE-289-A（索引 #605，系统线数据工程，P1）
**R11 类型**：R11 适用（写库/定时任务变更）
**缺陷来源**：DS-DE-288 暴露系统性问题——数据新鲜度无维护机制，只检测不更新，依赖人工响应
**拆单依据**：用户 2026-12-09 裁定「拆单：DS-DE-289-A 数据侧 + DS-DEV-* 前端图表」
**调度权限核正**：用户 2026-12-09 裁定「数据新鲜度检测 + 受控自动写库」（item #16 e163）

## 一、范围（仅数据侧，不含前端）

- **背景**：DS-DE-288 核收发现数据新鲜度不够，PM 协助用户执行 F1 systemd 安装后，用户提出建立系统性维护机制
- **目标**：建立「数据新鲜度检测 + 受控自动写库」能力——**不是无条件自动更新，而是受控写库**（源端就绪校验 + 事务化 + 幂等 + 写前备份 + 写后校验 + 失败回滚 + 审计台账 + 熔断阈值）
- **数据侧交付边界**：本单最多保证 `/api/monitor/data-freshness`（或 freshness check 输出）真实数据，不承担前端可视化验收（已拆给 DS-DEV-289）

## 二、事实核正（数据工程 2026-12-09 边界核正，PM 已确认）

- `account_equity_daily` 在 **SIM** `data/fusiontrader_sim.db`（非 PROD `data/fusiontrader.db`）
- `position_snapshot` 日期列是 **`snapshot_date`**（非 trade_date）
- `stock_lianban` 日期列是 **`trade_date`**
- 阶段 1 验收命令：`run_daily_chain.py report`（只读 N 日红黄绿，**不跑生产链**）；`run_daily_chain.py` 只有 run/backfill/report，无 check；`scripts/dsde231_postclose_refresh.py --check-only` 只查就绪门不算完整 freshness

## 三、阶段 1：扩展检查覆盖（精确增量，禁覆盖）

**任务**：在 `config/daily_chain.yaml` freshness check **增量添加**（现有 S1 freshness 已有 stock_limit_up / stock_zhaaban / daily_market_cap / stock_st_history，**禁覆盖已过口径**）：

| 表 | 库 | 日期列 | 建议阈值（分级） |
|----|----|--------|-----------------|
| `stock_lianban` | PROD | `trade_date` | 核心表 critical_lag: 1，辅助表 2-3（PM 建议，数据工程可调） |
| `position_snapshot` | PROD + SIM | `snapshot_date` | 分级阈值（PM 建议，数据工程可调） |
| `account_equity_daily` | **SIM** | `trade_date`（已确认存在） | 分级阈值（PM 建议，数据工程可调） |

**判据**：
- E1.1：三表已**增量添加**到 daily_chain.yaml freshness check（禁覆盖现有四表口径）
- E1.2：分级阈值已定义并部署（核心表/辅助表区分）
- E1.3：跑 `run_daily_chain.py report`（只读，不跑生产链）输出三表当前新鲜度状态

## 四、阶段 2：受控自动写库（用户裁定，调度权限已核正）

**用户裁定**（item #16 e163）：新增「数据新鲜度检测 + 受控自动写库」能力，范围 ①~⑤。

**任务**：
1. **只读检测脚本**（`scripts/freshness_detect.py` 或扩展 `run_daily_chain.py`）：按表定义新鲜度阈值与判定口径，输出 stale 表清单（不写库）
2. **写库前校验**：写库前必须校验源端就绪（对应表的上游数据已到货），否则**只告警不写**
3. **受控写库动作**（`scripts/freshness_update.py`）：
   - 事务化（失败回滚）
   - 幂等（重复执行不产生重复数据）
   - 写前在线备份（`scripts/db_snapshot.py` 备份）
   - 写后行数与日期边界校验
   - 失败回滚并告警
4. **审计台账**：每次写库落审计记录（时间、表名、写入行数、写前/写后 md5、操作人、结果）
5. **熔断阈值**：日写入次数熔断（超阈值停止自动写库，转人工）

**硬约束**：
- **并发锁**：`freshness_update.py` **不能在 `run_daily_chain` 已持 `proc_lock` 时再启动整链**；也不能让 stale 触发绕过 `S0b` / `S_fetch_*` 等前置
- **gate 不可绕过**：`position_snapshot` 不能在 `external_changes_verified` 未由权威持仓源证明时自动插入；`account_equity_daily` 不能绕过 `S_sync_account_snapshot` 的 `position_snapshot` / account gate；`stock_lianban` / `stock_limit_up` 只触发 `S2` 不能证明源数据已到货
- **不改 orchestrator 状态机、不代签、不绕过派单前置卡点**（用户约束）

**告警出口**：用户裁定「受控自动写库」意味着自动写库已获授权，但告警出口仍需确认——PM 建议 Slack（ORCA 消息），接收人 PM 本人；失败重试 3 次/5min 退避；systemd timer 部署需 root 权限（由 PM 协助用户安装，经验同 DS-DE-288 F1）

**白名单豁免**：白名单项须在 `justified_exceptions.json` 登记豁免并通过三读一核（数据工程维护该文件）

**判据**：
- E2.1：只读检测脚本已开发，按表定义新鲜度阈值与判定口径输出 stale 表清单
- E2.2：写库前校验源端就绪，未就绪只告警不写
- E2.3：写库动作事务化、幂等、写前备份、写后校验、失败回滚并告警
- E2.4：审计台账每次写库落记录
- E2.5：熔断阈值已实现（日写入次数超限停止自动写库）
- E2.6：systemd timer 已部署，每日自动运行（部署权限待 PM 协助）

## 五、判据 E1~E6（汇总）

- **E1**：阶段 1 扩展检查覆盖完成（三表增量添加、分级阈值、当前状态检查）
- **E2**：阶段 2 受控自动写库完成（只读检测 + 源端校验 + 事务化写库 + 审计台账 + 熔断阈值 + systemd timer）
- **E3**：（已拆给 DS-DEV-289，本单不承担前端图表）
- **E4**：实测验证（重复执行不产生重复数据；源端未同步时不写库且告警；注入脏数据能回滚；白名单豁免通过三读一核）
- **E5**：取证齐全（命令 + 实际输出 + 审计台账样例，落 `data/dsde289a/` 逐文件非零）
- **E6**：不动红线（不造数、不写死示意值、不污染既有数据、不改既有清洗规则、不绕过 gate、不代签、不改 orchestrator 状态机）

## 六、反例门槛 R1~R5（必填，≥3 条）

- **R1 造数禁令**：缺失「—」不填 0，禁造示意值
- **R2 过度实现**：禁新增未规定的功能（如用户未要求的 ML 预测新鲜度）
- **R3 并发安全**：自动更新须处理并发锁（proc_lock），禁并发写库、禁绕过 run_daily_chain 持锁；写库前校验源端就绪
- **R4 失败降级**：自动写库失败时降级为告警（不阻塞其他表更新），禁静默失败、禁绕过 gate 凑 ok=true；注入脏数据能回滚
- **R5 红线 R1~R6**：禁改台账/索引/流水（§五.1）、禁伪造证据、禁倒果为因改台账、不代签、不绕过前置卡点

## 七、开工前置（PM 待办）

1. **并发协调**：DS-DE-288 F2 已占用/占用过 `daily_chain` proc_lock，本单不能并发跑另一条生产链，需等 DS-DE-288 F2 结果
2. **account_equity_daily 日期列**：数据工程确认实际列名（已确认 trade_date）
3. **告警出口**：用户裁定「受控自动写库」已获授权，告警出口 PM 建议 Slack，接收人 PM 本人；失败重试 3 次/5min 退避；systemd timer 部署由 PM 协助用户安装
4. **白名单豁免**：`justified_exceptions.json` 由数据工程维护，豁免项需 PM 三读一核

## 八、交付要求

- **交付件**：`虚拟团队/流转/交付-DS-DE-289-A-数据新鲜度检测与受控自动写库-数据工程.md`
- **取证**：`data/dsde289a/`（只读检测脚本、受控写库脚本、审计台账样例、systemd timer 配置、实测输出、回滚测试证据）
- **R11 派单**：DS-QA-253（测试/质量独立复核，数据侧）
- **结案预取**：PM-1206

**派单时间**：2026-12-09 · PM-1204（拆单重立）+ PM-1209（用户裁定调度权限）
**拆单来源**：DS-DE-289（原单）+ 数据工程边界核正 + 用户裁定
**调度权限核正**：用户 2026-12-09 裁定「数据新鲜度检测 + 受控自动写库」（item #16 e163）
