# 粗评：SL-DEV-071 · C-1 zb_cnt_30d IS 检验执行（批次 SL2-C1-01）· 守门人

> **单号**：SL-DEV-071（#5105，策略线）｜**承接角色**：开发（dev）｜**被评交付**：`交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md`（attempt=1，outbox 与流转根同字节）
> **受理/粗评回合**：SL-502（2027-01-01）｜**受理**：守门人 `sign accept` 通过（交付件齐全+首行/必答校验）｜**粗评结论**：**PASS**
> **亲跑时间**：2027-01-01 21:39–21:46 CST｜**亲跑留痕**：`虚拟团队/流转/_evidence/SL-502-SL-DEV-071-粗评亲跑/`（15 条命令输出 + A1–A6 全量）

## 一、受理检查（形式与完整性）

| 项 | 结果 | 证据 |
|---|---|---|
| 交付件（outbox / 流转根） | 齐备、同字节 | 14,403 B / MD5 `5598ad29a12facdfffa0f72b7fc4b519`（两处一致） |
| patch（outbox / 流转根） | 齐备、同字节 | 47,252 B / MD5 `4de0b30c4ce7a27242c0d33eb1270195`，仅含 3 个新文件：`src/factors/c1_zhaaban.py`、`scripts/sldev071_c1_screen.py`、`tests/test_sldev071_c1.py` |
| DONE / manifest | 机械体检通过后由 `seal` 生成（非预写） | `DONE_SL-DEV-071.md`（255 B）+ `.accepted_manifest.json` |
| Evidence Matrix | `evidence_gen:v1` 生成，标题精确、七列、15 行（解释器 + E1–E15） | `evidence_gen.py --check` rc=0；解释器 `.venv/bin/python -V` = `Python 3.14.10`；每行 size/MD5 与 outbox `evidence/` 逐件复算一致 |
| 三必答声明 | 字面齐全 | 交付件含「数据口径声明」「指标来源声明」「未成交·未执行记录声明」 |
| 预注册件 / 名册 / 账本冻结 | 未变更 | `预注册-C1-zb_cnt_30d冻结-守门人.md` MD5 `d3b513b7e01930a34c26dfc67d44bc39`；名册 MD5 `495859f555184501cedfc76ae306d908`；`data/trials_ledger.json` MD5 `8d92a57f9b92ae3a32f86b1cc101c844`（`m_cum=643` 尚未写回，符合流程） |
| 写库/越界 | 无 | `writes_tables: []`；脚本只读 URI；交付件声明零写库；`data/sldev071/` 未入 git |

## 二、守门人亲跑验收命令清单（15/15 rc=0）

亲跑命令与开发 `验收命令清单.json` 逐条一致，输出存档于 `虚拟团队/流转/_evidence/SL-502-SL-DEV-071-粗评亲跑/`：

| 判据 | 命令（摘要） | rc | 关键输出 |
|---|---|---|---|
| A1 | `sldev069_panel_screen.py sl1-regression` | 0 | `all_match=true`（F-1/F-6 过，3/3 例，未改预期/门槛） |
| A1b | `sldev071_c1_screen.py calibrate` | 0 | `all_match=True dedupe_ok=True window_ok=True no_event_excluded_ok=True` |
| A1c | `pytest tests/test_sldev071_c1.py -q` | 0 | `8 passed` |
| A2 | `sldev071_c1_screen.py screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728` | 0 | rows=3,189,586 dates=620 signal_dates=493 zhaaban_events=13,877；产出 `c1_screen.json` / `c1_cells.csv` / `c1_report.md` |
| A3 | `sldev071_c1_screen.py probe` | 0 | `mismatches=0 anchors=11`；`dedupe/window/no_event/min_n/direction` 全 True |
| A4a | `probes pit-probe` | 0 | `pass=True` |
| A4b | `probes adj-probe` | 0 | `pass=True` |
| A4c | `probes align-a4` | 0 | `pass=True` |
| A4 | `sldev071_c1_screen.py probes` | 0 | 三探针汇总 `pass=True` |
| A5a | 写库 SQL 静态扫描 | 0 | `NO_WRITE_SQL_OK`（写语句 0 处） |
| A5b | 负例 fail-closed | 0 | `NEG_FAIL_CLOSED_OK`（缺预注册/刻痕篡改/翻向等负例均拒跑） |
| A5c | `screen` 二次复跑（run2） | 0 | `DETERMINISTIC`；run1/run2 产物 MD5 逐字节一致（json `2ccee40b…`、csv `9e225766…`、report `9f1439bd…`） |
| R1 | patch 边界检查 | 0 | 仅 3 个新文件，未改既有引擎/冻结常量 |
| R2 | `data/sldev071/` 产出清单检查 | 0 | 与交付声明一致（9 件，含 run1/run2） |
| R3 | 越界/写库检查 | 0 | `R3_OK` |

## 三、冻结口径与结论核验

- **分母**：`m_cum=643` + 组合层补计 84 + 本批 C-1 1 格 = **`m=728`**；`alpha_bonf = 0.05/728 = 6.868131868e-05`（`z≈3.9808`），与预注册冻结件一致。
- **SL-DE-154 披露列**：`sensitivity_disclosure_ex84` = `m=644 / α'=7.763975155e-05`（`z≈3.9516`），主判仍以 728 为准；交付件并列披露，无第三套口径。
- **C-1 单格口径**：`zb_cnt_30d`（炸板轴 `stock_zhaaban`）1 格、`H=5`；窗口 `[rb-29, rb]` 含端点、同日同码去重计 1、无事件票不入截面、与 PIT 名册交集后 `MIN_N=30`；预注册方向 `negative`，检验用正向等价 `F=-count`，`flip_allowed=false`。
- **实跑结论（如实报告）**：`passed=false`、`rejected=true`（0/1 通过）。逐门：`G1=False`（|IC|=0.0128 < 0.03）、`G2=True`（ICIR_ann=0.934）、`G3=False`（t_eff=1.312 < 2）、`G4=None`（诊断）、`G5=True`、`G6=True`、`G7=True`；`p_bonf=0.189506` 未过 Bonferroni（主判阈值 `6.8681e-5`）；`sensitivity_downgrade=false`（主判未过，不适用）。无翻向、无口径改写、无降门槛。
- **单功能串行**：只含 C-1 一格；未包含 C-2 `dzjy_inst_net_30d`、未包含 C-1b `zb_depth_30d`；C-2 未派单。

## 四、遗留与流程位置

1. 本单粗评 **PASS**，按流程命 `sign r11` 派 R11 独立复核（`SL-QA-170`，票 `role=qa / stage=check`）；R11 报告结论放行后再走结案评审与守门人结案签字。
2. `data/trials_ledger.json` 的 `643→728`（+85 = 1 + 84）写回**留到结案签字后**由守门人执行；R11 复核时按「预期行为」核对（当前账本仍 643，不是交付缺陷）。
3. C-2（`dzjy_inst_net_30d`）待 C-1 结案后再走预注册冻结与派单，本轮不派。

---

*策略线守门人 · 2027-01-01 · SL-502*
