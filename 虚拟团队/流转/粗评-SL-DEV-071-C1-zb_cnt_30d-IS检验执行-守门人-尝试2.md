# 粗评：SL-DEV-071 · C-1 zb_cnt_30d IS 检验执行（attempt 2 返工）· 守门人

> **单号**：SL-DEV-071（#5105，策略线）｜**承接角色**：开发（dev）｜**被评交付**：attempt 2 `SL-DEV-071.2`（`交付-SL-DEV-071-C1-zb_cnt_30d-IS检验执行-开发.md`）
> **回合**：SL-504（2027-01-01）｜**受理**：守门人 `sign accept` 通过｜**粗评结论**：**PASS**
> **亲跑留痕**：`虚拟团队/流转/_evidence/SL-504-SL-DEV-071-粗评亲跑-尝试2/`（15 条命令输出；**未触碰** outbox 证据文件）

## 一、受理检查

| 项 | 结果 | 证据 |
|---|---|---|
| 交付件（outbox / 流转根） | 齐备、同字节 | 14,404 B / MD5 `441ca0ef6e7f28b6358653ec9e8fe1a6`（两处一致） |
| patch（outbox / 流转根） | 同字节，仅 3 个新文件 | 47,252 B / MD5 `4de0b30c4ce7a27242c0d33eb1270195` |
| DONE / manifest | `seal` 生成（非预写） | `DONE_SL-DEV-071.md` 251 B / MD5 `5e2007b7aa3af686ff708ab0fec19b64` |
| Evidence Matrix | `evidence_gen:v1`，15 行（解释器 + E1–E15） | 逐行 size/MD5 与 outbox `SL-DEV-071.2/evidence/` 16 件复算 **0 行不符**；E3 行已更新为实物 `A1c.txt`（191 B / MD5 `73f6599eb47eb82000816b180c0beb46`） |
| 与 attempt 1 差异 | 仅证据路径/时间与 E3 行 MD5（及 R1 命令中 patch 路径） | `diff` 确认口径、结论、三必答、m=728/α 未改 |
| 预注册件 / 名册 / 账本 | 未变更 | 预注册 MD5 `d3b513b7e01930a34c26dfc67d44bc39`；名册 MD5 `495859f555184501cedfc76ae306d908`；`data/trials_ledger.json` 仍 `m_cum=643`（写回待最终结案） |

## 二、守门人亲跑验收命令清单（15/15 rc=0）

输出统一写入 `虚拟团队/流转/_evidence/SL-504-SL-DEV-071-粗评亲跑-尝试2/`，**未覆写 outbox 已 seal 证据**；跑后复核 outbox 证据矩阵 15 行仍逐行一致。

| 判据 | 关键输出 | rc |
|---|---|---|
| A1 | `sl1-regression` `all_match=true`（3/3） | 0 |
| A1b | `calibrate` `all_match=True dedupe_ok=True window_ok=True no_event_excluded_ok=True min_n_ok=True direction_ok=True` | 0 |
| A1c | `pytest tests/test_sldev071_c1.py -q` `8 passed` | 0 |
| A2 | rows=3,189,586 dates=620 signal_dates=493 zhaaban_events=13,877；`passed=false / rejected=true`（0/1） | 0 |
| A3 | `mismatches=0 anchors=11`，rules 全 True | 0 |
| A4a/A4b/A4c/A4 | `pit-probe` / `adj-probe` / `align-a4` 全 `pass=True` | 0 |
| A5a/A5b/A5c | `NO_WRITE_SQL_OK` / `NEG_FAIL_CLOSED_OK` / `DETERMINISTIC`（run1/run2 产物 MD5 一致） | 0 |
| R1/R2/R3 | patch 仅 3 新文件；`data/sldev071/` 清单一致；无越界/写库 | 0 |

## 三、口径与结论复核

- 分母：`m_cum=643` + 组合层补计 84 + C-1 1 = **`m=728`**，`α_Bonf=6.868131868e-5`；154 披露列 `m=644 / α'=7.763975155e-5`；无第三套口径。
- 口径：`zb_cnt_30d` 1 格、H=5、窗口 `[rb-29,rb]`、同日同码去重计 1、无事件不入截面、`MIN_N=30`、方向 `negative`、`F=-count`、`flip_allowed=false`；无 C-2/C-1b。
- 实跑结论如实报告 **0/1**（`G1=False`、`G2=True`、`G3=False`、`G4=None`、`G5/G6/G7=True`，`p_bonf=0.189506`）；无翻向/无降门槛。

## 四、R11 与遗留

1. SL-QA-170（attempt 1 复核）C1–C11 全 PASS，唯一阻塞 C12（证据矩阵 E3 行 MD5）已在 attempt 2 修正并复算一致 → 按流程另取新号派 R11 **`SL-QA-171`**。
2. R11 PASS 后：`SL-DEV-071`、`SL-QA-170`、`SL-QA-171` 同签结案（`sign close --who gk`）→ 守门人写回 `data/trials_ledger.json` `643→728`（+85）→ 之后才启 C-2 预注册/派单。

---

*策略线守门人 · 2027-01-01 · SL-504 · attempt 2 粗评 PASS*
