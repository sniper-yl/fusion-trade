# 交付：DS-DE-206 续令 · R-1 缺样挂账补写 + 报告时间窗更正 · 数据工程

> **单号**：DS-DE-206（续令，不占新号）　**索引**：#430　**台账回合**：PM-620
> **承接角色**：数据工程　**线别**：系统线（协调线 PM 结案）
> **实际执行时间**：2026-11-26 15:11–15:14（CST；证据取数 15:12:20 / 写库 15:12:56 / R7 注记 15:14）
> **范围**：只补 R-1 证据与留痕更正；未实施源切换、未启停/修复 dsde116 unit、未 git add。

---

## §一 R-1 · 两轮缺样证据（只读）

产物：`data/dsde206/no_sample_evidence_20261126.json`（checked_at=2026-11-26T15:12:20）

| 项 | 实测 |
|---|---|
| 今日样本文件 | `data/dsde116/samples_2026-11-26_*` = **0 个** |
| 09:30 轮 | 09:30:01 Starting → 09:30:16 `status=2/INVALIDARGUMENT` → Failed（CPU 49.671s / 15.096s / 167.4M） |
| 13:00 轮 | 13:00:10 Starting → 13:00:25 `status=2/INVALIDARGUMENT` → Failed（CPU 49.774s / 15.188s / 166.4M） |
| unit 状态 | ActiveState=failed / SubState=failed / Result=exit-code / ExecMainStatus=2 / ExecMainStartTimestamp=13:00:10 |
| 网关只读复测 | `source=failed: 无法发现 neodata 网关（环境变量无、端口扫描无命中、config 文件无或无效）` |
| 第二阻塞 | `TRADING_DAYS_TARGET={"2026-11-23","2026-11-24","2026-11-25"}`，**不含 11-26**（网关修好亦返回 NOT_TRADING_DAY，归实施单） |
| 交叉引用 | `data/dsde209/journal_dsde116_20261126.log`（10 行，sha256=c05d6f8c…fcf8136） |

> 证据采集方式：`journalctl` / `systemctl show` / 文件 glob，均为只读；未执行任何启停、disable、enable 动作。

---

## §二 R-2 · quality_ledger 挂账（本单唯一库写，1 行）

| 字段 | 值 |
|---|---|
| id | **664** |
| ts | 2026-11-26T15:12:56 |
| code | `pool:dsde116` |
| trade_date | 2026-11-26 |
| issue_type | `sampler_mcp_gateway_missing` |
| resolved | 0 |
| level_tag | `advice` |
| detail | `rounds=09:30/13:00 both empty; cause=neodata gateway undiscoverable on Ubuntu (CODEBUDDY_MCP_CONFIG unset / port 11583 absent / config missing / gateway_discover ROOT Windows-only); evidence=journal_dsde116_20261126.log + 0 sample files; ref=PM-588/PM-620; second_blocker=TRADING_DAYS_TARGET whitelist 未含 11-26 (修好网关亦需同步改白名单, 归实施单); scope=pool级单条 pool=600519.SH/000933.SZ/603235.SH (一事件一行, 不按3票拆行避免重复计数)` |

**口径说明**
- `code` 取池级单条：§四限定「只许写 1 行」，若按 3 票拆行将产生 3 行；detail 已完整列出池内 3 只票。与现有 per-code 行粒度风格的偏离及原因在此留痕。
- `level_tag` 取 `advice`：`虚拟团队/数据字典.md` 明确该列枚举为 `advice / validation` 二值；本行是数据质量事件（非验证层数据），故用 `advice`，不启用派单备选 `critical`。

**写库卫生（DS-DE-205 §四）**
- 单条 INSERT + `busy_timeout=15000`；写入前/后各 `wal_checkpoint(TRUNCATE)`；sha256 均在 checkpoint 之后采集。
- `journal_mode=wal`；本次 checkpoint 返回 `(busy=0, log=0, checkpointed=0)`（WAL 无帧，checkpoint 为空操作，非失败）。
- 指纹：before=`6ee22709…db0973`（661 行）→ after=`e7ef3f91…d3263d`（662 行）。
- **fp_diff**：target 仅 `quality_ledger`；added_ids=[664]；removed_ids=[]；modified_ids=[]；**unexpected=[]**。
- 独立复核（mode=ro，另起连接）：after 去掉 id=664 后重算 sha = `6ee22709…db0973`，与 before **完全一致**。

产物：`data/dsde206/ledger_record.json`。

---

## §三 R-3 · 评估报告时间窗 R7 更正（追加，原文不删）

对象：`data/dsde206/source_eval_report.md`（原 mtime 2026-11-26 09:48:49）

文末已追加：

