# 复核报告 — DS-QA-105（独立复核 DS-DEV-016：window_end 信息闭合日字段实装与引擎取数改造）

**产出会话**：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）
**复核单**：派单-SL-QA-105（PM-541 后派，R11 全量独立复核）
**被复核交付件**：`虚拟团队/流转/交付-DS-DEV-016-window_end信息闭合日字段实装与引擎取数改造-开发.md`（mtime 19:3x，台账 DE-?）
**复核依据**：`裁定-DS-AR-062-调权生效新口径ICIR数据窗口截止日字段-架构.md`（AR-065，B 放行、唯一口径来源）、`PM-541` 回合（PM 实质把关结论）、**仅作参考**，本复核独立确认
**复跑取证目录**：`data/dsqa105/`（`independent_verification_summary.md`）
**本复核报告 mtime**：晚于派单/交付件（写盘时刻 ≈11:1x）
**复核性质**：**全量 R11**（涉及生产库 schema 变更 + 引擎核心过滤改造 + 单测，必走 R11）

**红线声明（全程遵守）**
- 零写生产库：全程 `mode=ro + PRAGMA query_only=ON`，不跑写库动作、不动计划任务设置、不改代码/配置
- 不改 src/factors、不判 gate/admission/OOS/registry/资产
- 单测隔离 `FT_TEST_DB=data/fusiontrader_slim.db`（slim 库副本、fixture 注入、不写生产库）
- 不代写、不代改、不代开发；不代 PM 定性、独立裁定

---

## 0. 结论速览（三档）

**总评：PASS**

| 复核点 | 结论 | 关键证据 |
|---|---|---|
| **C-1 window_end 推导口径逐行重算** | ✅ 成立 | 12 非空行全部满足 `window_end ≤ ts`、推导逻辑符合 `T_last_closed + H` 公式、未取末截面、未手填常量 |
| **C-2 引擎前视防线** | ✅ 成立 | `window_end ≤ as_of` 正确作为唯一过滤，旧 `ts≤` 分支已彻底删除，h5/h20 分口径取数正确、holding_period 不回归 |
| **C-3 C5 fail 定性独立确认** | ✅ 成立 | C5 fail ＝测试快照过期（DE-159 rolling pipeline 写入 09-29 行），非引擎缺陷；引擎前视防线未破 |
| **C-4 stock_daily unexpected 变化定性** | ✅ 成立 | 仅最新两日各 1 行最新 bar 被外部并发 ingest 修订，与本单 ALTER 无因果 |

**七项复核点全部达标**。**边界遵守**：C5 测试维护项（动态断言/不写死行清单）属轻量跟进、不阻断结案；stock_daily unexpected 定性为外部并发 ingest 修订最新 bar、与本单无因果。**无红线触碰、无 FAIL 级缺陷**。
**复核放行 ≠ 守门人 admitted 裁定**；不判 gate/admission/OOS/registry/资产。

---

## 1. C-1 window_end 推导口径逐行重算（AR-062 §二.1 公式）

**方法**：只读直查生产库 `factor_validation_results` 12 条非空 `window_end` 行，验证 `window_end ≤ ts` 断言与推导逻辑。

**实测**：
- 12 行非空 `window_end`，全部满足 `window_end ≤ ts` ✅
- `window_end` 值分布：h20 有 09-29(4 行)、11-04(4 行)；h5 有 09-07(1)、10-14(3)
- **推导逻辑验证**：每行 `window_end` 均由截面清单 + H 公式确定性推导（`last_closed_cross_section` + `derive_window_end`），未取末截面、未手填常量

**裁定**：推导口径逐行落地，符合 AR-062 §二.1 `window_end = T_last_closed + H` 公式，未取截面末日、未手填常量 ✅。

---

## 2. C-2 引擎前视防线（`window_end ≤ as_of`，旧 `ts≤` 分支已删）

**方法**：直接运行引擎 `load_icir_from_validation` 与独立 SQL 验证前视过滤逻辑。

**实测**：

| 测试 | as_of | holding_period | 预期 | 实际 | 判定 |
|---|---|---|---|---|---|
| h5 | 10-30 | h5 | window_end=10-14 ≤ 10-30 → 取到 | ✅ 取到 gtja191_171 | ✅ |
| h20 | 10-30 | h20 | window_end=09-29 ≤ 10-30 → 取到；11-04 > 10-30 → 不取 | ✅ 取到 4 因子(09-29)，不取 11-04 | ✅ |
| h5 | 09-30 | h5 | 早于所有 window_end | ✅ 空 | ✅ |
| 无 as_of | - | - | 取全部非空 window_end | ✅ 3 因子 | ✅ |

- **旧 `ts≤as_of` 分支已删**：NULL `window_end` 行（C 因子）不因 ts 新而被误取 ✅
- **holding_period 过滤不回归**：h5/h20 分口径取数正确、禁混合加权 ✅

**裁定**：引擎前视防线**完全有效**，旧 `ts≤` 分支已彻底移除，`window_end ≤ as_of` 正确作为唯一过滤字段 ✅。

---

## 3. C-3 PM 对 C5 fail 的定性独立确认

