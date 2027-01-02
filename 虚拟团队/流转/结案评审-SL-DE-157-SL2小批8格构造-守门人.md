# 结案评审：SL-DE-157 · SL2-SB01 小批 8 格构造 · 守门人

> **单号**：SL-DE-157（#5116）｜**R11 复核单**：SL-QA-176（#5118）｜**评审回合**：SL-519（2027-01-02）
> **评审人**：策略线守门人（gk）｜**评审性质**：五步链结案评审（05 §十五.10，签字归 PM/守门人，不等用户）

## 一、五步链核对

| 步 | 件 | 状态 |
|---|---|---|
| 1 派单 | `派单-SL-DE-157-SL2小批8格构造-数据工程.md`（SL-517，用户批准 `SL-NEXT-PREREG-SMALLBATCH`；冻结件 `预注册-SL2小批8格过筛冻结-守门人.md` 9,415 B / MD5 `2d36b31e…` + `附件-SL2小批8格预注册名册-守门人.json` 5,124 B / MD5 `70562836…`；criteria 6/6、conflict、pre_dispatch 全 PASS） | ✅ |
| 2 交付 | `交付-SL-DE-157-SL2小批8格构造-数据工程.md` 8,445 B / MD5 `ec379925da6bee420db259e30f401557`；3 件源码 `src/factors/sl2sb01_cells.py`、`scripts/slde157_sb01_probe.py`、`tests/test_slde157_sb01.py`；证据 `data/slde157/`；行首 `结论：PASS——…` | ✅ |
| 3 受理+粗评 | SL-518：`sign accept/review/r11` 通过；`粗评-SL-DE-157-SL2小批8格构造-守门人.md`；亲跑 E1–E6 全 rc=0 与 DE 证据一致、probe/pit-check 重跑字节一致；非阻塞 R1–R4 记录 | ✅ PASS |
| 4 R11 独立复核 | `派单-SL-QA-176-独立复核-SL-DE-157-SL2小批8格构造-测试质量.md`（SL-518）；`复核报告-SL-QA-176-独立复核-SL-DE-157-SL2小批8格构造-测试质量.md` 8,747 B / MD5 `be87d302ab998ad6faa93e7c9d43b853`（根=outbox `SL-QA-176.1` 同 MD5，manifest 1/1）；行首 `结论：PASS_WITH_CAVEAT——…`；三必答齐；`evidence_gen --check` rc=0、`interpreter_version_check` PASS 3.14.10；A1–A6 全 PASS、C1–C12 全过、8 行语义重算与 22 件基线零变化、阻塞 0。SL-QA-176 已 `sign accept/review/r11` | ✅ |
| 5 结案评审 | 本件；守门人对 QA 证据独立亲跑 E1–E7 全 rc=0（`虚拟团队/流转/_evidence/SL-519-SL-QA-176-粗评亲跑/`），与 QA/DE 原件确定字节一致；红线核查见下 | ✅ |

## 二、守门人独立复跑核验（SL-519）

- 隔离目录：`虚拟团队/流转/_evidence/SL-519-SL-QA-176-粗评亲跑/`，`probe_guardian.py` 将 `OUT_DIR` 指向该目录，未覆写 `data/slqa176/`、outbox 证据或 `data/slde157/` 原件；跑前后 `sha256sum -c /tmp/slqa176_before.sha`、`md5sum -c /tmp/slde157_before.md5` 全 OK。
- E1：G-4 6/6、交付矩阵 7/7，`FAILS []`。
- E2：`calibrate 37/37 PASS`、`pytest tests/test_slde157_sb01.py -q` 18 passed。
- E3：`pit-check checked=500 as_of_mismatch=0 pit_pass=True`；`probe` 主判 84 期、全史 204 期；C-SB1–C-SB8 全部 `84/84 PASS`；C-SB7 事件 21,126；确定性 MD5 `609179656929da2372a742b6cd7c8212`。守门人 `pit_check.json` / `probe_profile.json` 与 `data/slqa176/`、`data/slde157/` 三方同 MD5（`f9cc582f4e6b3c42db2c06156c5ed922` / `5b73206ec95c75fa860455a5b695ab4c`）。
- E4：`sl1-regression all_match=true`，E1–E6 MD5 7/7，ledger MD5 `a54e73e851c27a8443de14319318d3f8` 不变。
- E5：样本底/事件底/有界 SQL 规模核/C-SB4 交集/fail-closed 代码检查 `FAILS []`。
- E6：只读零写库审计、禁用名、ledger MD5、R1/R2/R3 检查 `FAILS []`。
- E7：A5 形式、C1–C12、8 行语义重算、22 件基线复查 `changed []`、`FAILS []`。

