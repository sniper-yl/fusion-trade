# 派单：DS-DE-266 · fundflow 收口四件套（新浪端点切换+四日缺口回补+两低危修复+unit 告警修复）

> **单号**：DS-DE-266　**索引**：#551　**台账回合**：PM-976
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：新派单（**#505 收口攻坚单**——合并 DS-DE-264 遗留 C-1/C-2/C-3 + PM-974 unit 缺陷 + 用户「保可获得性」口径）　**立单时间**：2026-12-04 23:10
> **优先级**：P0（东财封禁第 5 天，缺口每日 +1；unit 能力上线阻塞 #505 收口）

## §零 前置状态核实确认

- [x] 白名单检查：不涉及
- [x] 索引实行已读：#505 执行中；#548 结案（unit 缺陷登记待本单修）；#549 已派发（UI 域不冲突）；无同主题在办
- [x] 台账最新回合已读：PM-975（回滚复验通过，连续性恢复）
- [x] 交付件 mtime：QA-197 报告 18:31（C-1 端点亲测 12/12 命中=本单依据）
- [x] 三源一致性：☑ 一致
- [x] 现装 unit=1127B 旧版（回滚态），本单修复版部署后替换

## §一 任务目标（四件套）

### A · 新浪端点切换（QA-197 C-1 落地）
`scripts/slde094_daily_ingest.py` 的 `fetch_sina_moneyflow`（L325-335，现用 `CN_Bill.getBillList` 本地空响应）→ 切换为 **`MoneyFlow.ssl_qsfx_lscjfb`**（单票按日历史，参数 `page/num/sort=opendate/asc/daima`，返回 `opendate/netamount`；QA 亲测 12/12 命中在案）。要求：①1.5s/票节流保留 ②档位字段 NULL（净额型源，与 ths 同待遇，**source='sina' 分组，禁与东财档位字段混算**）③解析逻辑复用现有 `opendate` 匹配。

### B · 四日缺口回补（11-30/12-01/12-02/12-03）
- 经 A 端点逐票回补：全市场 ≈5,220 票×4 日 ≈20,880 请求 ≈**8.7h 长窗口**（契合 #505 S6 独立长窗口设计）
- **动态缺口清单**（trade_calendar MINUS 库内，含 today 上限——与 C 项修复联动）
- **可中断可续跑**（checkpoint/`--resume`，跨夜间链窗口安全：20:00~21:30 主链时段暂停请求，避开源端与生产竞争）
- **首写优先**（复用 265 `common.py` 机制）：已有行不覆盖；每行 `source='sina'`
- 完成判据：四日行数各 5,212~5,220（源端确无的票如实登记差额）

### C · 两低危修复（DS-DE-264 结案后登记项）
- **C-2**：`slde094_daily_ingest.py` L376 注释「间隔 ≥60s」vs 实际 `sleep(1.5)` 口径漂移——注释改准确（1.5s/票请求间隔 + 批间节流分写）
- **C-3**：`backfill_watch.sh` `get_gap_dates()` 缺 today 上限过滤（曾误含未来 19 日）——加 `AND trade_date <= date('now')`

### D · unit 告警修复（PM-974 缺陷，#505 条件②能力上线）
- **单行脚本方案**（业界标准，根治引号地狱）：告警逻辑落 `scripts/dsde266/fundflow_alert.sh`（读 `$SERVICE_RESULT/$EXIT_CODE`，失败/熔断调 notify_cmd，全退出码安全）；unit 的 `ExecStopPost=/home/super/workbuddy/fusion-trade/scripts/dsde266/fundflow_alert.sh` **单行引用**
- unit 保留已验证项：`Restart=on-failure` / `RestartSec=1800` / `RestartPreventExitStatus=3` / `StartLimit*` 在 [Unit] 段 / `FUNDFLOW_EVID` 指向 dsde266
- **验收硬条件：`systemd-analyze verify` 对仓库 unit 文件零输出**（PM-974 教训固化，交付必附输出）
- `sudo_commands.md` 更新至 `data/dsde266/`（部署三步+验证+回滚，**不再含 restart 步骤**——PM-974 已证 oneshot restart 会立即重跑采集）

