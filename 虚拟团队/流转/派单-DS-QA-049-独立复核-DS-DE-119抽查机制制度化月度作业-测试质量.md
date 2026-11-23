# 派单 · DS-QA-049 · 独立复核 DS-DE-119（抽查机制制度化月度自动告警作业落地）（测试/质量 · 系统线）

> **单号**：DS-QA-049（QA 段前最大 DS-QA-048；落盘前 `grep DS-QA-049` 全库=0 自证，只增不复用。**编号由 PM 统一分配**，§五.2 分配即登记）
> **派发角色**：项目经理 PM（兼产品）——系统线派单权唯一持有者
> **承接角色**：测试/质量（真独立会话，非子代理，非编排子代理）
> **线别**：系统线（DA-CMN-02 复权因子 / DA-CMN-06 流通市值 月度外部抽查自动化）
> **复核对象**：`交付-DS-DE-119-抽查机制制度化月度自动告警作业落地-数据工程.md`（mtime 2026-11-21 19:45:45）+ `派单-DS-DE-119`（11-20 17:47:47）+ `data/dsde119/` 全证据 + `scripts/dsde119_monthly_spotcheck.py` + Windows 计划任务实况
> **复核定位**：**验证"月度自动作业建成 + V1~V8 + 自动跑=手动跑"真实性**，R11 独立复核。**复核放行 ≠ 抽查达标 ≠ 改 admission**（见 §四）

---

## 一、复核背景
守门人 SL-214 需求规格要求把复权因子（DA-CMN-02）、流通市值（DA-CMN-06）月度外部抽查从手动升级为自动作业；架构 `裁定-SL-AR-021`（AR-052）定"全量双源对拍降级为抽样校验+WorkBuddy"。PM 派 DS-DE-119 落地（复用 DA-STR-21 调度模式、独立成作业、不并入在途 DS-DE-118）。交付件称 V1~V8 全满足、V8 独立进程实跑=手动跑、计划任务 `FusionTrader-DSDE119-Spotcheck` 已注册。PM 已独立复跑，按 R11 派复核。

## 二、前置状态核实表（派单规范强制）

| 核查项 | 核查结果 | 核查人/时间 |
|---|---|---|
| 白名单检查 | 非白名单任务 | PM 19:5x |
| 读索引实行 | 复核对象 DS-DE-119 在索引 #312，PM 本次从"已派单·在途"改为"已交付·粗评 PASS_WITH_CAVEAT·待 R11" | PM 19:5x |
| 读台账最新回合 | DS-DE-119 交付回合 DE-137（2026-11-21），交付件 mtime 19:45:45 | PM 19:5x |
| 读交付件 mtime | 2026-11-21 19:45:45 > 派单 2026-11-20 17:47:47，正序成立 | PM 19:5x |
| hm_map 专项核查 | 不涉及 | PM 19:5x |
| 三源一致性 | 索引 = 台账 DE-137 = 交付件 mtime，一致 | PM 19:5x |
| 派单前置脚本 | `pre_dispatch_check.sh DS-DE-119` 返回"允许生成派单" | PM 19:54 |