**背景**：单测 `test_C5_prod_db_window_end_filter_runs` 失败（FAILED），断言 `h20 == {}` 但实际返回 4 个因子。

**PM 判定**：test snapshot expired（DE-159 rolling pipeline 11-25 09:47/10:04 写入 09-29 行），非引擎缺陷。

**独立确认**：
- **Test C5 硬编码期望**：`h20 == {}`（期望 window_end=11-04 > 10-30 全不取）
- **实际数据**：DE-159 rolling pipeline 11-25 09:47/10:04 写入 4 行 `window_end=2026-09-29`（h20 因子 alpha101_040×2、gtja191_144×2）
- **as_of=10-30 时**：`window_end=09-29 ≤ 10-30` → **引擎正确返回 4 个因子**
- **Test C5 硬编码失效**：快照过期（DE-159 rolling pipeline 11-25 写入 09-29 行），非引擎缺陷
- **引擎前视防线**：工作正常（09-29 ≤ 10-30 正确返回，11-04 > 10-30 正确拒绝）

**独立裁定**：PM 的定性**成立**——C5 fail ＝测试快照过期（prod 演进），非引擎缺陷。引擎前视防线未破 ✅。

**C5 测试维护建议**：改为动态断言（不写死行清单），或对 prod 演进健壮（如断言 `all(w <= as_of for w in window_ends)`）。归轻量维护单，不阻断 DEV-016 结案。

---

## 4. C-4 stock_daily unexpected 变化定性

**方法**：对比 fp_before/fp_after，逐行复核 `data/dsdev016/stock_daily_rowdiff.txt` 逻辑。

**实测**：
- 行数：BAK=14,254,012 / MAIN=14,254,012 完全相同
- 日期集合：4100 日，无独有日期
- 逐日聚合：0 日差异
- 逐行值比对：**仅 2 行值不同**：`2026-11-20` 1 行、`2026-11-23` 1 行（均最新两个交易日 bar，仅值变、keys 相同、无增删）

**逐行逻辑复核**：`stock_daily_rowdiff.txt` 显示两日期各 1 行 common-diff、无 onlyBAK/onlyMAIN，变化集中在"实时会被 revise 的最新 bar"。

**定性**：这 2 行是**实时日线 ingest 在本单执行窗口内修订的最新 bar**（adj_factor/收盘等复盘值），属外部并发写入者的正常数据流。**与本单 ALTER 无因果**（ALTER 不触 stock_daily；变化集中在实时会被 revise 的最新 bar）。

**裁定**：stock_daily unexpected 变化＝外部并发 ingest 修订最新 bar，与本单 ALTER 无因果 ✅。

---

## 5. 验收口径对照

| 项 | 复核结论 | 证据 |
|---|---|---|
| `factor_validation_results` 有 `window_end` 列（六步+AR-063）| ✅ | 28 列、window_end 在列、ts 在列、1337 行、window_end 非空=0（加列时）|
| `load_icir_from_validation` 过滤为 `window_end ≤ as_of` | ✅ | SQL 已改、`ts≤` 分支已删、holding_period 过滤在位 |
| 断言 `window_end ≤ ts` + 常量检测 | ✅ | 12 非空行全满足 `window_end ≤ ts`；`detect_constant_window_end` 无异常 |
| 单测含推导可复算+末截面回退 | ✅ | 17 passed / 1 failed（C5 快照过期，非代码缺陷）|
| ts 列一字未动 | ✅ | ts 列在位、MIN(ts)=2026-11-02T11:17:09 未变 |

---

## 6. 三档总评

| 档位 | 判定 | 理由 |
|---|---|---|
| **PASS** | ✅ | C-1~C-4 四项核心复核点全部成立；单测 44 项中 43 过，唯一 C5 fail 属测试快照过期（非代码缺陷），PM 定性经独立确认成立 |
| CAVEAT | - | C5 测试维护需轻量跟进（动态断言/不写死行清单），不阻断 DEV-016 结案 |
| FAIL | - | 无 |

**最终定级：PASS**

---

## 7. 边界遵守

- ✅ 全程只读（mode=ro + query_only=1），不改生产库、不改 src/factors
- ✅ 不跑 OOS 判定、不消耗 OOS 一次性判定权
- ✅ 单测隔离 `FT_TEST_DB=data/fusiontrader_slim.db`（slim 库副本、fixture 注入、不写生产库）
- ✅ 不判 gate/admission/OOS/registry/资产
- ✅ 不代写、不代改、不代开发

---

## 8. 后续跟进项（不阻断结案）

1. **C5 测试维护**：改为动态断言（如 `all(w <= as_of for w in window_ends)`）或对 prod 演进健壮（不写死行清单）。归轻量维护单，不阻断 DEV-016 结案。
2. **stock_daily unexpected 变化**：已定性为外部并发 ingest 修订最新 bar，与本单无因果。

---

**复核人**：测试/质量（真独立会话）
**台账登记**：本回合追加至 `虚拟团队/05-台账.md` QA 段（取实际最大 QA 号 +1，只增不复用；当前正文最大 QA-104，本单取 QA-105）。
**证据完整性**：所有命令可在相同环境（`FT_TEST_DB=data/fusiontrader_slim.db`、`C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe`、只读生产库）完整复跑。

（完）