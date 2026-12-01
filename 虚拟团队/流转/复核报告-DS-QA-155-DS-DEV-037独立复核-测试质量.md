# 复核报告：DS-QA-155 独立复核 DS-DEV-037（定时任务监控出口：API 两端点 + UI 面板 + 每日报告 + 通知）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DEV-037（索引 #495；交付件 DEV-037，2026-12-01 09:44；台账 DEV-037；派单回合 PM-795）
对应复核单：复核单-DS-QA-155-DS-DEV-037独立复核-测试质量.md（PM-799 派，2026-12-01 10:15）
本报告首次落盘：2026-12-01（mtime 晚于复核单 > 交付件 > 派单，R11 时序成立）
复核范围：复核单 §二 A（两 API 端点 + 负向 N1-N4 核心）+ B（UI/报告/通知）+ C（边界守卫）+ E（登记项）
```

---

## 〇、结论摘要（先行）

**总评：PASS（放行，附登记项，无阻断）。** DS-DEV-037 定时任务监控出口独立复核：**负向用例 N1-N4 全过（含自构真 N3/N4，交付自证未打动的分支我方独立打动验证）+ 正向聚合 A1/A2 过 + B 段 UI/报告/通知过 + C 段边界守卫过**。**缺数据一律 null+reason、不返回 0；报告缺日标 no_data 不 0 填充变绿——核心判据全部成立。红线触碰 0 条。**

| 段 | 项 | 结果 |
|---|---|---|
| A | 两 API 端点 + 负向 N1-N4（核心） | **全过**（14/14 独立实测） |
| B | UI 面板 + 报告生成器 + NOTIFY | **全过**（NOTIFY 未配置属如实登记） |
| C | 边界守卫 | **全过** |
| E | 登记项（不阻断） | 7 项，见 §五 |

---

## 一、A 三机械（R11）

1. **mtime 时序**：本报告（2026-12-01）> 复核单（12-01 10:15）> 交付件（12-01 09:44）> 派单（11-30 16:04）。粗评无独立文件，以台账 PM-799 回合（01-任务变更流水 L69）+ 索引 #495 行为准，先于复核单。
2. **首屏署名**：「产出会话：测试/质量（独立会话，首次）」+ 复核对象 DS-DEV-037 + 对应复核单 DS-QA-155；仅由测试/质量会话产出。
3. **可复跑证据**：`data/dsqa155/`（test_endpoints.py 全文 + endpoint_results.json 14 条实测 + evidence.txt 命令清单 + report_test/ 报告隔离样例）。FastAPI TestClient 进程内实测，全程零写 PROD、零改码、未 `git add`。

---

## 二、A 段：两 API 端点 + 负向用例 N1-N4（**核心，独立实测 14/14 全过**）

> 不接受「字段齐全/退出码 0」正向证据。全部用 TestClient 进程内打真端点（`web/server.py`），并**自构日志文件**打动交付自证从未触达的分支。

### 负向用例（核心判据）

| # | 场景 | 独立实测 | 判定 |
|---|---|---|---|
| **N1** | `?date=2020-01-01`、`2026-01-01`（无 jsonl）→ tasks | http=200，`checkers=null` + reason「该日无监控记录」；**非 0、非空对象冒充** | ✅ |
| **N2** | 同上 → data-freshness | http=200，`items=null` + reason | ✅ |
| **R2**(派单) | 日志文件损坏（半截 json 行）/ 目录不存在 | 两端点均 http=200 + null + reason，**不抛 500、不返回半截数据** | ✅ |
| **N3** | **有效日但无 freshness 记录（自构真分支）** | 造 2026-10-01 jsonl 只含 disk/memory/heartbeat 三 checker → `items=null` + reason「该日无数据新鲜度记录」；同日 tasks 返回 8 checkers 作对照，**证明走的是 L967-973 freshness 专属分支而非 N1 同分支** | ✅ |
| **N4** | 某 checker 当日无记录 | 自构 3-checker 日志 → 5 个缺行 checker 全部 `passed_count=null/failed_count=null/latest_status=null` + reason「该日无该检查器记录」；再自构单 checker（仅 l2）→ 7 缺全 null、l2 passed=1 | ✅ |

### 正向聚合（对照）

- **R-A-1** `/api/monitor/tasks` 今日：8 checker 齐全，七字段（passed_count/failed_count/latest_status/latest_message/latest_timestamp/level_dist/task_name）全在，record_count=3169。✅
- **R-A-2** `/api/monitor/data-freshness` 今日：5 items，stock_daily=(passed=True, info, latest=2026-11-30, workday_lag=1)。✅
- **critical 透传对照**：`?date=2026-11-29` rt:query=(critical, False, 实时库心跳查询异常: database is locked)；`?date=2026-11-30` stock_disclosure_schedule=(critical, False)。红不吞。✅
- **复核单 A2 预期核清**：「今日 rt:trade_date 应 critical」系基于早间快照——12-01 09:26 确有 2 条 critical（交易时段无当日数据），09:31 起心跳恢复 info；端点按「取最新一条」聚合返回 info，**口径忠实于数据，非缺陷**。

**交付 N3 自证无效（代码无恙，取证瑕疵）**：交付 `neg_n3_freshness_nochecker.json` 用 11-25——该日**无 jsonl**，实际返回 reason「该日无监控记录」，与 N1 同分支（L959-966），从未打动 L967-973。我方自构真 N3 重验，代码分支正确。登记 §五-1。

---

## 三、B 段：UI 面板 + 报告 + 通知（全过）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| R-B-1 | UI 两块红黄绿 Card + 最近刷新时间 | `DataView.tsx` L156-292：「定时任务运行状态」+「数据到位新鲜度」两 Card，extra 显示 latest_timestamp；null→`<Empty reason>`、计数 null→「—」、latest_status null→红「无数据」（**不 0 填充**）；`web/src/api.ts` 类型+方法在位。`npm run build`：3568 modules，exit=0 | ✅ |
| R-B-2 | 报告生成器 10 日红黄绿，缺日禁 0 填充变绿 | 独立跑 `monitor_report.py --days 10 --out-dir data/dsqa155/report_test`：10 交易日 = 2 critical（11-30/11-27）+ **8 no_data**（绿 0/黄 0/红 2）；缺日 level=`no_data`、md 标「_该日无数据_」、summary green_days=0——**未用 0 填充变绿**。PROD 读取走 `mode=ro + query_only=1`（L42-43） | ✅ |
| R-B-3 | NOTIFY_CMD 配置状态如实 | `env | grep NOTIFY` → **NOTIFY_CMD unset**，与交付「未配置仅落文件」一致（如实登记，不阻断）；`monitor_tasks.py` 既有 `_send_notification`(L1203) + `should_alert` 去重(L1037/1133) 存在且按交付口径复用 | ✅ |

---

## 四、C 段：边界守卫（全过）

| # | 判据 | 实测 | 判定 |
|---|---|---|---|
| R-C-1 | 零写 PROD + 时窗自洽 | 交付时窗 evidence before=after=`7cc9f484…`（18:09）；当前 `1c2602dd…`，db mtime=**11-30 20:35:43** = dsde155 20:00 正常写 11-30 日线（PM-798 已查明），18:09 取证 < 20:35 变更，**时窗自洽**；改动清单 8 文件无任何 PROD 写入路径（server.py 只读 `mode=ro`，monitor_report.py 只读） | ✅ |
| R-C-2 | 原型 sha256 不变 | `b1988677c15c4df2a0fbfb3d69d1d5ec64333d1647a5ddb83e6f7cf73d51675b`（与冻结基准逐位一致） | ✅ |
| R-C-3 | monitor_tasks.py 采集逻辑未改 | `git status --porcelain scripts/monitor_tasks.py` 零命中 | ✅ |
| R-C-4 | 不判 gate/OOS/admission | 本单为只读出口（jsonl + mode=ro），无 gate/OOS 触点；交付件缺显式边界声明段，登记 §五-3 | ✅ |

**红线触碰 0 条。**

---

## 五、E 段：登记项（不阻断，交 PM 结案评审）

1. **交付 N3 自证无效**：`neg_n3_freshness_nochecker.json` 用无 jsonl 的 11-25，走 N1 同分支，未打动 L967-973——代码分支本身正确（我方自构真 N3 验证通过），属交付取证瑕疵，不影响放行。
2. **交付件头 索引号笔误**：写「#488」，派单/索引/台账一致为 **#495**。
3. **交付件缺显式「不判 gate/OOS/admission」边界声明段**（派单 §七有要求；实际行为零越权）。
4. `web/server.py` L991-992 三元表达式两分支同值（no-op），无功能影响。
5. R2 损坏文件场景 reason 文案沿用「该日无监控记录」，未区分「文件损坏」（满足 null+reason+非 500，措辞可精）。
6. NOTIFY_CMD 未配置仅落文件、GUI 截图缺——粗评 PM-799 已登记，延续。
7. `web/server.py` git 状态为 MM（staged+unstaged 并存），提交归 PM 结案统一处理。

---

## 六、边界声明

- 只读：PROD `mode=ro`；零写 `data/fusiontrader.db`；测试经 TestClient 进程内 + 自构临时目录（tempfile），未污染 `data/monitor/logs/` 与 `data/monitor/report/` 交付样例；报告隔离样例落 `data/dsqa155/report_test/`
- 未改：`web/server.py`、`web/src/*`、`scripts/dsdev037/monitor_report.py`、`scripts/monitor_tasks.py`、原型 HTML、交付件、复核单；未 `git add`
- 未判 gate/OOS/admission；R3/R6 未消耗
- 临时取证 `data/dsqa155/`（出仓即清，不入 git）；本报告不覆盖任何他人结论原文

---

## 七、结论：**PASS（放行）**

DS-DEV-037 定时任务监控出口独立复核：**负向用例 N1-N4 全过（缺数据 null 不 0，含自构真 N3/N4 分支打动验证）、正向两 API 聚合字段齐、UI 两块红黄绿 Card 在位且 null 语义正确、报告缺日 no_data 不 0 填充变绿、NOTIFY 状态如实、零写 PROD、原型不变、monitor_tasks.py 未动**。**红线 0，无阻断缺陷**。7 项登记（§五）均为取证/文案级，交 PM 结案评审。建议 PM 结案评审放行。

*测试/质量 · 2026-12-01 · DS-QA-155 · DS-DEV-037 · **PASS（放行）** · 红线 0 · N1-N4 全过（自构真 N3/N4）· A/B/C 全过 · 零写库零改码 · R11*
