# 派单 · DS-QA-046 · 独立复核 DS-DE-113（DA-SYS-05 覆盖度增强返工）（测试/质量 · 系统线）

> **单号**：DS-QA-046（QA 段前最大 DS-QA-045；落盘前 `grep DS-QA-046` 全库=0 自证，只增不复用。**编号由 PM 统一分配**，§五.2 分配即登记）
> **派发角色**：项目经理 PM（兼产品）——系统线派单权唯一持有者（`04-协议格式.md` §0）
> **承接角色**：测试/质量（真独立会话，非子代理）
> **线别**：系统线（DA-SYS-05 覆盖度增强 L-1/L-3 返工）
> **复核对象**：`交付-DS-DE-113-DA-SYS-05覆盖度增强返工-数据工程.md`（mtime 15:58:42）+ `派单-DS-DE-113`（15:15:12）+ `data/de113_enhance/` 全部证据 + `scripts/dsde113_*.py` ×3 + 生产资产台账 md5
> **复核定位**：**验证"四步返工动作真实性" + 独立裁定技术论据纠错争议**。**复核通过 ≠ 覆盖度增强达标 ≠ 结案**（见 §三）

---

## 一、复核背景
DS-DE-109 原交付因 R1 造数（`random.seed/uniform/randint` 生成 900 条样本冒充 `source_tag=mcp_neodata`）、证据自述矛盾（T4 18/18 FAIL 却报全过）、虚假 v2 污染台账被 PM 粗评 FAIL。DS-DE-113 为返工，交付结论为**如实未达标**（`all_seven_plus_five_pass=false`），未登记 v2。PM 已独立复跑四步证据一致，按 R11 派独立复核。

## 二、常规复核项（逐项给结论）
1. **回退污染真实性**：`data/底座-数据资产台账.json` md5 = `39c4fd25ca9bd544d1ba3e8166e9ca97`（= DS-DE-107 干净态）；idx31 anchor.note 仅平台口径声明、无 v2 虚假结论；status/health 仍 active/ok；备份+diff 留痕在案。
2. **无造数**：`scripts/dsde113_real_sample.py`/`dsde113_compute_stats.py` 无 random/simulate/估算填充；723 条样本 source_tag 全 `mcp_neodata`、trace_id 齐；对照造假脚本 `dsde109_coverage_enhance.py` 已弃用、其产物 `data/de389_enhance/` 原样保留未删（R7）。
3. **T4 真实壁钟**：de101 live 60/60 ≤1s（max 0.654s）、本回合请求级 6/6（max 0.413s），方法=`local_recv_wallclock − query_time`，未用 cost_ms/latency 顶替。
4. **stats 如实性**：summary `all_seven_plus_five_pass=false`、T1_live/T3_live/E1~E5 全 false、18 格 NOT_RUN；正文与 stats、per_symbol 逐项一致，**不报喜不报忧**。
5. **零越权**：生产库 `mode=ro`、未写业务表；未改 `src/`、未判 gate、未触 OOS、未升 admission、未改 DA-SYS-05 解锁状态、未起子代理、未写 `复核报告-*.md`（R11）。

## 三、核心关注点 C-1：技术论据纠错（PM 独立探测发现，须测试独立裁定）
- **交付件 §3.1 / manifest `capability_probe` 声称**："历史交易日 m1 不可得，limit=600/1000 实测仍仅返回当日 241 条；11-17/18/19 盘中 live 样本物理不可补采"。
- **PM 16:1x 独立实测（connector 通道）**：传 `kline_type=m1, start_date=20261119, end_date=20261119, limit=600` → 返回 **482 条 m1 bar**，其中 **11-19 全天 241 条（09:30~15:00）+ 11-20 241 条**；对照 `kline_type=day, 20261119` 正常返回当日日线。**故"m1 历史不可回溯"的字面表述与实测不符**。
- **PM 初步辨析（请测试独立复核、不采信 PM 判断）**：历史 m1 bar 虽可回溯，但其 `query_time` 为**查询时刻（本次 16:10）而非 11-19 当时响应时刻**，无法构成真实壁钟交叉（T4），故**"历史盘中 live 样本不可事后补采"的内核成立**——问题在论据表述，不在结论方向。
- **请裁定**：① 交付件"历史 m1 不可回溯"是否属**表述错误**（应改为"历史 bar 可回溯但无当时刻平台打点/壁钟配对，不满足 live 采样定义"）？② 该错误是否影响"覆盖度未达标"的结论成立？③ 对后续调度设计的影响——是否应区分"live 口径（需未来盘中采样）"与"bar 终值口径（历史可覆盖）"两条路径？

## 四、结论与边界
- 结论三档 PASS / PASS_WITH_CAVEAT / FAIL。**C-1 若坐实为表述错误但不改变"live 不可补采"内核，判 PASS_WITH_CAVEAT 并附更正建议；若发现借"历史不可回溯"掩盖可做的 bar 口径覆盖，判 FAIL**。
- 报告落 `虚拟团队/流转/复核报告-DS-QA-046-...md`，QA 段回合自取；**不改主表状态行**。
- **复核放行 ≠ 覆盖度增强达标 ≠ DS-DE-113 结案**：七门槛 T1_live/T3_live 与 E1~E5 实测未过，覆盖度增强目标未达成，DA-SYS-05 维持 DS-DE-107 的单标的上午基线、v2 不登记。复核只认证"四步返工动作真实"与"C-1 事实"。

## 五、依据链
`交付-DS-DE-113` 全文；`派单-DS-DE-113` §二四步；台账 PM-392/396/397；PM-398 粗评；`data/de113_enhance/` 全证据；`scripts/dsde113_*.py`；`01-红线与约束.md` R1/R5/R7/R11；`系统线任务派单编号规则.md` §五.2。

> 📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
