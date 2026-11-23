# 粗评 · DS-DE-128 · 底座台账 tiering/dual_source 订正（承接 AR-054 Q1+Q2）· PM

> **单号**：DS-DE-128（#333，系统线·数据工程段）
> **承接角色**：数据工程真独立会话
> **派单回合**：PM-431
> **交付件**：`交付-DS-DE-128-底座台账tiering与dual_source订正-AR054-Q1Q2-数据工程.md`（mtime 2026-11-22 08:59:10，台账 DE-154）
> **取证目录**：`data/dsde128/`
> **粗评时点**：2026-11-22 09:2x（PM-435）
> **粗评性质**：实施单（承接架构裁定 DS-AR-054 Q1+Q2，纯改台账 JSON，不写业务库）

---

## 〇、粗评结论

**PASS · 采信 · 补派 R11 独立复核（DS-QA-060）**

DE-128 涉及改 `data/底座-数据资产台账.json` 四条目（DA-CMN-02/06/STR-18/DA-CMN-12）tiering/classification/dual_source 字段，**直接影响 admission 复签口径**（DA-CMN-02/06 已 admitted）。虽为纯 JSON 改写、逐字自证 16/16 PASS，但口径订正后果由守门人复签承担，按 R11 应经独立复核确认逐字订正无偏差、原统计键无丢失（DS-QA-060）。PM 粗评不替代。

---

## 一、前置状态核实表

| 核查项 | 命令/方式 | 结果 | 核查人/时点 |
|---|---|---|---|
| 读索引实行 | `grep -n "DS-DE-128" 00-任务闭环索引.md` | #333 粗评采信结案 | PM / 11-22 09:2x |
| 读台账回合 | `grep "^## 回合 DE-154" 05-台账.md` | 在案（65661） | PM / 11-22 09:2x |
| 交付件 mtime | `stat 交付-DS-DE-128*.md` | 2026-11-22 08:59:10 | PM / 11-22 09:2x |
| 白名单 | `grep DS-DE-128 .workbuddy/memory/WHITELIST_RULES.md` | 无此项 | PM / 11-22 09:2x |
| 三源一致 | 索引=台账=交付件 | ✅ 一致 | PM / 11-22 09:2x |

---

## 二、独立复跑核实

### 块 A（Q1）：DA-CMN-02/06/STR-18 tiering + dual_source 订正 —— ✅ PASS

- `data/dsde128/verify_dsde128.py` 独立复跑 16/16 PASS、EXIT=0；
- 3 族 ×（tiering 逐字 + dual_source 逐字 + classification 未动 + 无残留旧 iFinD 入库前措辞）= 12 PASS；
- 改前 `tiering`「入库前iFinD(A类独立)抽样互验」→ 改后「入库前A类独立互验(真正独立外部源:交易所官网/CNINFO原文/付费独立源)」，与 AR-054 Q1 逐字目标文本一致；
- dual_source 把 iFinD 移出「入库前」位、明确「不作入库前互验」，与 Q1 目标文本一致。

### 块 B（Q2）：DA-CMN-12 改判「加工型·主观派生」—— ✅ PASS

- classification 逐字 + tiering 逐字 + annotation_q2 逐字 + 原 14 统计键全保留 = 4 PASS；
- classification `事实型(概念板块(客观分类标签))` → `加工型·主观派生（概念板块成员算法依赖数据源）`；
- tiering `免双源(PM-015)·内部对拍` → `P2/P3 抽样校验(iFinD/东财/tdx)·免入库前 A 类互验`；
- dual_source 采用浅拷贝原对象 + 追加 `annotation_q2` 子键，**原 14 项统计键逐值保留、不涂改**；
- JSON md5 改前 `4b66b9c6452415822e607c6b87a1a622` → 改后 `99053cb77d5c59763f914f09e3bc4cd2`。

---

## 三、粗评采信

**块 A/块 B 逐字自证齐、零写业务库、R7 只增不改、不越权（admission 复签归守门人）**，PM 采信交付内容。但因**直接影响 admission 复签口径**（DA-CMN-02/06 已 admitted），按 R11 补派独立复核确认逐字订正无偏差、原统计键无丢失（DS-QA-060）。

---

## 四、边界

- 粗评通过 ≠ 数据实质达标 ≠ admission 复签（归守门人）≠ R5 闭环 ≠ DS-DE-108 结案 ≠ 升 admission；
- 未写库、未改脚本/裁定/复核报告原文、未判 gate（0/23）、未触 OOS、未升 admission、未起子代理；
- **本粗评原未落盘，PM-435 补落**（用户 09:18 指出 DE-128 未见粗评结论和复核派单，PM 核实属实、补落）。

---

## 五、依据

`派单-DS-DE-128`；`裁定-DS-AR-054` §二 Q1/Q2 逐字目标文本表；`交付-DS-DE-128`（DE-154）；`data/dsde128/{verify_dsde128.py, verify_dsde128_result.json}`；`data/底座-数据资产台账.json`（DA-CMN-02/06/STR-18/DA-CMN-12）；台账 PM-431/PM-433/PM-435；`01-红线与约束.md` R7/R11。

---

*PM 粗评 · 2026-11-22 09:2x · DS-DE-128 · PASS 采信 · 补派 DS-QA-060 R11*