## 三、红线核查

- R1 禁前视：pit-check 500 抽样 `as_of_mismatch=0`，事件锚 `as_of`；QA C6 过。
- R2 只读生产库：零写库、无 SQL 写语句；`data/trials_ledger.json` 仍 `trial_cells=731`、MD5 `a54e73e851c27a8443de14319318d3f8` 未动（预注册规定 731→739 仅在 `SL-DEV-074` 结案后由守门人写回，本单不消耗试验格）。
- R3 复权口径：本单未引入第三套复权口径；C-SB7 严格按冻结公式实现并 fail-closed 报告（裁定见第四节）。
- R6 m/α 与预注册：m=739、α_Bonf=6.765899864682003e-05 冻结未动；名册与构造器 8 行语义全一致。
- R7 点名 add：所有入库仅显式点名文件，禁 `git add .` / `git add -A`。
- R11 独立复核：已执行 SL-QA-176，阻塞 0。

## 四、非阻断观察落判与 R3/C-SB7 守门人裁定

1. **R1（交付 A3 源表行数指针不准）**：采信 QA 判据——指针描述滞后但样本底与事件底实质成立（84/84、21,126 均独立复算一致），非阻塞，不改已交付件数字（05 §十二）。
2. **R2（patch 文件末尾换行差 1 字节）**：形式差异、内容与工作区一致，非阻塞；结案以工作区 3 件源码实物为准。
3. **R3（C-SB7 尺度不符，守门人裁定，派 `SL-DEV-074` 前必须明确）**：
   - **事实**：冻结公式 `d_i = factor_value − (premium_rate/100，%→小数)` 假设 `premium_rate` 为百分数；实测 `stock_dzjy_detail.premium_rate` 在 DATA_START..MAIN_END 内 123,838 行 min −0.7604 / max 0.375 / maxabs 0.7604 ≤1，为小数比率口径。构造器按冻结字面 `/100.0` 实现，`probe` 报 `scale_mismatch=True` 并 fail-closed 报告，单测 `test_csb7_literal_formula_no_scale_fix` 锁定不静默改公式。
   - **裁定（采用选项 A，维持 v1.0 冻结）**：`SL-DEV-074` 按 v1.0 冻结公式**字面执行**，C-SB7 因字段尺度不符按预注册既定出口记 `scale_mismatch=True` / `样本不足或口径 fail-closed`，**不计入通过格、不放行、不静默换公式**；本批 m=739、α_Bonf 与名册指纹不变，不因尺度问题追溯改 v1.0。理由：预注册原文已明文预置该分支（「字段尺度不符即 fail-closed 报告，不得静默换公式」），按字面 fail-closed 是唯一不引入事后调参/f-packing 风险的路径；且 8 格构造结果已落地，此刻换公式属结果后调节。
   - **后续可选出口（选项 B，须独立新单）**：若需让 C-SB7 进入有效筛选，须在**任何 8 格 screen 试验格消耗之前**另开修订单，发布预注册 v1.1（明确 `premium_rate` 小数口径、去掉 `/100`）、重算并重签 8 格名册指纹，按新版本重新计 m/α，禁止回溯改写 v1.0 与本批结论。
4. **R4（粗评基线措辞滞后）**：非阻塞，以本评审所列 HEAD 与点名入库清单为准。

## 五、结论

**结案评审 PASS_WITH_CAVEAT（阻塞 0，非阻断 4 条已落判；R3 守门人裁定 = 选项 A 字面 fail-closed）**：五步链齐、红线零违反、R11 采信；`SL-DE-157`（#5116）与 `SL-QA-176`（#5118）一并 `sign close --who gk` 结案。`SL-DEV-074`（#5117）仍 `暂缓`，派发时须携带 R3 裁定；`data/trials_ledger.json` 保持 731 不动，待 `SL-DEV-074` 结案后再由守门人写回 731→739 并记前后 MD5。

---

*守门人 · 2027-01-02 · SL-519 · SL-DE-157 / SL-QA-176 结案评审*
