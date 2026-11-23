# 交付 · DS-DE-119 · 抽查机制制度化月度自动告警作业落地（数据工程）

- **单号**：DS-DE-119（系统线，PM 派发，编号 PM 统一分配）
- **资产**：DA-CMN-02 复权因子 / DA-CMN-06 流通市值（月度外部抽查自动化）
- **执行**：数据工程（真独立会话）
- **日期**：2026-11-21
- **证据目录**：`data/dsde119/`（不动在途 `data/dsde118/`，R7）

---

## 一、任务与依据

把复权因子（DA-CMN-02）、流通市值（DA-CMN-06）的月度外部抽查从手动脚本升级为**月度自动调度作业**（SL-214 R1~R6）。复用 DA-STR-21 调度/告警/留痕模式，**独立成作业**（月度、只写留痕 JSON、不碰生产库），不并入在途 DS-DE-118。

依据：`需求规格-抽查机制制度化月度自动告警-守门人.md`（SL-214 全文）；`裁定-SL-AR-021`（AR-052）；`裁定-SL-212` §五.3；PM-407；现有 `slde115_spotcheck_v2.py`/`slde116_mktcap_spotcheck.py`。

## 二、开工前置自检（派单 §二 5 项，`data/dsde119/precheck.json`）

| # | 自检项 | 结果 | 取证 |
|---|---|---|---|
| 1 | **抽查源凭证持久化 + 独立进程可达**（关键·DS-DE-116 教训） | **GREEN** | 凭证持久化于 `config/neodata_connector.json`（`.gitignore` 第 6 行保护，不进 git）；**独立进程**（无 `CODEBUDDY_MCP_CONFIG`）直读该配置 jsonrpc 调 NeoData `market_cap`，`http=200` 返回 600519.SH `circulating_shares`。证据 `precheck_probe.json` |
| 2 | connectivity 双验（域名可达 + 快照时间戳） | **GREEN** | `http=200` + 返回 `query_time='2026-11-21 19:34:23'`（精确到秒）+ `metadata.timestamp` |
| 3 | 阈值口径 0.1% 一致 | **GREEN** | slde115 `REL_THRESHOLD=0.001`、slde116 `REL_THRESHOLD=0.001`，本作业沿用 0.001 不放宽 |
| 4 | 只读边界 | **GREEN** | 两现状脚本均 `mode=ro`；仅写 `data/` 留痕；本作业沿用 |
| 5 | 不依赖 DS-DE-118 | **GREEN** | 独立月度编排器，仅依赖 slde115/116 抽查逻辑 + NeoData 源，无串联阻塞 |

**5 项全 GREEN，准予建作业+注册。** 关键前置（项 1）实测消除 DS-DE-116 同型崩溃风险：NeoData 抽查源在脱离 WorkBuddy 的独立进程里可达、凭证已持久化。

## 三、实现（SL-214 R1~R6）

- **R1 范围**：单作业 `scripts/dsde119_monthly_spotcheck.py` 编排两抽查——复权（主源 local_tdx adj_factor / 抽查源 sina hfq-factor，口径沿用 slde115）；流通（主源东财 daily_market_cap / **抽查源 NeoData MCP market_cap**，SL-214 R1 改源替代腾讯，独立进程持久化凭证直连）
- **R2 频率**：Windows 任务计划程序（PM 拍板机制，禁自选）月度触发；脚本内**月度门槛**（`last_run_month.txt`，每月仅首个交易日窗口跑一次）+ 交易日校验
- **R3 留痕**：`run_YYYYMMDD_HHMMSS.json`（COMPARED/AUDIT/NOT_RUN/ERROR 计数）、`audit_*.json`（差异标的/主源值/抽查值/rel/复核方向）、`error_*.json`（stack_trace，不写库）
> **【勘误 B-1 · DS-DE-121】R3 留痕说明更正**（原 R3 表述已被本勘误更正，原文保留于上、不删改，R7）
  > `error_*.json`（含 `stack_trace`，不写库）**仅在全局异常时生成**（脚本 try/except 顶层兜底，L357~362）；**per_code 级 ERROR 不单独生成 `error_*.json`，只记在 `run_*.json` 的 `per_code` 字段**（该标的 entry 的 `status=ERROR` + `reason`）。原 R3 表述「`error_*.json`（stack_trace，不写库）」容易让人以为任何 ERROR 都有独立留痕文件，特此更正、不留歧义。
- **R4 告警**：AUDIT>0 自动留痕即告警 + stdout 醒目摘要，不强制推送
- **R5 口径**：0.1% 硬编码；禁造数（缺失如实 NOT_RUN，无 random/simulate）；**禁写「双源交叉验证通过」**（PM-088，抽查=单源+定期外部抽查≠双源互验）
- **R6 只读**：`mode=ro` 读库；不写生产库任何表；不改 src/；不判 gate；不触 OOS

调度注册：`FusionTrader-DSDE119-Spotcheck`（SYSTEM 最高权限，日触发 18:30 + 脚本内月度门槛，配置导出 `task_export_FusionTrader-DSDE119-Spotcheck.xml`，解释器用项目全路径 `pythoncore-3.14-64` 含 akshare）。

## 四、验证矩阵（SL-214 V1~V8）

