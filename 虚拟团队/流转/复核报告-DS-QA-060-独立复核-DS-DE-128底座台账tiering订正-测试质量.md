# 复核报告 · DS-QA-060 · 独立复核 DS-DE-128（底座台账 tiering/dual_source 订正 AR-054 Q1+Q2）· 测试/质量

> **总评（三档）：PASS**
> 复核放行 ≠ admission 复签 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission。

- **单号**：DS-QA-060（PM 统一分配；QA 段前最大 059→060、全库 grep=0 自证、`pre_dispatch_check.sh` EXIT=0）
- **派发角色**：项目经理 PM（兼产品）
- **承接角色**：测试 / 质量（真独立会话，非 PM/架构/数据工程自兼、非子代理、非代笔）
- **任务性质**：独立复核 R11——DS-DE-128 改写 `data/底座-数据资产台账.json` 四条目（DA-CMN-02/06/STR-18/DA-CMN-12），直接影响 admission 复签口径（DA-CMN-02/06 已 admitted），按 R11 铁律必须真独立会话复核，PM 粗评不替代
- **复核对象**：DS-DE-128（交付件 `交付-DS-DE-128-底座台账tiering与dual_source订正-AR054-Q1Q2-数据工程.md`，台账 DE-154，交付 mtime 2026-11-22 08:59:10）
- **粗评依据**：`粗评-DS-DE-128-PM.md`（PM-435 补落）
- **复核时点**：2026-11-22 10:5x~11:0x
- **取证目录**：`data/dsqa060/`（qa_verify.py + qa_evidence.json）
- **台账回合**：QA-063（前最大 QA-062，落盘前 `grep -c '^## 回合 QA-063'`=0 自证；注：任务号 DS-QA-060 与台账回合 QA-060（已被 DS-QA-058 复核占用）双轨并存，本会话顺延取 QA-063，如实注记）

---

## 〇、R11 三机械校验

| 校验 | 结果 |
|---|---|
| ① mtime 正序 | ✅ 派单 DS-DE-128（PM-431 11-22 08:0x）< 交付件 08:59:10 < PM-435 粗评 09:3x < 派单-DS-QA-060 09:2x < 本报告 11:0x |
| ② 首屏署名 | ✅ 本报告署测试/质量真独立会话；未起子代理、未代笔 |
| ③ 证据可复跑 | ✅ `verify_dsde128.py` + QA `qa_verify.py` 全程 mode=ro 可复跑 |

---

## 一、C-1（核心）块 A（Q1）：逐字订正无偏差 → **PASS**

对照 `裁定-DS-AR-054` §二 Q1 逐字目标文本表，逐字段逐字比对当前 `data/底座-数据资产台账.json` 四条目：

| data_id | 字段 | 裁定目标文本 | QA 实测当前值 | 判定 |
|---|---|---|---|---|
| DA-CMN-02 | tiering | `P1自建管道为主源+入库前A类独立互验(真正独立外部源:交易所官网/CNINFO原文/付费独立源)+事后P2/P3抽查(iFinD/NeoData/通达信MCP)` | 一致 | ✅ |
| DA-CMN-02 | dual_source | `iFinD(A类独立·仅抽样)仅作事后P2/P3抽查，不作入库前互验；入库前A类独立互验由P1自建+真正独立外部源(交易所官网/CNINFO原文/付费独立源)承担；NeoData(B类疑同源)/通达信MCP(B类待判)仅事后P2/P3抽查` | 一致 | ✅ |
| DA-CMN-06 | tiering | 同上 | 一致 | ✅ |
| DA-CMN-06 | dual_source | 同上 | 一致 | ✅ |
| DA-STR-18 | tiering | 同上 | 一致 | ✅ |
| DA-STR-18 | dual_source | 同上 | 一致 | ✅ |
| 三族 | classification | `加工型·可本地派生`（保持不变） | 三条目均以 `加工型·可本地派生` 开头，无变动 | ✅ |
| 三族 | 无残留旧措辞 | "入库前iFinD" 不出现在 tiering/dual_source | 逐字符检查：不存在 | ✅ |

