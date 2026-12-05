# 派单：DS-DE-274 · fundflow 告警 unit 修复（ExecStopPost 单行脚本化）+ DS-DE-264 遗留 C-2/C-3 收尾

> **单号**：DS-DE-274
> **索引**：#559（系统线任务表新行）
> **台账回合**：PM-1012
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新派单（DS-DE-266 结案裁定后的剩余项另单，用户 2026-12-05 拍板「266 如无执行必要可结案，其余的另单处理」）
> **优先级**：P1

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

- [x] 白名单检查：DS-DE-274 非白名单任务（pre_dispatch_check 通过，19:31）
- [x] 索引实行已读：#559 原不存在（新行）；#551（DS-DE-266）暂缓→本批改结案
- [x] 台账最新回合已读：PM-1010/PM-1011；264 C-2/C-3 口径源=QA-197 报告 §三
- [x] 交付件/报告 mtime 已读：无本单旧交付件；QA-197 报告 12-04 在案
- [x] 三源一致性确认：一致（DS-DE-274 全库 0 命中；264/266 状态与台账一致）
- [x] hm_map 专项核查：不涉及（本单无 hm_map 写库）

> **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
> **派单人/时间**：PM · 2026-12-05 19:31

---

## §一 任务目标

1. **unit 修复（PM-974 教训收口，生产告警通道恢复）**：`scripts/systemd/fusiontrader-fundflow-daily.service` L29 `ExecStopPost` 改**单行脚本引用**——告警逻辑落 `scripts/dsde274/fundflow_alert.sh`（unit 只引路径，业界标准，根治引号地狱）；交付**必附 `systemd-analyze verify scripts/systemd/fusiontrader-fundflow-daily.service` 零输出**（对本 unit 文件）；同步更新 `sudo_commands.md` 部署段（含 verify 预检步骤）。
   - 背景：12-04 新 unit 部署后 `Unbalanced quoting`、`unit will not be started`，已回滚；现网=旧 unit+新脚本，失败告警通道缺位（PM-974 §一.2）。
2. **C-2 注释口径更正（QA-197 §三）**：`scripts/slde094_daily_ingest.py` L376 附近注释「间隔 ≥60s 防延长封禁」与实际 `time.sleep(1.5)` 不符——更正注释为实际节流口径（1.5s/票、东财批间 6s±40%），**只改注释不改节流行为**。
3. **C-3 watch 上限过滤（QA-197 §三，1 行）**：`scripts/backfill_watch.sh` `get_gap_dates()`（L33-39）SQL 补 `AND trade_date <= date('now')`，防未来交易日白跑（trade_calendar MAX=2026-12-31 含 19 个未来日）。

## §二 前两次漏洞 → 本单针对性硬化

- PM-974 三方漏检（DE 交付/PM 粗评/QA-197 均未跑 verify）：本单 §三-A 把 `systemd-analyze verify` 零输出定为**交付硬条件**；粗评与 R11 同样必跑该命令（读配置行≠跑验证命令）。
- QA-197 C-2 教训（注释与行为漂移）：本单注释改动须与代码行为逐行对照后落笔。

## §三 验收门槛

### §三-A 正向门槛（必填）
- [ ] `systemd-analyze verify scripts/systemd/fusiontrader-fundflow-daily.service` **零输出**（原样贴命令+输出）
- [ ] `fundflow_alert.sh` 可执行（bash -n 语法过）且 unit 引用路径与落盘路径一致
- [ ] C-2 注释与代码行为一致（贴 L370-380 前后对照）
- [ ] C-3 过滤生效：`get_gap_dates()` 返回不含 >today 的日期（贴复算输出）
- [ ] 取证 `data/dsde274/` 全非零 + 三必答

### §三-B 反例门槛（必填，不得留空，不得少于 3 条）

| # | 反例输入（怎么造） | 期望行为（必须拒绝/告警/不落盘） |
|---|---|---|
| R1 | 故意在临时副本 unit 写跨行 ExecStopPost → systemd-analyze verify | verify 报错非零输出（证明验证手段真能拦坏配置） |
| R2 | 构造 trade_calendar 含未来日（现状即含至 12-31）→ 跑 get_gap_dates | 返回不含未来日（对照：改动前含 19 个未来日） |
| R3 | grep 全仓新增 `!important` 式硬压/`#6b7280` 类越界改动 / 改节流数值 | 零命中：本单禁改节流行为、禁越白名单 |

