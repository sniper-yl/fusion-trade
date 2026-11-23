# 派单 · DS-DE-138 · L3 五档接入主作业 + 交易时段首跑复验 · 数据工程

> **单号**：DS-DE-138（系统线·数据工程段，前最大 137）
> **任务性质**：集成单——把 DS-DE-136 五档代码接入主作业 + 交易时段首跑复验（落实 QA-069 §独立意见.3 建议）
> **承接角色**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
> **派发回合**：PM-470（台账）
> **前置自证**：DE 段前最大 DS-DE-137 → 138，全库 grep=0 无占用，`pre_dispatch_check.sh` EXIT=0
> **业界参考 + 本项目处置**：【适配】。业界五档盘口实时刷新为标配，本项目适配到 `r5_realtime_snapshot.py` 主作业（15:00-15:30 调度）。**非自创**。
> **依据**：DS-DE-136 交付件（§十.4 遗留"采集未接入主作业"）+ QA-069 §独立意见.3（"交易时段 sanity 在线拦截复验"建议）+ PM-469 W-1 方案 A（腾讯侧补 volume_unit）+ `裁定-DS-AR-059 追加项B` + R1/R4/R5/R7/R11

---

## 一、任务背景

DS-DE-136 已交付五档代码（`quote.py` 扩展 + `fivelevel.py` 三源采集 + `fivelevel_store.py` 独立表存储 + 单测/dry-run），但**采集模块独立、未接入 `r5_realtime_snapshot.py` 主作业**（该作业用 neodata、被 DS-DE-108 在途单依赖，DS-DE-136 未改动以规避 R7 风险）。

**QA-069 复核结论**：盘后 dry-run 证明"解析/映射/存储/断言链路在真实响应下可跑通"，但**不证明"盘中实时刷新可用"**（三源返回 11-20 收盘快照）。本单负责接入主作业 + 交易时段首跑复验。

---

## 二、任务块

### 块 A：五档采集接入主作业（必做）

**文件**：`scripts/r5_realtime_snapshot.py`

**动作**：
1. 导入 `src.data.realtime.fivelevel.fetch_five_level`、`check_five_level_sanity`
2. 在主作业主循环（15:00-15:30 调度）内，每票调用 `fetch_five_level(code)`，返回 `FiveLevelResult`
3. 调用 `check_five_level_sanity`，`sanity_pass=True` → 调用 `upsert_five_level` 写实时库 `realtime_five_level_snapshot` 表
4. **sanity 违规行不写库**（R1/N-5），降级事件落 agent 侧日志（B62-02，不上用户页面）
5. **不改现有 L1/L3 写入逻辑**（R7 只增不改，五档为纯新增写入）

**硬边界**：
- **零写生产业务库**（`fusiontrader.db` 全程 mode=ro，核心表禁止被实时数据污染，AD-023/R1）
- **仅写实时库独立表** `realtime_five_level_snapshot`（DS-DE-136 已建，非新建）
- **不碰 `src/indicators/`**（R4 单点，本单只扩数据采集，不动指标计算）
- **R5 单源不冒充双源**：每行 vendor+source 标记，禁写"双源交叉验证通过"（PM-088）
- **R7 只增不改**：不改现有写入逻辑、不删接口位、不改 AR-005/AR-034/AR-037/AR-059 既有裁定原文

### 块 B：交易时段首跑（必做，核心验收项）

**执行时间**：**下一个交易日（周一 2026-11-23）交易时段内触发一次**（建议 10:00 或 14:00，避开 9:30 开盘拥堵）

**动作**：
1. 交易时段内手动触发主作业（或等计划任务自动跑）
2. 至少采集 **≥3 票**（建议 600000/000001/600519，与 DS-DE-136 dry-run 同票便于对比）
3. 验证 **盘中实时刷新**：
   - timestamp 为**盘中时间**（非收盘 16:14/153002）
   - 价格与盘后快照**不同**（如开盘后价格变动，证明是实时刷新而非缓存快照）
4. 验证 **sanity 在线拦截**：
   - 正常行情：`sanity_pass=True` → 写库
   - **构造错序场景**（如临时篡改 fixture 或 monkey-patch 返回值）：`sanity_pass=False` → **不写库**、降级事件落日志
5. 验证 **三源优先级**：腾讯 → 新浪 → 通达信，主源可用时用主源、主源失败切下一源
6. **留痕**：`data/dsde138/` 落盘首跑证据（timestamp、sanity 结果、三源对拍、写入行数）

