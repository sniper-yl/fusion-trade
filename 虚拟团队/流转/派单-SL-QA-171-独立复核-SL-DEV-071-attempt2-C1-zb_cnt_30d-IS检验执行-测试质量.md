# 派单：SL-QA-171 · 独立复核 SL-DEV-071 attempt 2（C-1 zb_cnt_30d IS 检验执行，R11 二次复核）· 测试质量

> **单号**：SL-QA-171（#5107，策略线）｜**台账回合**：SL-504（本回合立单并派发）｜**立单时间**：2027-01-01
> **派发角色**：策略线守门人｜**承接角色**：测试/质量（QA，SL-QA-* 段，票 role=qa / stage=check）｜**优先级**：P0
> **性质**：R11 独立复核（**纯只读**：不写生产库、不改现役源码、不跑回测/OOS、不耗试验格/R3）
> **被复核单**：SL-DEV-071（#5105，开发交付 `.2` · attempt=2 返工：C-1 `zb_cnt_30d` IS 检验执行，预注册冻结 `SL2-C1-01`）
> **前次 R11**：`SL-QA-170`（#5106）结论 **FAIL**（唯一阻塞 C12：attempt 1 交付件 Evidence Matrix E3 行 `A1c.txt` MD5 与实物不一致；C1–C11 全 PASS）。attempt 2 按派单 §十一 返工（仅重生成证据矩阵，不改口径/结论）。
> **复核单状态**：已派发·待独立复核

```yaml
conflict:
  writes_tables: []
  reads_tables: ["stock_daily", "stock_tradability", "universe_snapshot_pit", "universe_tradable_pit", "stock_industry", "concept_membership", "stock_st_history", "trade_calendar", "stock_zhaaban", "stock_limit_up", "factor_validation_results", "custom_factor_registry", "factor_pool_scale"]
  external_source: ""
  workspace_paths: [".worktrees/SL-QA-171"]
  parallel_ok: true
```

## §零 前置状态核实确认（守门人，2027-01-01 22:50–23:00）

| 项 | 结果 |
|---|---|
| 交付 `.2` | outbox `SL-DEV-071.2` 交付 14,404 B / MD5 `441ca0ef6e7f28b6358653ec9e8fe1a6`（流转根同 MD5）；patch 47,252 B / `4de0b30c4ce7a27242c0d33eb1270195`（同 `.1`，仅 3 个新文件） |
| 盖章 | `DONE_SL-DEV-071.md`（251 B / `5e2007b7aa3af686ff708ab0fec19b64`，`seal` 生成，stage=dev attempt=2）+ `.accepted_manifest.json`；`orchestrator advance` 收件归档 |
| 粗评签章 | `sign accept`（22:50 CST 受理 attempt 2）→ `sign review --verdict pass --round SL-504` → `sign r11 --id SL-DEV-071 --who gk`；索引 #5105 置「待复核」 |
| 亲跑 | 守门人 15/15 条验收命令全 `rc=0`，留痕 `虚拟团队/流转/_evidence/SL-504-SL-DEV-071-粗评亲跑-尝试2/`；**未覆写 outbox 证据**（跑后矩阵 15 行逐行复算 0 不符） |
| 证据数 | 交付 Matrix 15 行（解释器 + E1–E15），`evidence_gen.py --check` rc=0；outbox `SL-DEV-071.2/evidence/` 16 件逐行 size/MD5 复算一致；E3 行实物 `A1c.txt` 191 B / MD5 `73f6599eb47eb82000816b180c0beb46` |
| 与 `.1` 差异 | `diff` 确认仅证据路径/时间、E3 行 MD5 及 R1 命令中 patch 路径变化；口径、结论、三必答、`m=728`/α 未改 |
| 冻结件 | 预注册 MD5 `d3b513b7e01930a34c26dfc67d44bc39`；名册 MD5 `495859f555184501cedfc76ae306d908`；`data/trials_ledger.json` MD5 `8d92a57f9b92ae3a32f86b1cc101c844`（`m_cum=643` 尚未写回，**预期**：写回在最终结案签字后） |
| G-4 取件指纹 | `fingerprint_check.py verify-dispatch --tid SL-DEV-071` PASS |

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`SL-QA-171`（票 `_queue/inbox/SL-QA-171.1.md`，领票后核对 attempt）；
2. **角色**：QA（测试/质量），票 role=qa / stage=check；
3. **指针**：本文件；
4. **交付物目录**：`虚拟团队/流转/_queue/outbox/SL-QA-171.1/`（复核报告 + DONE + `_evidence/SL-QA-171/`）；
5. **盖章**：`seal`（机械体检 fail-closed）。

