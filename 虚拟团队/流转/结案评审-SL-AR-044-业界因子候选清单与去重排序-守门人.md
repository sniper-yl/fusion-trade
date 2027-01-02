# 结案评审：SL-AR-044 · 业界因子候选清单与去重排序 · 守门人

> **单号**：SL-AR-044（#5114）｜**复核单**：SL-QA-175（#5115）｜**评审回合**：SL-516（2027-01-02）
> **评审人**：策略线守门人（gk）｜**评审性质**：五步链结案评审（05 §十五.10，签字归守门人）

## 一、五步链核对

| 步 | 件 | 状态 |
|---|---|---|
| 1 派单 | `派单-SL-AR-044-业界因子候选清单与去重排序-架构.md`（SL-514，G-4 4/4、criteria 6/6、conflict、pre_dispatch PASS） | ✅ |
| 2 交付 | `裁定-SL-AR-044-业界因子候选清单与去重排序-架构.md` 37,498 B / MD5 `c7ac8ef4d04192d34adaf433d648cc90`（根=outbox 同 MD5，manifest 1/1；ar 证据 `_evidence/SL-514-SL-AR-044-候选清单/` E1–E11） | ✅ |
| 3 受理+粗评 | SL-515：`sign accept/review` 通过；守门人亲跑 E1–E11 全 rc=0、stdout 实质与 ar 证据逐字节一致（`_evidence/SL-515-SL-AR-044-粗评亲跑/`）；`evidence_gen --check` PASS | ✅ PASS |
| 4 R11 独立复核 | SL-QA-175：`复核报告-SL-QA-175-…-测试质量.md` 12,416 B / MD5 `b2e0815bf652dcf106333965b6dfa040`（根=outbox 同 MD5），结论 `PASS_WITH_CAVEAT`；A1–A6 全 PASS、C1–C12 全过、17 项去重抽核与 14 行语义重算全一致、阻塞 0；守门人粗评亲跑 E3/E5/E9 复跑逐字节一致（`_evidence/SL-516-SL-QA-175-粗评亲跑/`）、`evidence_gen --check` PASS | ✅ |
| 5 结案评审 | 本件；红线核查见下 | ✅ |

## 二、红线核查

- R1 禁前视：事件锚 as_of/filing_date/plan_announce_date；hm_map/label_dict/alias 禁判史期身份（QA C6 过）。
- R2 只读生产库（ro URI）；R3 复权口径未涉及；R6 m=731 / α 未动（`md5sum data/trials_ledger.json`=`a54e73e851c27a8443de14319318d3f8`，QA C4 过）；R7 无 `git add .`/`-A`；R11 已执行。
- 零写库、零改码、零回测/OOS、不消耗试验格；本单不冻结任何 m/α/门槛（预注册由守门人另批）。

## 三、非阻断观察（QA 4 条，采信不阻断）

1. 裁定件 F2-3/F8-1 行「all 192/204」实为 ≥30 票口径，≥50 票为 172/204（QA 复算一致）；`可行（all+inc）` 判定不受影响（2020+ inc 74/84 ≥60）。守门人采信：后续引用以 172/204 为准（预注册名册落盘时更正，不改已交付裁定件数字——按 05 §十二 数字不代改，以本评审记录勘误）。
2. fail-closed 计数口径四处不一致（14/13/12/10）；对账：24 = Top 12 + 不入 Top 12（10 fail-closed + F3-2 去重风险高 + F7-3 近亲高）。后续引用统一为「10 项 fail-closed、12 项不入 Top、14 项可行」。
3. `probe_literature.py` 有写副作用（QA 未原样复跑、ar 证据 33 文件基线零变化）——预注册评审时如需复跑文献检先复制到独立目录。
4. IS 窗仅 26 期、评估日历以 2020+ 84 期为准——预注册冻结时必须写明（裁定 §〇.2 已裁定，fail-closed）。

## 四、结论

**结案评审 PASS_WITH_CAVEAT（阻塞 0，非阻断 4 条已记录）**：五步链齐、红线零违反、R11 采信；SL-AR-044 与 SL-QA-175 一并 `sign close --who gk` 结案。候选清单 Top 8（F1-1/F1-3/F2-2/F2-3/F3-3/F3-1/F1-2/F8-1）进入守门人下一批 ≤8 格预注册评审（`SL-NEXT-PREREG-SMALLBATCH` pending，m/α 按 trials_ledger 现值 731 起算另批冻结）。

---

*守门人 · 2027-01-02 · SL-516 · SL-AR-044 结案评审*