### 块 C：W-1 补 volume_unit 标注（配合，落实 PM-469 方案 A）

**文件**：`scripts/dsde136_dryrun.py`（补腾讯侧 volume_unit）+ `data/dsde136/dryrun_evidence.json`（R7 追加腾讯侧 3 行 volume_unit=hand）

**动作**：
1. `dsde136_dryrun.py` 腾讯侧 result 对象补 `volume_unit="hand"` 字段（与 sina/tdx 对齐）
2. `dryrun_evidence.json` 腾讯侧 3 行 R7 追加 `volume_unit="hand"`（原数值一字未改）
3. **不删原值、不编造**（R1）

### 块 D：单测 + 验证（必做）

**动作**：
1. **单测**：`tests/test_five_level_integration.py` 新增 ≥4 用例——主作业集成调用、sanity 违规不写库、盘中时间戳校验、三源降级切换
2. **首跑证据**：`data/dsde138/` 落盘 ≥3 票盘中实时五档（含 timestamp/sanity/写入行数/三源对拍）
3. **生产库 md5 前后一致**（零写核心表机械验证）

---

## 三、硬边界

- **零写生产业务库**（`fusiontrader.db` 核心表禁止被实时数据污染，AD-023/R1）
- **不造数（R1）**：缺档填 0、sanity 违规不写库、交易时段外返回 `ok=False`
- **不改指标计算（R4）**：未碰 `src/indicators/`
- **R5 单源不冒充双源**：每行 vendor+source 标记，禁写"双源交叉验证通过"（PM-088）
- **R7 只增不改**：接入主作业为纯新增、不改现有 L1/L3 写入逻辑、不删接口位
- **N-5 降级显式告知**：sanity 违规/缺档/全源失败均显式事件落 agent 侧日志（**不上用户页面**，B62-02）
- **限速合规**：单 IP 并发 ≤5、QPS ≤10，实测单次批量各一请求
- **不判 gate（0/23）**、不触 OOS、不升 admission、不起子代理、不改索引主表（DEV 段自取台账回合，索引主表状态归 PM 回写）
- **本单 ≠ Level-2 十档/逐笔 ≠ L4 资金流（#354 已结案）≠ L2 分时（#353 在途）≠ 实时通道完整运行**

---

## 四、交付物与落点

1. `scripts/r5_realtime_snapshot.py`：五档采集接入主作业（块 A）
2. `scripts/dsde136_dryrun.py` + `data/dsde136/dryrun_evidence.json`：W-1 补腾讯侧 volume_unit（块 C）
3. `tests/test_five_level_integration.py`：单测 ≥4 用例全 PASS（块 D）
4. `data/dsde138/`：交易时段首跑证据（≥3 票盘中实时五档 + sanity 结果 + 三源对拍 + 生产库 md5 前后一致）
5. `虚拟团队/流转/交付-DS-DE-138-L3五档接入主作业-数据工程.md`
6. 台账 DE 段自取回合号（前最大 DE-165 → 166）

---

## 五、验收口径（PM 粗评）

- **代码可运行**：`fetch_five_level` 可导入、主作业可调用
- **交易时段首跑成功**：≥3 票盘中实时五档（timestamp 为盘中时间、非收盘快照）
- **sanity 在线拦截验证**：正常行情写库、构造错序场景不写库、降级事件落日志
- **三源优先级**：主源可用时用主源、主源失败切下一源
- **单测全 PASS**：≥4 用例
- **生产库 md5 前后一致**：零写核心表
- **硬边界合规**：零写生产核心表、不造数、不判 gate、限速合规

---

**依据**：
- DS-DE-136 交付件 §十.4（"采集未接入主作业"遗留）
- QA-069 §独立意见.3（"交易时段 sanity 在线拦截复验"建议）
- PM-469 W-1 方案 A（腾讯侧补 volume_unit）
- `裁定-DS-AR-059 追加项B`（三源五档核实）
- `裁定-DS-AR-005 §1.2`（L3=五档 TR-001，本单补齐实现）
- `裁定-DS-AR-037`（腾讯字段 f19~f28）
- `01-红线与约束.md` R1/R4/R5/R7/R11

---

> 📌 提示词见 PM 会话正文，本文件只留占位注记；承接角色按会话正文提示词执行。