## §二 执行约束

- R1 禁造数：源端确无的票/日 NULL+登记；跨源禁混写（首写优先）；东财既有行零改动
- 节流：1.5s/票 + 夜间链窗口（20:00~21:30）暂停；探测重试上限 3 次/日（20260506 型 403 照 265 模式登记）
- 不改 `src/`、`web/`、pipeline；不动 #549 前端域；不碰现装 unit（部署归 PM/用户 sudo）
- 取证 `data/dsde266/` 逐文件非零；DE 硬自检三行实况；交付件首行 `# 交付：DS-DE-266 · …`

## §三 验收门槛

### §三-A 正向
- [ ] E1 端点切换：新端点单票实测 ≥3 票×缺口日有值（命令+输出）+ 旧端点调用路径清零
- [ ] E2 四日回补：逐日行数+source 分布+差额票登记；东财既有行 md5/行数零改动
- [ ] E3 续跑安全：checkpoint 中断恢复实测（kill→resume 无重复无空洞）
- [ ] E4 C-2/C-3：diff 证据 + watch 干跑缺口清单不含未来日
- [ ] E5 unit：`systemd-analyze verify` **零输出**（必附）+ 告警脚本直接调用实测（模拟环境变量→notify-send 退出码 0）
- [ ] E6 sudo_commands 更新（无 restart 步骤版）
- [ ] E7 完成后 #505 两条件状态报告（缺口清零？unit 待部署？）

### §三-B 反例（≥3）
| # | 反例 | 期望 |
|---|---|---|
| R1 | sina 行填入档位字段/与东财行同 key 覆盖 | 拒绝（NULL+首写优先） |
| R2 | unit 文件任何多行 Exec* 值 | verify 必报错——交付前自查零输出 |
| R3 | 回补在 20:00~21:30 主链窗口打源 | 拒绝（暂停逻辑实测日志） |

## §四 结论分档
PASS=四件套全过+缺口清零 → **#505 具备收口条件**（PM 一并结案 #505/#548 关联/本单）；PASS_WITH_CAVEAT=个别日源端确无票差如实登记；FAIL=造数/混写/verify 未过。

## §五~§七（执行约束/交付/零越权）
交付件+`scripts/dsde266/`+`data/dsde266/`；不改前端/src/pipeline；不自行 sudo 部署；不判 gate；不动 264/265 已交付内容（只增量）。

## §八 后续流程
交付 → PM 受理+粗评（**必跑 systemd-analyze verify**）→ 派 R11 **DS-QA-200** → 结案评审 → 结案 + **#505 收口评审（一并）** → git。

## §九 依据
QA-197 报告 §三 C-1（端点亲测 12/12）；PM-974（unit 缺陷+verify 教训固化）；PM-975（回滚复验）；#505 派单 R-3 原始目标；用户「保可获得性/不等解封」口径（2026-12-04 多次拍板）。

## §十 Git 结案提交锁定

| ①归属线 | ☑ 协调线（PM 结案提交）——DS-DE-* 系统线 |
|---|---|
| ②预取编号 | 结案预取 **PM-977**；R11 预取 **DS-QA-200**；锁定 2026-12-04 |
| ③结案判据 | E1~E7 + R1~R3 + R11 PASS + verify 零输出 |
| ④交付物边界 | `交付-DS-DE-266-*.md`、`scripts/slde094_daily_ingest.py`（修改）、`scripts/backfill_watch.sh`（修改）、`scripts/dsde266/`（新增）、`scripts/systemd/fusiontrader-fundflow-daily.service`（修改）；`data/dsde266/` 与主库数据不入 git |

*PM 派单 · 2026-12-04 · DS-DE-266*