**判定**：三条全过才算交付；任一未验 = 交付不完整，PM 不予入库。

## §四 结论分档

PASS（全过）/ PASS_WITH_CAVEAT（非阻断缺陷如实登记）/ FAIL（任一硬门槛未过）。

## §五 执行约束

- ❌ 禁止用「N/N 通过」代替范围声明；交付件写明覆盖与未覆盖项。
- ❌ 禁改节流数值/业务行为（C-2 只动注释）；禁碰生产库（本单零写库）；禁改部署（sudo_commands.md 只改文档，实际 daemon-reload 由用户按文档执行）。
- ❌ 19:30~21:30 主链窗禁跑重活；交付件只准文末 R7 追加（若返工）。

## §六 交付物与取证

- `交付-DS-DE-274-fundflow告警unit修复与264遗留收尾-数据工程.md`（首行「# 交付：DS-DE-274」，三必答）
- 取证目录 `data/dsde274/`（wc -c 全非零；涉脚本改动贴 git diff）
- 台账取号：**回合 DE-284**（DE 段水位 DE-283+1；落盘前 grep 自证）

## §七 零越权边界

- 白名单：`scripts/systemd/fusiontrader-fundflow-daily.service`、`scripts/dsde274/`（新增）、`scripts/slde094_daily_ingest.py`（仅注释）、`scripts/backfill_watch.sh`（仅 get_gap_dates 1 行）、`sudo_commands.md`、`data/dsde274/`
- 禁碰：生产库、src/、orchestrator/、web/、其他 unit 文件、`scripts/slde094_daily_ingest.py` 代码逻辑

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派（命中：代码改动+unit 配置变更）**，预取 DS-QA-208 → 结案评审 → 结案 → git。

## §九 依据

- 用户 2026-12-05 裁定「DS-DE-266 如无执行必要可结案，其余的另单处理」
- PM-974（unit 部署失败回滚 + verify 教训）、QA-197 §三 C-2/C-3、PM-1010（266 暂缓裁定）
- 业界：systemd ExecStopPost 单行引用外部脚本为标准做法【适配】

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
| 项 | 内容 |
|---|---|
| 线别 | ☑ 协调线（结案人=PM） |
| 判定依据 | 文件前缀 DS-、交付物为脚本/文档、不触策略线 gate |

### ② 预取编号
| 项 | 内容 |
|---|---|
| 本线当前最大号 | PM-1011（补记；回合水位 PM-1010） |
| 预取结案编号 | **PM-1013** |
| 锁定时点 | 2026-12-05（漂移则重算并说明） |

### ③ 结案判据
- [ ] §三-A 五项全 ☑（含 verify 零输出）
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-208）报告 PASS/以上　状态：☐ 通过 / ☐ 不适用
- **结案判定**：☐ 全部通过 → 结案放行提交　☐ 未通过 → 退回/返工

### ④ 交付物文件边界（结案 commit 只 add 这些）
| # | 文件/路径 | 性质 | 归属确认 |
|---|---|---|---|
| 1 | scripts/systemd/fusiontrader-fundflow-daily.service | 修改 | ☐ 属本单 |
| 2 | scripts/dsde274/fundflow_alert.sh | 新增 | ☐ 属本单 |
| 3 | scripts/slde094_daily_ingest.py | 修改（仅注释） | ☐ 属本单 |
| 4 | scripts/backfill_watch.sh | 修改（1 行） | ☐ 属本单 |
| 5 | sudo_commands.md | 修改 | ☐ 属本单 |
| 6 | 虚拟团队/流转/交付-DS-DE-274-*.md | 新增 | ☐ 属本单 |
> 边界声明：结案提交仅覆盖上表；工作区其他未结案改动一律不纳入。

---

*PM 派单 · 2026-12-05 · DS-DE-274 · #559*
