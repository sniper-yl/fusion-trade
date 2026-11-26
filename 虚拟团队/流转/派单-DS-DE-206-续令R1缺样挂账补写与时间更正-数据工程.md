# 派单：DS-DE-206 续令 · R-1 缺样挂账补写 + 报告时间窗更正

> **单号**：DS-DE-206（续令，不新占任务号）　**索引**：#430　**台账回合**：PM-620
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：补执行（协调线 PM 结案）　**立单时间**：2026-11-26 15:1x
> **优先级**：**P0 · 时间敏感**——今日 19:45 前完成（20:00 dsde155 首跑前留 buffer）
> 📌 提示词见会话正文（本文件只留占位注记；承接角色按会话正文提示词执行）

---

## §零 前置状态核实（PM-620 已核，2026-11-26 15:07）

| 核查项 | 实测 | 结论 |
|---|---|---|
| 索引 #430 状态 | 🟡 评估到账·R-1 挂账待写库（PM-619） | 与台账一致 |
| 台账最新回合 | PM-619「五、待用户拍板派单」第 2 项：DE-206 R-1 补写（15:05–20:00 窗口） | 用户 15:0x 已拍板「立即派」 |
| `quality_ledger` sampler/gateway 行 | **0 行**（PM 15:07 mode=ro 亲查） | R-1 确未写 |
| 今日采样产物 | `data/dsde116/samples_2026-11-26_*.jsonl` = **0 个**（PM 亲查） | 缺样坐实 |
| 评估报告时间 | `data/dsde206/source_eval_report.md` mtime **09:48**，首页却称「执行窗口 09:36–13:02」 | **时间窗不实**（13:02 晚于 09:48），须 R7 更正 |
| 白名单 | 非白名单任务 | 常规检查 |
| 三源一致性 | 索引=台账=库面/文件事实 | ✅ 一致 |
| 派单前脚本 | `bash scripts/pre_dispatch_check.sh DS-DE-206` → 允许（EXIT=0；脚本 §3 用 Windows 路径，mtime 已由 PM 人工补核） | 通过 |

---

## §一 任务目标

原派单 §一 R-1 未执行（库面无挂账行），且评估报告时间窗自相矛盾。本续令**只补 R-1 与留痕更正**，不重做评估、不实施任何源切换。

---

## §二 动作（按序）

### R-1 补 13:00 轮缺样证据（只读）

1. 执行时点复跑：`ls data/dsde116/samples_2026-11-26_*` 应为 0 个；`data/dsde116/` 下无今日 `samples_2026-11-26_*.jsonl`。
2. 取 13:00 轮 systemd 证据：`journalctl -u fusiontrader-dsde116-sampler.service --since "2026-11-26 13:00" --until "2026-11-26 13:10"`（EXIT=2 / INVALIDARGUMENT）+ 服务状态 `systemctl status fusiontrader-dsde116-sampler.service`（failed/inactive）。
3. 将上述证据落 `data/dsde206/no_sample_evidence_20261126.json`（含：检查时间、两轮 journal 摘要、样本文件清单=空、unit 状态）。

### R-2 写 quality_ledger（本单唯一写库动作，1 行）

- `issue_type='sampler_mcp_gateway_missing'`；`trade_date='2026-11-26'`；`resolved=0`。
- `code`：池级单条或采样池 3 只票，执行方定口径并在 detail 写明；与现有 ledger 的行粒度风格保持一致。
- `detail` 必须含：`rounds=09:30/13:00 both empty; cause=neodata gateway undiscoverable on Ubuntu (CODEBUDDY_MCP_CONFIG unset / port 11583 absent / config missing / gateway_discover ROOT Windows-only); evidence=journal_dsde116_20261126.log + 0 sample files; ref=PM-588/PM-620`
- `level_tag`：按 `quality_ledger` 现有枚举/惯例取值；无枚举则用 `critical` 并在交付件说明依据。
- 写库卫生（沿 DS-DE-205 §四）：单条 INSERT + `busy_timeout`；**先 `wal_checkpoint(TRUNCATE)` 再取前后 sha256 指纹**；fp_diff target 仅 `quality_ledger`、`unexpected=[]`。
- 时间：现在起至 **19:45**，不跨 dsde155 20:00 首跑。

### R-3 报告时间窗 R7 更正（追加，不删原文）

