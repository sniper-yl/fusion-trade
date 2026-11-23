# 派单 · DS-DE-143 · 零写库自检测试白名单随 DS-DE-136 更新（清尾单）· 数据工程

- **单号**：DS-DE-143（系统线·数据工程段·遗留清尾）
- **索引号**：#371
- **任务性质**：遗留清尾单（W-1，非产品缺陷）
- **承接来源**：DS-QA-070 复核报告 C-5 + 交付-DS-DEV-012 §五.2 + 索引 #353 已知偏差 + PM-480 审核裁定
- **派发回合**：PM-480（台账）

---

## 一、背景（PM 已独立复跑定性，非交付方自述）

`tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules`（DS-DEV-008 的"realtime 目录零 SQL 写语句"自检测试）当前**稳定 FAILED**（PM 2026-11-23 10:2x 独立复跑确认）。

**根因（PM 实查，非产品缺陷）**：该测试断言 `src/data/realtime/` 目录下所有 .py 源码不含 `CREATE TABLE/INSERT INTO/...` 写语句。DS-DE-136 依裁定新增合规存储模块 `src/data/realtime/fivelevel_store.py`（含 `CREATE TABLE IF NOT EXISTS realtime_five_level_snapshot` + `INSERT INTO ... ON CONFLICT DO UPDATE`，L31/L75/L88），写的是**实时库独立表 `realtime_five_level_snapshot`**（非生产核心表，生产库 md5 `4c316448…` 全程未变）。**测试的"零写库"白名单口径未随这次合规新增更新，属测试口径过期，不是真缺陷**。

**为何必须清尾**：DS-DE-136 已结案（#356），QA-069 未登记此失败；DS-QA-070 与 DS-DEV-012 均登记"归 DS-DE-136 承接方另单处置"，但一直无人认领——是真尾巴。用户 11-23 明确要求"遗留问题需跟踪落地，不留尾巴"。

---

## 二、任务块

### 块 A：更新测试白名单口径（必做）
- 修改 `tests/test_ds_dev008_l2.py::test_no_db_write_in_realtime_modules`（R7——只调整白名单判定，不删测试的校验意图、不放宽对其他模块的约束）。
- 允许 `src/data/realtime/fivelevel_store.py` 作为**已批准的合规写库例外**：它对 `realtime_five_level_snapshot`（实时库独立表，DS-DE-136 裁定新建）的建表/写入不判违规。
- 白名单必须**精确到模块 + 目标表**，不得整体豁免 realtime 目录、不得豁免生产核心表写入。任何新增 `fusiontrader.db` 生产表写语句仍须 FAIL。
- 建议做法：显式列出允许的表名白名单（`realtime_five_level_snapshot` 等实时库独立表），对非白名单表的写语句保持断言。

### 块 B：回归验证 + 留痕（必做）
- 独立跑 `FT_TEST_DB=data/fusiontrader_slim.db C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe -m pytest tests/test_ds_dev008_l2.py::TestZeroBoundary::test_no_db_write_in_realtime_modules -v`，确认由 FAIL → PASS。
- 补一条**反向断言**留痕：确认测试仍能抓住"往生产表写"的违规（可构造临时字符串喂给正则，或说明白名单不覆盖生产表的机械依据），防止白名单放宽过头形成防回归空洞。
- 取证落 `data/dsde143/`：改前/改后测试输出、白名单代码 diff、生产库 md5 复算。

---

## 三、硬边界
- **零写生产业务库**（md5 `4c316448…` 锚点不变），改的是测试文件断言、不碰业务表。
- **R7 只增不改**：不删 `test_no_db_write_in_realtime_modules` 的校验意图、不放宽 wholesale 豁免；改测试须留 diff。
- **R1 不造数**、**R4 不碰 indicators**、**R5 单源标注**、N-5 降级不上用户页面（B62-02）、免费源原则。
- **不判 gate（0/23）、不触 OOS、不升 admission、不改 registry、不起子代理、不改索引主表**。
- **本单只是测试口径清尾，不改变任何产品行为**；不得借机修改 `fivelevel_store.py` 业务代码或其他测试。

---

## 四、交付物与落点
1. `tests/test_ds_dev008_l2.py` 白名单口径更新（块 A，含 diff 留痕）
2. `data/dsde143/`：改前/改后 pytest 输出 + 白名单 diff + 生产库 md5 复算 + 反向断言证据
3. `虚拟团队/流转/交付-DS-DE-143-零写库自检测试白名单随DSDE136更新清尾-数据工程.md`（首屏署名数据工程真独立会话）
4. 台账 DE 段自取回合号（前最大 DE-167 → 168，以实际为准），只追加变更记录、不改他人回合、不改索引主表

---

## 五、R11 与验收
- 本单涉及测试代码改动（非业务代码、非数据写入），交付后 **PM 粗评 + 机械复跑该单测 FAIL→PASS + md5 复算**；因是测试断言调整、无业务写入逻辑，不强制派测试会话独立复核（若交付另附可复跑验证脚本或有边界争议，再按 R11 派 QA）。PM 不代写任何复核报告。
- **验收判据**：该单测由 FAIL 变 PASS；白名单精确到模块+实时库独立表、生产表仍受约束；生产库 md5 未变；R7 保留校验意图。

---

**依据**：DS-QA-070 复核报告 §二 C-5 + §三 caveat + 结论、交付-DS-DEV-012 §五.2、索引 #353 已知偏差、DS-DE-136 交付件（fivelevel_store.py 合规新建）、01-红线与约束.md R1/R4/R5/R7、B62-02、用户 11-23"遗留不留尾巴"指令。