**`verify_dsde128.py` 独立复跑 16/16 PASS、EXIT=0**（12 项 Q1 + 4 项 Q2），结果与交付 `verify_dsde128_result.json` 逐位一致。

---

## 二、C-2（核心）块 B（Q2）：DA-CMN-12 改判 + 原 14 统计键零丢失 → **PASS**

对照 `裁定-DS-AR-054` §二 Q2 目标文本表：

| 字段 | 裁定目标文本 | QA 实测当前值 | 判定 |
|---|---|---|---|
| classification | `加工型·主观派生（概念板块成员算法依赖数据源）` | 一致 | ✅ |
| tiering | `P2/P3 抽样校验(iFinD/东财/tdx)·免入库前 A 类互验` | 一致 | ✅ |
| dual_source.annotation_q2 | `【注记】历史双源对拍产物（东财 vs tdx，2026-11-11，匹配率 36%）→ 不等于 本次校验阶梯（免入库前 A 类互验，P2/P3 抽样校验）；概念板块成员高度依赖数据源算法，匹配率低属口径差异非数据错误` | 一致（浅拷贝原对象 + 追加子键，原 14 键逐值保留） | ✅ |
| 原 14 统计键 | `evidence/matched/measured_at/only_em/only_local/only_local_disposition/primary/primary_blocks/primary_cons_rows/primary_stocks/supplement/supplement_blocks/supplement_cons_rows/supplement_stocks` | 全部保留、逐值与备份一致 | ✅ |

**JSON 改后可解析、md5 改前 `4b66b9c6452415822e607c6b87a1a622` → 改后 `99053cb77d5c59763f914f09e3bc4cd2` 与交付声称一致。**

---

## 三、C-3 / C-4：硬边界 + R11 三机械 + admission 影响面如实声明 → **PASS**

- **零写业务库**：仅改 `data/底座-数据资产台账.json` 四条目指定字段；未写 `stock_daily`/`adj_factor` 等任何业务库表。
- **R7 只增不改**：台账 JSON 未订正的其余字段原值不动；DA-CMN-12 dual_source 原 14 统计键逐值保留、仅追加 `annotation_q2` 子键；未改裁定文件、复核报告、规范、清单原文。
- **不改脚本**：`scripts/dsde118_disclosure_scheduler.py`（Q3+Q4 归 DS-DE-129）未动、未改任何计划任务。
- **不越权复签**：Q1/Q2 的 admission 复签权归守门人，本单/复核均不代签；DA-CMN-02/06 已 admitted，订正后守门人复签按新口径（真正独立外部源入库前互验）；DA-CMN-12 现状未 admitted、不涉复签——**如实声明、不代签**。
- 未判 gate（0/23）、未触 OOS、不升 admission、不起子代理、不改索引主表（DE 段自取 DE-154）。

---

## 四、总评与效力边界

- **三档总评：PASS**。C-1、C-2、C-3/4 全 PASS，无实质瑕疵。逐字订正与裁定目标文本精确一致、原统计键零丢失、JSON 可解析、md5 前后对应、零写业务库、R7 合规、不越权。
- **人话结论**：台账四条目改得字字对、键键全、没动原统计、没越权签字——该订正单合格。
- 复核放行 ≠ admission 复签 ≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission；gate 仍 0/23；OOS 未触。
- 本复核全程 mode=ro、零写库、未改任何角色产出与索引主表、未起子代理、未造数（R1）；取证 `data/dsqa060/` 可复跑。

**依据**：`派单-DS-QA-060`；`交付-DS-DE-128`（DE-154）；`裁定-DS-AR-054` §二 Q1/Q2 逐字目标文本表；`data/底座-数据资产台账.json`（改后）+ `.bak-20261122-PM431`（改前）；`data/dsde128/{verify_dsde128.py, verify_dsde128_result.json}`；`data/dsqa060/{qa_verify.py, qa_evidence.json}`；台账 PM-431/PM-435/QA-062；`01-红线与约束.md` R7/R11。

*测试/质量独立复核 · 2026-11-22 · DS-QA-060 · 台账回合 QA-063 · PASS*