- `data/dsde206/source_eval_report.md` 首页「执行窗口 09:36–13:02」系不实表述：文件 09:48 已产出，13:02 的 13:00 轮不可能在其内。
- 在文末**追加** R7 注记：`R7 更正（2026-11-26 15:xx）：原「执行窗口 09:36–13:02」应为「09:36–09:48 开盘时段采集；13:00 轮零样本证据于 15:xx 补录（见 no_sample_evidence_20261126.json）」。原文保留不删。`
- 不得改写报告结论与数据表。

### R-4 补交付件（原派单要求但流转目录缺失）

- 新建 `虚拟团队/流转/交付-DS-DE-206-dsde116缺样挂账与直连评估-数据工程.md`，含：R-1 证据、ledger 行 id 与前后查询、fp_diff、R-3 更正说明、评估报告要点索引（不复制长文）。

---

## §三 验收门槛

- [ ] `quality_ledger` 恰新增 **1 行**，字段/文案满足 §二 R-2；PM 可 mode=ro 直接查到
- [ ] 今日 `samples_2026-11-26_*` = 0 个，证据 JSON 含两轮 journal 摘要
- [ ] fp_diff 前后：仅 `quality_ledger` 变化、`unexpected=[]`
- [ ] 报告 R7 更正为**追加**（原文与 mtime 链可追溯）
- [ ] 交付件落盘且头注实际执行时间（禁止再出现"未来时点"）
- [ ] 19:45 前完成，dsde155 20:00 首跑不受影响

---

## §四 禁止事项（本单最易踩）

- ❌ 不得实施任何数据源切换/改代码（评估归评估，实施另立单）
- ❌ 不得启停/修复 dsde116 unit（sudo 动作归用户，见台账 PM-618 §四命令）
- ❌ 不得碰 dsde155 / rt-poll / de152 任何 unit 或配置
- ❌ 只许写 `quality_ledger` 1 行，其他表零写；不得扩成批量挂账
- ❌ 不造时间戳、不提前挂账（13:00 轮已过，事实满足）
- ❌ 不判 gate/admission/OOS、不起子代理、不 `git add`

---

## §五 交付物

| # | 落点 | 内容 |
|---|---|---|
| 1 | `data/dsde206/no_sample_evidence_20261126.json` | 两轮缺样证据（检查时点/样本清单=空/unit 状态） |
| 2 | `data/dsde206/ledger_record.json` | 挂账前后查询 + ledger id + fp_diff |
| 3 | `data/dsde206/source_eval_report.md` | R7 追加更正注记（原文不删） |
| 4 | `虚拟团队/流转/交付-DS-DE-206-dsde116缺样挂账与直连评估-数据工程.md` | 交付报告 |

---

## §六 业界参考 + 本项目处置

| 项 | 业界做法 | 处置 |
|---|---|---|
| 数据质量事件台账 | DQ 平台通行 incident ledger（issue_type/影响面/状态 open-resolved） | **【照搬】** 沿用 `quality_ledger` 既有 schema，不新造表 |
| 写库前后指纹 | 事务性快照 + 行级 diff（业界标准校验） | **【适配】** SQLite WAL 下先 checkpoint 再取 sha256；fp_diff 只锁定目标表 |

---

## §七 依据

- `派单-DS-DE-206-dsde116缺样挂账与直连评估-数据工程.md` §一/§三
- `监督结论-PM-579-617-外部监督者.md` G 建议 P0：DE-206 R-1 今日 15:05–20:00 写库
- 台账 PM-619 §五；用户 2026-11-26 15:0x 拍板「立即派」

---

## §八 Git 结案提交锁定（四字段，派单即锁定）

| 字段 | 值 |
|---|---|
| 归属线 | 协调线（系统线），PM 结案并提交（PM-xxx） |
| 任务编号 | DS-DE-206（续令，不占新号；索引 #430） |
| 结案判据 | §三验收门槛全过 + PM 亲验（查 ledger 行、0 样本、R7 注记） |
| 交付物边界 | 仅 §五 四项 + 1 行 quality_ledger 写；不改代码/unit/索引主表 |

> 免 R11（沿原派单：1 行台账 + 纯文档，无业务代码/批量数据），PM 亲验后向用户说明。

---

*PM 派单 · 2026-11-26 PM-620 · DS-DE-206 续令*
