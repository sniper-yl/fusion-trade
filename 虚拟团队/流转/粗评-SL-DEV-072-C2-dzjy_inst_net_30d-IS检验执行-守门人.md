# 粗评：SL-DEV-072 · C-2 dzjy_inst_net_30d IS 检验执行（批次 SL2-C2-01）

> **单号**：SL-DEV-072（#5108，策略线）｜**角色**：策略线守门人｜**轮次**：SL-506
> **交付件**：`交付-SL-DEV-072-C2-dzjy_inst_net_30d-IS检验执行-开发.md`（17,198 B，attempt 2，outbox `SL-DEV-072.2/` 与流转根双落点）
> **结论：PASS（受理通过；阻塞判据 A1–A6 全部亲跑复现；机出 0/5 过门、rejected=true，如实不降门槛）**

## 一、受理检查（四源一致）

| 源 | 实读 | 判定 |
|---|---|---|
| 索引 #5108 | 已派发 | ☑ |
| 台账 | SL-506 已记预注册冻结与派单 | ☑ |
| 卡 | `tasks/pm-review/SL-DEV-072.json` state=pm-review | ☑ |
| 交付件 mtime | 交付件 01:08、evidence 01:04–01:09、DONE 01:09 | ☑ 在办一致 |

- 受理：`sign --who gk --step accept` 通过（结论行 L40 识别，交付件首行 `# 交付：SL-DEV-072 · …` 合规）。
- 交付物：交付件 / patch / 验收命令清单 / evidence/（14 个 txt+json）/ DONE 齐备，双落点同稿。
- 首行/三必答：`数据口径声明`、`指标来源声明`、`未成交·未执行记录声明` 字面齐备；Evidence Matrix 七列 + 解释器行，`evidence_gen --check` rc=0。

## 二、粗评亲跑（独立目录，不覆写 outbox）

亲跑目录：`虚拟团队/流转/_evidence/SL-506-SL-DEV-072-粗评亲跑/`（原 outbox evidence 未动）。

| 判据 | 亲跑命令 | 结果 | 判定 |
|---|---|---|---|
| A1 校准 | `sl1-regression` + `calibrate` | rc=0，`all_match=True`，8 夹具 PASS（`pytest tests/test_sldev072_c2.py` 8 passed） | ✅ |
| A2 screen | `screen --frozen-*` | rc=0，1 格，`periods=493 / n_mean=57.30`，`m=729`、`alpha_bonf=6.8587105624e-5`、`alpha_sensitivity_ex84=7.7519379845e-5` | ✅ |
| A3 只读 | `probe --readonly-assert` | `writes=0`、`dzjy_rows=221239`、日期 2010-01-04~2026-12-25、`mismatches=0` | ✅ |
| A4 样本门 | `probe --sample-floor` | `periods_inc_ge_50=69/84`、`sample_floor_pass=True`（≥60） | ✅ |
| A5 证据/确定性 | `evidence_gen --check`；二次 screen 比对 | check 通过；亲跑 screen JSON/CSV/report 与交付物**逐字节一致**（raw_md5_same=True / csv_same=True / report_same=True） | ✅ |
| A6 交付形式/封盘 | 首行 + `git apply --check` + seal | 首行合规；patch 仅 3 新路径，clean HEAD 归档上 apply 通过，且与工作区源文件逐字节一致；DONE stage=check 已 seal | ✅ |

## 三、口径与方向合规核验

1. **冻结口径**：`m_cum=728`（trials_ledger 现值，含 C-1 批 84 组合层）、`combo_layer_cells=0`（本批不重复计）、`m_batch=1`、`m=729`、`α_Bonf=0.05/729=6.858710562e-5`（z≈3.9811）；154 披露 `m'=645 → α'=7.751937984e-5`（z≈3.9519）。JSON 逐字段与冻结件一致。
2. **方向**：`direction=positive`、`raw_direction=positive`、`flip_allowed=false`；RankIC 实际为负（−0.00342）仍按预注册正向判，**未翻向**。
3. **因子构造**：仅用 `stock_dzjy_detail`；窗口 `[rb−29,rb]` 含端点；分子买含卖不含 − 卖含买不含，两侧均含不计分子仍计分母；分母为全部大宗行；无任一侧机构专用或分母≤0 不入截面；PIT 名册交集后 `MIN_N=30`。
4. **PIT/无前视**：名册取 `universe_snapshot_pit`（`included=1`）按日 step-function 取 ≤当日最近快照，**不取未来**；`base_factor=6.06129552879667` 正常。
5. **源码边界**：仅 3 个新文件（`src/factors/c2_dzjy_inst.py` / `scripts/sldev072_c2_screen.py` / `tests/test_sldev072_c2.py`），未改 `sldev069/sldev071` 与 SL-2 引擎；无第三套复权；`data/sldev072/` 不入 git。

## 四、G1–G7 逐门（机出，与 source 一致）

| 门 | 值 | 判定 |
|---|---|---|
| G1 | IC=0.00474（<0.03）、RankIC=−0.00342（<0.03），不取绝对值 | 否决 |
| G2 | 年化 ICIR<0.5 | 否决 |
| G3 | \|t_eff\|=0.401（<2） | 否决 |
| G4 | 单调性 −0.00345（诊断，null 语义） | 诊断 |
| G5 | 货币净收益（slip10/20） | 通过（诊断） |
| G6 | decay<0.5 或早期样本不足；有效期=493 期 | 否决 |
| G7 | corr_max=NaN（无库内可比因子） | 通过（诊断） |
| Bonferroni | p=0.688 > α_Bonf=6.85871e-5 | 不显著 |

- **淘汰理由（完整）**：G1、G2、G3、G6 否决 + Bonferroni 主判不显著，如实报 0/5，未降门槛、未凑数、未翻向。
- `sensitivity_downgrade=false`（主判与对照均不过）。

## 五、缺陷与证据完整性

- 证据矩阵为 `evidence_gen` 生成器产物，`--check` 通过；E3 行产物与 `data/sldev072/` 实物 mtime/size/MD5 一致（c2_cells_run2/c2_report_run2/c2_screen_run2/probes/probe 逐项核对）。
- patch 应用后三源文件与工作区完全一致（`cmp` 全 SAME），无夹带。
- 亲跑未触碰 outbox 证据字节（独立 `_evidence/` 目录），符合粗评纪律。

## 六、结论

受理与粗评均通过，判据 A1–A6 全过，口径/方向/边界合规，检验结论如实 0/5 过门（因子样本内被拒，不翻向不降门槛）。转入 R11 独立复核（另取 `SL-QA-*` 号）。

*守门人 · SL-506 · 粗评 SL-DEV-072*