> R7 更正（2026-11-26 15:14）：原「执行窗口 09:36–13:02」应为「09:36–09:48 开盘时段采集；13:00 轮零样本证据于 15:12 补录（见 `data/dsde206/no_sample_evidence_20261126.json`）」。原文保留不删。

并附两行事实边界：文件 mtime 09:48:49；13:00 轮 13:00:10 触发、13:00:25 exit=2 零样本，不在「采集窗口」内。报告结论与数据表未改动。

---

## §四 评估报告要点索引（不复制长文）

`data/dsde206/source_eval_report.md` 结论摘要（实施另立单，本单不动）：

1. **推荐主源** = sina `hq.sinajs.cn` 批量直连（复用 rt-poll 现有通道），开盘窗 4/4 成功、延迟最稳、1 请求覆盖 3 票；代价是 `market_status`/`trace_id` 语义降级，`caliber` 须改口径 → **实施前须架构确认**。
2. **备源** = 东财 push2 `stock/get` 单票；本 IP 限流敏感，禁叠加全市场分页调用。
3. **排除** akshare `stock_zh_a_spot_em`（59 分页/次，必触发限流）与 pytdx（本机行情面返回空）。
4. **dsde122**（12-01 月检）依赖 iFinD，Ubuntu 同样必空跑、无免费等价直连；建议回 Windows 执行或改期，**12-01 前须拍板**。
5. 报告 §〇 已修正派单两处前提（rt-poll 实际用 sina 非 pytdx；dsde122 用 iFinD 非 neodata）。

---

## §五 三个必答字段

- **数据口径声明**：本轮**未动**任何数据清洗/填充逻辑；唯一库写为 `quality_ledger` 1 行（id=664），未改任何行情/财务数据。
- **指标来源声明**：本轮**未动**指标计算，盘后/实时无需同步。
- **未成交/未执行记录**：不涉及回测或交易信号，不适用。相关事实：dsde116 今日 09:30/13:00 两轮均未产出样本（采样作业触发但未执行成功，已挂账 id=664）。

---

## §六 验收门槛自查（派单 §三）

| # | 门槛 | 结果 |
|---|---|---|
| 1 | quality_ledger 恰新增 1 行，字段/文案满足 R-2 | ✅ 662 行、id=664，mode=ro 可直接查 |
| 2 | 今日 samples=0，证据 JSON 含两轮 journal 摘要 | ✅ `no_sample_evidence_20261126.json` |
| 3 | fp_diff 前后仅 quality_ledger 变化、unexpected=[] | ✅ 独立复核 sha 一致 |
| 4 | 报告 R7 更正为追加，原文与 mtime 链可追溯 | ✅ 09:48:49 原文保留，15:14 追加注记 |
| 5 | 交付件头注实际执行时间，无未来时点 | ✅ 15:11–15:14 |
| 6 | 19:45 前完成，不影响 dsde155 20:00 首跑 | ✅ 15:14 完成；未触碰 dsde155/rt-poll/de152 |

---

## §七 遗留/风险

1. **dsde116 timer 仍 enabled+active**（下一触发 2026-11-27 09:30）：`systemctl disable --now` 需 sudo，归 PM/用户补做（沿交付-DS-DE-209 §一.5 / PM-618 §四）；即使再触发也因网关断链 exit=2、**不产样本、不污染库**。
2. **第二阻塞白名单**：`TRADING_DAYS_TARGET` 硬编码不含 11-26；源切换实施单必须同步改为 `trade_calendar` 动态查询。
3. **dsde122 12-01 月检**：iFinD 断链未解，须在 12-01 前拍板（回 Windows 执行 / 改期），否则静默空跑。
4. 本单未改代码逻辑、未改 unit、未碰其他表；`data/` 变更不入 git。

---

## §八 Git（不提交，交 PM）

- 本会话**未执行 `git add` / commit / push**。
- 归属线：协调线（系统线），PM 结案并提交（PM-xxx）；结案判据 = §三全过 + PM 亲验（查 id=664、0 样本、R7 注记）。
- 待 PM 复核的改动文件：
  - `scripts/dsde206_no_sample_evidence.py`（改：证据输出名与两轮采集）
  - `scripts/dsde206_ledger_post.py`（改：detail/code/level_tag/fp_diff）
  - `虚拟团队/流转/交付-DS-DE-206-dsde116缺样挂账与直连评估-数据工程.md`（本文件，新增）
- 数据侧留痕（`data/` 永不入 git）：
  - `data/dsde206/no_sample_evidence_20261126.json`
  - `data/dsde206/ledger_record.json`
  - `data/dsde206/source_eval_report.md`（R7 追加）

---

*数据工程产出 · DS-DE-206 续令 · 2026-11-26 15:14*
