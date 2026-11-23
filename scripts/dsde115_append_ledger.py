# -*- coding: utf-8 -*-
"""DS-DE-115 台账 DE-133 追加（幂等防重 + LF 保真）。"""
import io

entry = """
## 回合 DE-133 · DS-DE-115 DS-DE-108 第2项 B 侧逐票因子落库表补建（方案①·数据工程·独立执行会话，2026-11-20 16:5x~17:3x）

> 承接 PM 派单 DS-DE-115（落实架构 `DS-AR-050` 并案项：de038 第2项 B 侧无对拍源、永远 NOT_RUN）。任务性质：实施单（建表+B侧落库作业+de038 第2项改造），**不判 gate、不触 OOS、不升 admission、≠R5 闭环**（仍需 11-21 T+1 入库+补跑四项实测+R11+PM 粗评）。台账取号 **DE-133**（数据工程段前最大 DE-132，落盘前 `grep -c '^## 回合 DE-133'`=0 自证，只增不复用）。交付 `流转/交付-DS-DE-115-DA-CMN-02对账B侧因子落库表补建-数据工程.md`；证据 `data/dsde115/`；脚本 `scripts/dsde115_create_factors_table.py` / `dsde115_post_close_factors.py` / `dsde115_test_compare.py` / `dsde115_dryrun_parity.py` / `de038_parity_check.py`（第2项改造）。

### 一、§四安全阀 5 项自检（先做后动，全绿才建表）
`data/dsde115/precheck.json`：①落点=**store_sys_realtime.db**（A 侧同库；生产库连 DDL 都不发生，mtime 14:17:57 全程未变＝最强零写证据）②B 侧写入源=自建盘后作业复用 `src.indicators.compute_all` 唯一入口（R4），~40s/日；**⚠️如实标记：stock_daily 近 10 交易日 adj_factor 100% NULL**（同卡 de038 第3项，归 DS-DE-117/回填链，上报）③成本：全历史回填估 8.7h/400~900MB→**不回填**（派单禁+对账只需 30 日窗）；增量 2.2MB/日 ④**R4 同源关键实核**：23 键 identical + 数值口径锁定 **raw 未复权**（A 侧 11-20 三票 factor_json 用 raw 路径重算 rel=0.0 逐值吻合；敏感度地图证 hfq 误用致 macd_dea 37.6% 偏差=DS-DE-112 同型假 MISMATCH 坑，已绕开；表内 price_caliber='raw' 列固化防漂移）⑤写入时机=11-21 盘后链（DS-DE-117 入库→因子作业→de038 15:30~16:30 补跑）。

### 二、实施
①建表 `post_close_daily_factors`（主键(code,trade_date) UPSERT/30 日保留对称 A 侧；source_tag=post_close_pipeline_raw 如实；建表时零数据行）：实时库 md5 `ce4bdd1d…`→`c3f65428…`、schema md5 `a5cf9da2…`。②B 侧作业实跑 11-19：**2728/2731 写入、3 只当日无行如实跳过、0 错误、39.5s**；防造数硬闸（目标日>生产库最新日→exit 2 拒写禁顶替）。③de038 第2项：无条件 NOT_RUN 死代码删除→真实对拍，对拍核心提取模块级 `compare_factor_maps()`；**阈值 0.001 硬编码**（indicator_rel_parity，比 AR-049 契约 0.005 取严不放宽，差异上报）；B 侧无行→NOT_RUN 不补默认。留痕：备份 md5 `4700a9a7…`→改后 `bc6a564f…`、diff 179 行全为第2项。

### 三、验证
单测 12 用例 ALL PASS（首抓 pair_pass 漏计真 bug 已修）；dry-run 40 票 920 对全一致=**PASS 路径通**、注入 3×1% 扰动精确抓出=**MISMATCH 路径通**（`data/dsde115/dryrun_parity_output.log`）；改造后 de038 实跑报告正常产出（第2项=NOT_RUN 属诚实：A 侧仅 11-20、B 侧生产库最新 11-19，**跨源绝不用旧日顶替**；1~4 项其余维持既有 EXPECTED_GAP 非本单范围）。

### 四、零越权与上报
生产库 mode=ro 零写（mtime 不变自证）；`src/` 零改动（只读 compute_all）；未改 `data/dsde108/` 与 de038 历史报告（R7）；未判 gate（0/23）、未触 OOS、未升 admission、未起子代理、未写复核报告（R11）、未改索引主表状态行；全文无「双源交叉验证通过」、无 random/simulate 造数。上报：①adj_factor 近 10 日全 NULL ②阈值取严 vs 契约差异 ③表字段契约待 PM 转架构确认（派单 §3.1）。后续=11-21 盘后链补跑 + QA 独立复核（PM 分配新号）。

**依据**：`派单-DS-DE-115`；`裁定-DS-AR-050` §一并案/§三；台账 PM-397/398/399/401；`01-红线与约束.md` R1/R4/R5/R7/R11；`data/dsde115/` 全量证据。
"""

path = "虚拟团队/05-台账.md"
with io.open(path, "r", encoding="utf-8", newline="") as f:
    data = f.read()

if "## 回合 DE-133" in data:
    print("ALREADY_PRESENT abort")
    raise SystemExit(1)

add = entry.replace("\r\n", "\n")
with io.open(path, "a", encoding="utf-8", newline="") as f:
    f.write(add)

print("APPENDED bytes_added=", len(add.encode("utf-8")))