## §二 取件指纹（G-4，机出，禁止手抄）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/派单-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md` | 24963 | 1798812717 | `f76bbfc5223a45df62ec799209ac31a5` |
| `虚拟团队/流转/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md` | 14404 | 1798814940 | `441ca0ef6e7f28b6358653ec9e8fe1a6` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-071.2/交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md` | 14404 | 1798814930 | `441ca0ef6e7f28b6358653ec9e8fe1a6` |
| `虚拟团队/流转/patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch` | 47252 | 1798814940 | `4de0b30c4ce7a27242c0d33eb1270195` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-071.2/patch-SL-DEV-071-C1-zb_cnt_30d-IS检验执行.patch` | 47252 | 1798814650 | `4de0b30c4ce7a27242c0d33eb1270195` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-071.2/DONE_SL-DEV-071.md` | 251 | 1798814944 | `5e2007b7aa3af686ff708ab0fec19b64` |
| `虚拟团队/流转/_queue/outbox/SL-DEV-071.2/验收命令清单.json` | 5138 | 1798814650 | `040b3100a37387f2494d22fc1717c2df` |
| `虚拟团队/流转/粗评-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-守门人-尝试2.md` | 3659 | 1798815437 | `dc1f1dbe97fe1df50ffda6f3b36cd22b` |
| `虚拟团队/流转/预注册-C1-zb_cnt_30d冻结-守门人.md` | 9642 | 1798808301 | `d3b513b7e01930a34c26dfc67d44bc39` |
| `虚拟团队/流转/附件-C1-zb_cnt_30d预注册名册-守门人.json` | 1375 | 1798808254 | `495859f555184501cedfc76ae306d908` |
| `data/trials_ledger.json` | 2633 | 1798806278 | `8d92a57f9b92ae3a32f86b1cc101c844` |
| `data/sldev071/c1_screen.json` | 10682 | 1798815214 | `2ccee40b2105a7fef54f1aac083614be` |
| `data/sldev071/c1_cells.csv` | 826 | 1798815214 | `9e22576602b4e38a6411e3c47c9e90d5` |
| `data/sldev071/c1_report.md` | 3184 | 1798815214 | `9f1439bd3e87358f264a120aeb106881` |
| `data/sldev071/calibration.json` | 2966 | 1798815114 | `93d4101b7dd3e4884a39607f579ed122` |
| `data/sldev071/probes.json` | 2844 | 1798815254 | `59c511e9dd87e75b780c59fe01432f34` |
| `data/sldev071/zb_probe.json` | 3545 | 1798815226 | `a572b5112aad477d18cad91410c8157a` |

> 注：`data/sldev071/` 产物 mtime 随亲跑/复跑刷新，**以内容 MD5 与确定性为准**；QA 独立复跑后 mtime 变化不算不符。

## §三 复核纪律

1. **纯只读**：只在 `.worktrees/SL-QA-171` 独立 worktree（clean HEAD + patch）复核，不写生产库、不改现役源码、不跑 OOS、不耗试验格/R3；
2. **独立复跑**：关键命令自己跑；**输出一律存 `_evidence/SL-QA-171/`，禁止重定向覆写 outbox `SL-DEV-071.2/evidence/` 已 seal 证据文件**（前次 C12 FAIL 的根因）；
3. **逐条给证**：C1–C12 每条给 `PASS / FAIL / 不适用` + 证据（命令、rc、关键输出、产物 MD5）；
4. **结论先行**：首行 `# 复核报告：SL-DEV-071`，首段写行首 `结论：PASS / PASS_WITH_CAVEAT / FAIL`（`sign_gate` 只识别行首「结论：」，不要写「复核结论：」）；
5. **fail-closed**：任何阻塞项无法复现或与预注册不符，判 FAIL 并写明差异；不代改交付件；
6. **禁预写 DONE**：交付件写好后只跑 `seal`。

## §四 必核项（C1–C12，逐条给 PASS/FAIL + 证据）