## 三、常规复核项（逐项给结论）
1. **开工前置自检（关键·DS-DE-116 教训）**：`data/dsde119/precheck.json` 5 项 GREEN；抽查源 NeoData 凭证持久化（复用 `config/neodata_connector.json`, .gitignore 保护）+ **独立进程无 `CODEBUDDY_MCP_CONFIG`** jsonrpc 直连可达（`http=200`、返回 600519.SH circulating_shares、`query_time` 秒级）；`precheck_probe.json` 佐证。请测试独立复跑此独立进程可达性。
2. **R1~R6 实现**：单作业 `scripts/dsde119_monthly_spotcheck.py` 编排两抽查（复权 local_tdx vs sina hfq-factor 沿用 slde115；流通东财 daily_market_cap vs **NeoData MCP market_cap**，SL-214 R1 改源替代腾讯）；月度触发 + 脚本内月度门槛 `last_run_month.txt`；run_/audit_/error_ JSON 留痕；AUDIT>0 自动告警；0.1% 阈值硬编码；禁造数；**禁写"双源交叉验证通过"（PM-088）**；mode=ro 只读。
3. **V8 一致性（核心主张·请独立复跑）**：交付件称手动基线 `run_20261121_193726` vs 独立进程 `run_20261121_194033` 逐字段一致。**PM 实测**：核心数据逐字段一致（summary 均 compared=10/audit=2/not_run=0/errors=0），差异仅 `as_of`（19:37:26 vs 19:40:33）、`trigger_mode`（manual vs scheduled）两处元数据字段——与交付件所述"唯一差异 ext_query_time"措辞略有出入（实际差异字段为 as_of + trigger_mode），请测试裁定此差异是否属预期元数据、不影响数据值一致性结论。
4. **首次 run errors=12 说明**：`run_20261121_193614`（首跑）per_code 中 12 票 `adjust.status=ERROR, reason="No module named 'akshare'"`——系 PATH 裸 python（3.13）缺 akshare 的首跑踩坑，后续改项目解释器 `pythoncore-3.14-64` 重跑干净（run_193726 起 errors=0）。请核实交付件对此是否如实披露、最终基线是否确实干净。
5. **计划任务实况**：`Get-ScheduledTask -TaskName FusionTrader-DSDE119-Spotcheck`（PM 实测 State=Ready / LastTaskResult=0 / NextRun=2026-11-22 18:30:00）；日触发 18:30 + 脚本月度门槛（每月首交易日跑一次）；`Start-ScheduledTask` 实测生成 `run_20261121_194333.json`（trigger_mode=scheduled）；月度门槛生效（标记存在 exit 0 跳过）；配置导出 `task_export_FusionTrader-DSDE119-Spotcheck.xml`。
6. **抽查结果如实性**：本轮 12 标的——复权 12/12 COMPARED；流通 10 COMPARED + 2 AUDIT（sh.688237 rel=0.31%、sz.002881 rel=17.97%，均为 SL-DE-116 已报告的限售扣除口径分歧，转人工复核）。交付件标"非达标判定"、未自行裁决 AUDIT。请核实如实性。
7. **零越权**：生产库 mode=ro、mtime 14:17:57 未变；未改 `src/`；未判 gate1（0/23）、未触 OOS；未起子代理；未写 `复核报告-*.md`（R11）；**未碰 admission**（DA-CMN-02/06 已 admitted，DE-134/135）；凭证不进 git/日志；未动在途 `data/dsde118/`（R7）。

## 四、结论与边界
- 结论三档 PASS / PASS_WITH_CAVEAT / FAIL，逐项给结论+依据。
- **两处 PM 已知关注点请测试独立裁定**：① V8 差异字段措辞（as_of + trigger_mode vs 交付件所述 ext_query_time）——是否影响一致性结论；② 首跑 errors=12（缺 akshare）披露充分性 + 最终基线干净性。
- 报告落 `虚拟团队/流转/复核报告-DS-QA-049-....md`，QA 段回合自取；**不改主表状态行**。
- **复核放行 ≠ 抽查达标 ≠ 改 admission**：2 项 AUDIT 属口径分歧待人工复核；DA-CMN-02/06 维持 admitted（DE-134/135，复签权归守门人）；抽查源/口径/处置调整归守门人；本复核只认证"作业建成 + V1~V8 + 自动=手动一致性真实"。

## 五、依据链
`交付-DS-DE-119` 全文；`派单-DS-DE-119`；需求规格 `SL-214`；`裁定-SL-AR-021`（AR-052）；`裁定-SL-212` §五.3；台账 PM-407/408 + DE-137；PM 本轮独立复跑（计划任务实况/V8 逐字段 diff/首跑 errors）；`data/dsde119/` 全证据；`scripts/dsde119_monthly_spotcheck.py`；`01-红线与约束.md` R1/R5/R7/R11；PM-088；`系统线任务派单编号规则.md` §五.2。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