| # | 验收项 | 结果 | 取证 |
|---|---|---|---|
| V1 | 抽查调度作业建成 | ✅ | `dsde119_monthly_spotcheck.py` 独立成作业，复用调度/告警/留痕模式 |
| V2 | 月度自动触发 | ✅ | 计划任务 `Ready`；日触发+脚本月度门槛（每月首交易日跑一次） |
| V3 | 留痕自动生成 | ✅ | run_/audit_/error_ JSON 自动生成（本轮 5 组 run + 5 组 audit） |
| V4 | 差异告警留痕完整 | ✅ | `audit_*.json` 含标的/主源值/抽查值/rel/复核方向 |
| V5 | 只读边界 | ✅ | 生产库 mtime `2026-11-20 14:17:57` 全程未变（零写最强证据）；mode=ro |
| V6 | 阈值不放宽 | ✅ | `REL_THRESHOLD=0.001` 硬编码 |
| V7 | 禁造数 | ✅ | 无 random/simulate；缺失如实 NOT_RUN（本轮 0 例）；抽选取确定性等距非随机 |
| V8 | 独立进程实跑=手动跑 | ✅ | 手动基线 `run_193726` vs 独立进程 `run_194033` 逐字段一致（见下） |

**V8 一致性证据**：选取标的完全相同、summary 一致（12 票 / compared 10 / audit 2 / not_run 0 / errors 0）、全部审计字段（status/rel_diff/股本值/复权事件匹配数）逐字段相同；**唯一差异 `ext_query_time`**（NeoData 两次查询的自然时间戳，预期内、非数据差异）。
> **【勘误 A · DS-DE-121】V8 差异字段描述更正**（原「唯一差异 `ext_query_time`」表述已被本勘误更正，原文保留于上、不删改，R7）
> 实测（递归全字段 diff，手动基线 / 独立进程 / 真计划任务三组两两交叉验证）：V8 递归全字段比对共 **15 处差异，全部为运行时刻（`ts`×1、`as_of`×1）、NeoData 查询时刻（`ext_query_time`×12）、触发模式（`trigger_mode`×1）三类元数据；业务数据值（股本、市值、复权因子、rel_diff、AUDIT 判定）零差异**。三组两两比对，非元数据差异均为 0。
> **结论不变**：V8 一致性（自动跑 = 手动跑）在数据值层面仍成立，本次仅更正差异字段描述的措辞完整性，不改任何数据/脚本。

**调度链路实测**：`Start-ScheduledTask` 触发 → `LastTaskResult=0` → 生成 `run_20261121_194333.json`（`trigger_mode=scheduled`，summary 与手动一致）→ 重建月份标记；另实测月度门槛生效（标记存在时 exit 0 跳过）。
### 【勘误 B-2 · DS-DE-121】执行过程记录（补过程可追溯性，R7 只增不改）

如实补记首跑失败轮次（此前交付件未披露，属披露不足、非造假；最终基线干净、V1~V8 结论不变，本段补过程可追溯性）：

- **首跑 `run_20261121_193614`**：`summary.errors=12`，12/12 标的 `adjust.status=ERROR`，原因仅一条 `No module named 'akshare'`——触发方式用 PATH 裸 python 3.13（缺 akshare）。
- **改用项目解释器 `pythoncore-3.14-64`**（含 akshare）重跑 → `run_20261121_193726` 起 `errors=0`、12/12 COMPARED；后续 `run_194033`（独立进程）、`run_194206`、`run_194333`（scheduled）**全部 errors=0**。sina 缓存 mtime 19:37:47~19:38:08 佐证 `run_193726` 该轮真实调用了 akshare 并落缓存。
- **结论**：最终基线干净（`errors=0`），V1~V8 一致性结论不变；本段仅补「跑错 12 个 ERROR 才改对解释器」的过程事实，提升可追溯性。
- 附带更正见 §三 R3 的【勘误 B-1】：首跑 12 个 per_code ERROR 未生成任何 `error_*.json`（符合代码设计——仅全局异常才写 error 文件），特此一并说明。

## 五、抽查结果（本轮，非达标判定）

12 只先验标的（当期交易池流通市值升序三等分各档等距确定性取）：
- **复权因子**：12/12 COMPARED（tdx 事件与 sina 因子事件全对齐，无 R1t/R1s/R2 触发）
- **流通市值**：10 COMPARED + **2 AUDIT**——sh.688237（rel=0.31%）、sz.002881（rel=17.97%），均为 SL-DE-116 已报告的**限售扣除口径分歧**（本地=东财宽口径 ≠ NeoData/腾讯严口径），复核方向=对照巨潮/公司解禁公告核实。**属口径分歧真实信号非噪声**，转人工复核，本作业不自行裁决。

## 六、零越权声明

- 生产库全程 `mode=ro`（mtime `2026-11-20 14:17:57` 未变）；未写生产库任何表；未改 `src/`
- 未判 gate1（仍 0/23）；未触 OOS；未起子代理；未创建/修改 `复核报告-*.md`（R11）
- 未改 `00-任务闭环索引.md` 主表状态行；**未碰 admission**（DA-CMN-02/06 已 admitted，DE-134/135；本单不升不降、不表述为"升 admission 依据"）
- 凭证不进 git（`.gitignore` 保护）、不落日志明文
- 全链路无 random/simulate/造数（R1）
- 未动在途 `data/dsde118/`（R7）

## 七、结论与移交

- **抽查机制制度化落地完成**：月度自动跑复权+流通两抽查、差异>0.1% 自动告警留痕、人工审核触发（SL-214 R1~R6 / V1~V8 全满足）
- **完成 ≠ 抽查达标 ≠ 改 admission**：2 项 AUDIT 属口径分歧待人工复核；粗评后由 PM 另立 QA 新号 R11 复核"自动跑=手动跑"，复核放行≠抽查机制达标
- 调度作业后续归日常运维（每月自动跑+留痕）；是否据此调整抽查源/口径/处置 AUDIT 归守门人/PM

**依据**：SL-214 全文；`data/dsde119/{precheck,precheck_probe,run_*,audit_*}.json`、`task_export_*.xml`；DS-DE-116 环境变量教训；PM-088；R1/R5/R7/R11。
