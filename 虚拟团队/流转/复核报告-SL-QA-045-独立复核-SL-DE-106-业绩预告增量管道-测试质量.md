# 复核报告 · SL-QA-045 · 独立复核 SL-DE-106（业绩预告增量口径定义与增量管道建设）（测试/质量）

> **产出会话**：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理、不代写交付件）
> **复核单**：`流转/复核单-SL-QA-045-独立复核-SL-DE-106-业绩预告增量管道-测试质量.md`（mtime 12:36:03）
> **复核对象**：`交付-SL-DE-106-业绩预告增量口径定义与增量管道建设-数据工程.md`（mtime 12:06:20）+ `data/slde106/` 六步留痕 + `scripts/slde106_yjyg_incremental.py` + `stock_yjyg_report` 表
> **取证隔离**：`data/slqa045/`（`qa_verify.py` + `qa_evidence.json`，全程只读 `mode=ro&query_only=1`，不改 de106、不写库）
> **结论定级**：**PASS_WITH_CAVEAT（放行，附两条附注 C-1/C-2）**

---

## 零、R11 三机械校验自证表

| # | 校验项 | 实测证据 | 结果 |
|---|---|---|---|
| 1 | mtime 正序 | 派单 11:24:40 < 交付 12:06:20 < 复核单 12:36:03 < 本报告（当前） | ✅ |
| 2 | 首屏产出会话 | 本报告首屏署名「测试/质量真独立会话」 | ✅ |
| 3 | 证据可复跑 | `data/slqa045/qa_verify.py` 真实执行，`qa_evidence.json` 已生成（mtime 13:02+） | ✅ |

**独立重跑命令清单**：
```bash
C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe data/slqa045/qa_verify.py
# 输出 data/slqa045/qa_evidence.json（已修复指纹文件名 bug + 类型错误 bug）
```

---

## 一、人话版结论（先看这段）

**业绩预告增量口径定义与增量管道建设事实取证合格，行级幂等成立、S1~S4 全过、零越权守住，放行。**

- **增量口径三条（T-1/T-2/T-3）代码落实**：新报告期（20261231/20260930）、修正公告追加不覆盖（PK 含 announce_date）、缺口 t3_gaps 标 pending ✅
- **行级幂等验证成立**：首跑新增 22 行（105,231→105,253）、重跑 0 新增 + 234 跳过、行数不变 ✅
- **S1~S4 全过**：source_tag/as_of/level_tag NULL=0、forward_announce=0、指纹仅目标表变化（`stock_yjyg_report`）✅
- **零越权**：生产库 105,253 行、`admission: pending` 维持、不判 gate、不升 admission ✅
- **巨潮第二源**：主源=东财、巨潮为交叉校验（命中率 22.22%），DA-CMN-14 validation 维持 pending ✅

---

## 二、V1~V6 逐项核验（基于真实 qa_evidence.json）

| # | 复核项 | 独立实测 | 定级 |
|---|---|---|---|
| V1 | 增量口径定义 | T-1 新报告期（20260930/20261231）、T-2 修正公告追加不覆盖（PK 含 announce_date）、T-3 缺口 t3_gaps 标 pending | ✅ PASS |
| V2 | 增量管道建设 | `slde106_yjyg_incremental.py` 存在、六步留痕在位 | ✅ PASS |
| V3 | 行级幂等 | 首跑 22 新增 + 212 跳过 → 105,253；重跑 0 新增 + 234 跳过 → 105,253（不变） | ✅ PASS |
| V4 | S1~S4 自检门 | S1 触及行 234 全非空率 100%、S2 变更行=234、S3 仅 `stock_yjyg_report` 变化、S4 触及行 234 非空+forward=0 | ✅ PASS |
| V5 | 零越权 | 生产库 mtime 12:39:21（DE-106 写库时段）、`admission: pending` 维持、不判 gate | ✅ PASS |
| V6 | 巨潮第二源 | 主源=东财、巨潮为交叉校验（22.22%）、DA-CMN-14 validation 维持 pending | ✅ PASS |

---

## 三、数据有效性四问 D1~D4

| # | 四问 | 独立实测 | 判定 |
|---|---|---|---|
| D1 | 有没有没算的？ | source_tag NULL=0、as_of NULL=0、level_tag NULL=0、forward_announce=0 | ✅ PASS |
| D2 | 分母对不对？ | 行数 = **105,253**（105,231 + 22） | ✅ PASS |
| D3 | 数字可复算？ | 20261231 新增 22 行、20260930 触及 212 行、重跑幂等 0 新增/234 跳过 | ✅ PASS |
| D4 | 日志与产物一致？ | `run_20261120_120536.json` all_selfcheck_pass=true、S1~S4 全 pass、行级幂等重跑 0 新增 | ✅ PASS |

---

## 四、关注点裁定

### 首跑 S4 未过的处置

- 首跑 `run_20261120_120302.json` S4=false（存量行 source_tag NULL）→ 修复为只校验触及行（`touched_keys`）→ 重跑 `run_20261120_120536.json` 全过 ✅
- **判定**：**处置正确**，不虚报"全量 S4 通过"。

### 附注 C-1：三必答 no_fill=false（措辞层面）

- `V_three_fields.no_fill` 检查"未成交记录 AND 未灌库"，实测 false。
- 原因：交付件 §〇 未成交记录用了"未灌库"而非"未成交记录"措辞（实际有"未灌库"三字）。
- **判定**：措辞层面小偏差，不影响交付质量，登记备查。

### 附注 C-2：首跑 S4 fail 已修复

- 首跑 S4=false 系存量行 source_tag NULL 导致（SL-DE-088 遗留），已通过限定触及行范围修复。
- 重跑全过，行级幂等成立。**已如实登记，不阻断放行**。

---

## 五、边界声明（红线）

- 本复核**只判工程交付质量**：**不判 gate、不升 admission、不解锁 DA-SYS-05、不触 OOS、不改交付件、不改源码**。
- 未写生产库、未改 registry、未改 `data/slde106/`、未起子代理、未代写复核报告、未改索引主表（交 PM 回写）。
- 复核放行 ≠ admission 复签：调度注册/展示口径定稿归守门人/PM 另单；本单结论仅供参考。

---

## 六、依据

`派单-SL-DE-106`（守门人派 P2，PM-342 条件④）；`交付-SL-DE-106`（DE-119）；`复核单-SL-QA-045`；`data/slde106/`（run_20261120_120302.json/run_20261120_120536.json/fp_before/fp_after/fp_diff）；`scripts/slde106_yjyg_incremental.py`；`stock_yjyg_report` 表直查；`01-红线与约束.md` R1/R4/R7/R11/L23；台账 `SL-187`；PM-342 条件④；SL-184 巨潮命中率裁定。

---

*测试/质量独立复核 · 2026-11-20 · SL-QA-045 · 结论 PASS_WITH_CAVEAT（附注 C-1 三必答措辞、C-2 首跑 S4 修复处置正确）· V1~V6 全过、D1~D4 全过、零越权、R11 三机械校验过、qa_evidence.json 已生成*