| # | 必核项 | 复核要点 / 独立复跑方式 |
|---|---|---|
| C1 | 校准先行独立复跑 | 独立 worktree 跑 `sldev069_panel_screen.py sl1-regression`（rc=0，`all_match=true`，3/3 例）；`sldev071_c1_screen.py calibrate`（rc=0，`all_match=true`，`dedupe_ok/window_ok/no_event_excluded_ok/min_n_ok/direction_ok` 全 True） |
| C2 | IS 检验独立复跑与结论一致 | 独立跑 `screen --frozen-batch SL2-C1-01 --frozen-m-cum 643 --frozen-combo-cells 84 --frozen-factor-cells 1 --frozen-m 728`（rc=0）；确认 `passed=false / rejected=true`（0/1），逐门 `G1=False、G2=True、G3=False、G4=None(诊断)、G5/G6/G7=True`；`metrics`（|IC|=0.012807、ICIR_ann=0.934316、t_eff=1.312041、p_bonf=0.189506）；两次复跑产物 MD5 一致 |
| C3 | 预注册边界冻结核验 | 唯一 1 格 `zb_cnt_30d`、源 `stock_zhaaban`（炸板轴）、窗口 `[rb-29, rb]` 含端点、同日同码去重计 1、无事件票不入截面、与 PIT 名册交集后 `MIN_N=30`、`H=5`、方向 `negative`、检验正向等价 `F=-count`、`flip_allowed=false`；无 C-2/C-1b/第二格/翻向格 |
| C4 | 多重检验分母与 154 披露 | `m_cum=643` + 组合层 84 + 本批 1 = `m=728`；`α_Bonf=6.868131868e-5`（z≈3.9808）；154 披露 `m=644 / α'=7.763975155e-5`（z≈3.9516）并列，主判以 728 为准；无第三套分母/α；CLI 冻结参数缺失/篡改 fail-closed |
| C5 | 因子构造正确性抽核 | `zb_probe` 逐锚点 `mismatches=0`（dedupe/window/no_event/min_n/direction 全 True）；无前视；统计口径 `rows=3,189,586 dates=620 signal_dates=493 zhaaban_events=13,877` 可复现 |
| C6 | 负例与 fail-closed | 核 `A5b NEG_FAIL_CLOSED_OK` 与 `tests/test_sldev071_c1.py`（8 passed）：缺预注册/名册/账本、冻结 MD5 不符、翻向、空截面、样本不足等负例均拒跑 |
| C7 | 红线 R1–R6 | R1 无前视；R2 PIT 双表/停牌/ST/流动性过滤沿用 069.4；R3 无 OOS（`writes_tables=[]`）；R4 不写库（只读 URI、写 SQL 0 处）；R5 复权口径无第三套；R6 冻结件/账本不被改（MD5 核对）；`data/` 不入 git |
| C8 | 口径沿用 069.4 探针 | 独立跑 `probes`（`pit-probe`/`adj-probe`/`align-a4`）三项 `pass=True` |
| C9 | 数据口径声明 | 核「数据口径声明」：只读 URI、按日期范围查询（禁全表扫/禁 `count(*)`）、PIT 双表口径、`stock_zhaaban` 去重口径、样本区间、无未来函数；与实跑一致 |
| C10 | 指标来源声明 | 核「指标来源声明」：`zb_cnt_30d` 为仓库内 `stock_zhaaban` 只读构造，无外部源；`positive_equivalent_F` 仅方向等价展示，不改主方向 |
| C11 | 未成交·未执行记录声明 | 核「未成交·未执行记录声明」：未翻向、未加格、未做 OOS、未耗 R3；C-2/C-1b 未执行；组合层 84 仅为分母补计；`data/sldev071/` 不入 git |
| C12 | 交付件形式与完整性（重点复核 attempt 1 阻塞项） | 核三必答字面齐全；`## Evidence Matrix` 标题精确、七列（首列 `E 项`）、15 行（解释器 + E1–E15）逐行 size/MD5 与 outbox `SL-DEV-071.2/evidence/` 实物复算一致（特别 E3 行 `A1c.txt` 191 B / MD5 `73f6599eb47eb82000816b180c0beb46`）；解释器行 3.14.x；patch 仅 3 个新文件且不改既有引擎/冻结常量；DONE 由 `seal` 生成；attempt 2 与 attempt 1 的差异仅限证据链（口径/结论/三必答/m=728/α 未改）；账本未提前写回（流程预期） |

## §五 复核报告要求（`复核报告-SL-QA-171-独立复核-SL-DEV-071-attempt2-测试质量.md`）

1. 首行：`# 复核报告：SL-DEV-071`；首段行首写 `结论：PASS / PASS_WITH_CAVEAT / FAIL`（不要加「复核」前缀）；
2. 逐条 C1–C12 表格：`# | 必核项 | 结论 | 证据（命令/rc/输出摘录/产物 MD5）`；
3. 独立复跑清单（实际执行命令与 rc），产物存 `_evidence/SL-QA-171/`；
4. 如判 FAIL：列阻塞项、复现步骤、期望 vs 实际、影响范围；不代改交付件；
5. 三必答声明 + `## Evidence Matrix`（由 `delivery_selfcheck.py` / `evidence_gen.py` 生成，禁止手写数值）；
6. 结论只评本单 attempt 2：`SL-DEV-071` C-1 1 格 IS 检验执行；`m_cum` 写回属最终结案后动作。

## §六 产出与落盘

- 交付物目录：`虚拟团队/流转/_queue/outbox/SL-QA-171.1/`（复核报告 + `_evidence/SL-QA-171/`），并同步流转根同名件；
- 盖章：`queue_ticket.py seal`（不得预写 `DONE_<tid>.md`）；
- 回合：复核报告完成后由守门人收件并结案评审（`SL-504`），结案签字归守门人（`sign close --who gk`，05 §十五.10）；通过后 `SL-DEV-071`、`SL-QA-170`、`SL-QA-171` 同签结案。

---

*策略线守门人 · 2027-01-01 · SL-504*
