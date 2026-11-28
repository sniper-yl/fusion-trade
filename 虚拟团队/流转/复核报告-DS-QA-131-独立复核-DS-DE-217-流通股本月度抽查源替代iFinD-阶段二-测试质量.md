# 复核报告：DS-QA-131 独立复核 DS-DE-217（流通股本月度抽查源替代 iFinD · 阶段二实装）

```
【复核报告】
产出会话：测试/质量（独立会话，首次）
复核对象：DS-DE-217（索引 #450，交付 DE-202，2026-11-28 10:20）
对应复核单：复核单-DS-QA-131-独立复核-DS-DE-217-流通股本月度抽查源替代iFinD-阶段二-测试质量.md（PM-680，12:17 签发）
本报告 mtime：见 §一.1（晚于复核单）
复核范围：复核单 §二 A–E + §三 必答三问；按用户要求，因 E1 未闭合，总评最高 PASS_WITH_CAVEAT
```

---

## 〇、结论摘要（先行）

**总评：PASS_WITH_CAVEAT（放行，附 12-01 前置条件）。红线触碰 0 条；本轮仅第 1 个交易日，验收条件 1「连续 2 个交易日」未闭合。**

| 项 | 结果 | 分层 |
|---|---|---|
| 交易所源链路可跑通（无凭证 / 纯 stdlib） | **成立**：我独立实跑 `COMPARED=9 / AUDIT=3 / NOT_RUN=0`，`data_date=2026-11-27`、`threshold=0.001`、`source_mode=exchange` | 事实 |
| 口径可比（字段守卫/单位/as-of/截断） | **成立**：12 只原始值直连页面复核一致；as-of 无越界 | 事实 |
| 反例 C1–C4 | C1/C2/C3 **全过**；C4 阈值未放宽，但发现「源头 2 位截断可掩蔽 <0.005 亿差异」→ **CAVEAT-2** | 事实 |
| iFinD 未切断 / 零写库 | **成立**：`ifind_call` 与 `--source ifind` 保留、`ifind_connector.json` 未改；DB mtime 仍 `00:17:23`、源码无写语句 | 事实 |
| **E1 连续 2 个交易日** | **未闭合**：仅 11-28（周六）第 1 次；11-30（周一，交易日）待跑 | 事实（缺口） |

---

## 一、A 三机械

### 1. mtime 时序

本报告首次落盘 **2026-11-28 12:48:56**（`ls` 实测，后续校订仅顺延），晚于复核单 12:17 签发。

### 2. 首屏署名

首屏已写「产出会话：测试/质量（独立会话，首次）」+ 复核对象 + 对应复核单；无代写。

### 3. 可复跑证据

- `python3 -m py_compile scripts/dsde122_monthly_spotcheck.py` → EXIT=0；
- 独立实跑目录 `/tmp/dsqa131`（首跑）、`/tmp/dsqa131/r1`、`/tmp/dsqa131/r2`（C1/C2）；
- 反例配置 `/tmp/dsqa131/cfg_r1.json`、`cfg_r2.json`（构造方式见 §三，可原地重建）；
- 直连交易所取原始值（§二 B3），未使用交付方 /tmp 产物。

---

## 二、B 独立正向

### B1 编译

```bash
$ python3 -m py_compile scripts/dsde122_monthly_spotcheck.py; echo EXIT=$?
EXIT=0
```

### B2 独立实跑（/tmp 工作目录，未用交付产物）

```bash
$ python3 scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --work-dir /tmp/dsqa131
RUN 落 run_20261128_124714.json  COMPARED=9 AUDIT=3 NOT_RUN=0 SKIP_NO_NEW=0
AUDIT 落 audit_20261128_124714.json（3 项，人工按留痕处理）
RUN_EXIT=0
```

run json 关键字段（我自己的产物）：

```
source_mode=exchange  source_tag=exchange_official_gbjg  data_date=2026-11-27
threshold=0.001  counts={'COMPARED':9,'AUDIT':3,'NOT_RUN':0,'SKIP_NO_NEW_DISCLOSURE':0}
```

与交付 `run_20261128_101837.json` 一致，非引用交付结论。

### B3 抽 3 只（含 1 只 AUDIT）直连页面 vs run json

```bash
$ curl -H 'Referer: https://www.szse.cn/...' '...CATALOGID=1110...txtDMorJC=001400'
2026-11-27   {'agdm':'001400','agzgb':'0.84','agltgb':'0.35'}
$ curl -H 'Referer: https://www.sse.com.cn/' '...COMPANY_CODE=603035'
{'TRADE_DATE':'20261127','A_UNLIMIT_VOL':'36634.71','TOTAL_DOMESTIC_VOL':'36634.71'}
$ curl ... COMPANY_CODE=688237
{'TRADE_DATE':'20261127','A_UNLIMIT_VOL':'8996.22','TOTAL_DOMESTIC_VOL':'8996.22'}
```

| 标的 | 页面原始值 | 换算后 | run json `exchange_circulating_shares` | 判定 |
|---|---|---|---|---|
| sz.001400（AUDIT） | 0.35 亿股 | 35,000,000 | 35,000,000 | 一致 |
| sh.603035（COMPARED） | 36,634.71 万股 | 366,347,100 | 366,347,100 | 一致 |
| sh.688237（AUDIT） | 8,996.22 万股 | 89,962,200 | 89,962,200 | 一致 |

### B4 as-of 对齐

```bash
查询：每个结果行 local_as_of <= data_date
as-of 越界行: []
sz.001400 本地 (32,214,000, '2026-06-30')；sh.603035 (366,347,080, '2026-06-30')；sh.688237 (89,681,952, '2026-06-30')
```

代码 [local_circ_shares L379-384](file:///home/super/workbuddy/fusion-trade/scripts/dsde122_monthly_spotcheck.py#L379-L384) 使用 `change_date<=as_of`，主流程 [L583](file:///home/super/workbuddy/fusion-trade/scripts/dsde122_monthly_spotcheck.py#L583) 传 `run_data_date`（交易所数据日期），非"今天"。✅

### B5 单位

- 深市 8.58 亿股 ×1e8 = 858,000,000（run json `local=858,201,358`，`exchange=858,000,000`）✅
- 沪市 36,634.71 万股 ×1e4 = 366,347,100（run json 一致）✅

### B6 精度截断与留痕

```python
m._quantize_trunc(3.9459, 2) -> 3.94     # 截断非四舍五入
m._quantize_trunc(3.99, 2)   -> 3.99
```

run json 同时保留 `rel`（量化后）与 `raw_rel`（未截断），如 sz.002540：`rel=0.0, raw_rel=0.000235`。✅

---

## 三、C 自造反例（不使用交付方 /tmp 产物）

### C1 字段换总股本 → `caliber_not_comparable`

```bash
$ # /tmp/dsqa131/cfg_r1.json：szse.field_shares=agzgb, sse.field_shares=TOTAL_DOMESTIC_VOL
$ python3 scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --config /tmp/dsqa131/cfg_r1.json --work-dir /tmp/dsqa131/r1
COMPARED=0 AUDIT=0 NOT_RUN=12 SKIP_NO_NEW=0
r1 目录：run_20261128_124743.json、last_data_date.json   ← 无 audit_/error_
counts={'COMPARED':0,'AUDIT':0,'NOT_RUN':12,...}  reasons={'caliber_not_comparable'}
```

✅ 不落 audit、不落 error。

### C2 端点不可达 → 12 NOT_RUN + `EXCHANGE_SOURCE_UNAVAILABLE`

```bash
$ # cfg_r2.json：两端点 https://invalid.invalid/x，timeout_sec=3，retry=0
COMPARED=0 AUDIT=0 NOT_RUN=12 SKIP_NO_NEW=0
r2 目录：run_*.json、error_20261128_124749.json
error.kind = EXCHANGE_SOURCE_UNAVAILABLE；run reasons={'endpoint_error'}
```

✅ iFinD 未动（见 D1）。

### C3 `data_date` 与上次相同 → 12 SKIP

```bash
$ python3 ... --ignore-trading-day --work-dir /tmp/dsqa131        # 第 2 次（last=2026-11-27）
RUN 落 run_20261128_124751.json  COMPARED=0 AUDIT=0 NOT_RUN=0 SKIP_NO_NEW=12
```

✅ 不判 AUDIT。

### C4 阈值 0.001 硬编码 + >0.1% 差异入 audit（含一处新发现）

```python
FLAG_THRESH = 0.001        # 源码 L67，配置文件无 threshold 键（grep 计数 0）
# 补测：ext 8.58亿 vs local 8.62亿（0.47%）
compare_one(...) -> AUDIT, rel=0.004662, audit=True
# 压力探测：ext 1.00亿(100,000,000) vs local 1.002亿(100,200,000)（raw 0.2%）
compare_one(...) -> COMPARED, rel=0.0, raw_rel=0.002, audit=False
```

- 阈值未放宽 ✅；对能穿透 2 位量化的差异（0.47%）正常入 audit ✅；
- **但**：`_quantize_trunc` 先把本地按交易所展示位数（深市 2 位亿股）截断，导致 **|Δ| < 0.005 亿股一律 rel=0 → COMPARED**，即使原始差异 0.2%（如 1 亿流通股时）。该现象与交付 E3 所述"极小市值标的精度限制"同源，但表述偏窄（1 亿股并非极小市值，差异被量化吞掉），且复核单 C4「>0.1% 必 audit」在**字面意义上不成立** → **CAVEAT-2**。

---

## 四、D 兜底与边界

| # | 检查 | 证据 | 判定 |
|---|---|---|---|
| D1 | iFinD 未切断 | `grep -c 'def ifind_call'` → 1；`--source` choices 含 `ifind`（L439/L471/L479）；`git status -- config/ifind_connector.json` → 空 | ✅ |
| D2 | 零写库 | `grep -nE 'INSERT|UPDATE |DELETE|commit\(\)'` → 空；`stat data/fusiontrader.db` → `4045877248 2026-11-28 00:17:23` | ✅ |
| D3 | 未装包/未动定时器 | 实跑仅用系统 `python3` + stdlib（urllib/sqlite3），未 `pip install`；`git status -- scripts/systemd/ scripts/install_all_units.sh config/monitor_tasks.yaml` → 空；未启停任何服务 | ✅ |
| D4 | 表述合规 | 全文仅出现一次「双源」，且为**禁止性表述**（"禁写双源交叉验证通过"）；通篇「一手单源 + 抽查」 | ✅ |
| D5 | 端点可配、无凭证 | `exchange_source.json` 含 url/fixed_params/referer/field 规则；`grep -icE 'token\|cookie\|secret\|password\|api[_-]?key'` → 0；`--config` 可替换端点 | ✅ |

---

## 五、E CAVEAT 逐项核对

| # | 交付是否明列 | 复核确认 |
|---|---|---|
| E1 连续 2 交易日未满 | 是（§三 条件 1、§六.1） | **成立，且为最高优先缺口**，见 §七 |
| E2 3 项 AUDIT 未回查公告 | 是（§五、§六.4） | 成立；我仅能复核到 local/as-of 与 raw 值，公告原文未查 → 仍开放 |
| E3 深市 2 位精度限制 | 是（§六.2） | 成立，但**表述需细化/加强**（见 CAVEAT-2：量化粒度 0.01 亿，非仅"极小市值"） |
| E4 沪市 `A_UNLIMIT_VOL` 极端口径未验证 | 是（§六.3） | 成立（样本 12 只无 B 股/CDR） |
| E5 iFinD 兜底未实跑 | 是（§六.5） | 成立（静态保留，未实跑） |

---

## 六、必答三问

1. **12-01 首跑前能否稳定跑通？**
   → **单日可跑通**：本回合独立实跑 2 次（首跑 9/3/0、二次 12 SKIP）+ 编译通过，全程无凭证、无第三方包、无代理依赖。**但"稳定"仅证到 1 个交易日**；11-30（交易日）第 2 次实跑是闭合条件 1 的硬前置，未完成前不得称"连续稳定"。
2. **交易所口径与本地「巨潮-已流通股份」可不可比？0.1% 会不会制造假 AUDIT？**
   → **可比**：字段守卫强制 `required_field`（agltgb / A_UNLIMIT_VOL），沪市加 `A_UNLIMIT_VOL<=TOTAL_DOMESTIC_VOL` 语义校验，单位与 as-of 均对齐；**假 AUDIT 已由同位数截断抑制**（002540 raw_rel 0.0235% 判 COMPARED）。反向代价是**漏报**：<0.005 亿股的差异被量化吞掉（CAVEAT-2），属已知边界、需在 E3 写清并给出有效判别下限。
3. **iFinD 是否真没切断？有没有写库？**
   → **未切断**：`ifind_call` 保留、`--source ifind` 分支可达、`config/ifind_connector.json` 未改（git status 空）。**零写库**：DB mtime 仍 `00:17:23`、源码无 INSERT/UPDATE/DELETE/commit、未拉数入库。

---

## 七、12-01 前必须补跑（单列，硬前置）

| # | 要求 | 通过标准 | 责任 |
|---|---|---|---|
| P-1 | **11-30（周一，交易日；日历 `is_open=1`）第二次实跑** | 12/12 取数成功（NOT_RUN=0），`data_date` 更新为 11-30 交易日对应披露日；产出新 `run_/audit_` | 数据工程 |
| P-2 | 若 11-30 命中 12/12，方可宣称验收条件 1「连续 2 个交易日 12/12」闭合；否则维持「单日通过」 | — | PM 验收 |
| P-3 | 建议同时记录第二次运行的 `suppressed/失败原因`（若有），避免单日样本误判稳定性 | — | 数据工程 |

> 未完成 P-1 前，本单**不得**升级为无条件 PASS，也不得据此退役 iFinD。

---

## 八、红线与约束

| 红线 | 判定 | 依据 |
|---|---|---|
| R1 禁造数 | 通过 | 反例仅 /tmp；未写库；未回填 |
| R2/R3/R6/R8/R9/R10 | 不适用 | 无回测/策略/因子/开仓 |
| R4 指标共用 | 通过（未触） | 未改 `indicators/`、未改 `daily_market_cap` 口径 |
| R5 双管线 | 不适用 | 单管线期 |
| R7 更正注记 | 通过 | 本单未改既有结论；建议按 CAVEAT-2 追加注记（不删原文） |
| R11 独立复核 | 通过 | 本报告由测试/质量独立产出 |
| R11.1 三要素+mtime | 通过 | 见 §一 |
| R12 | 不适用 | 系统线 `DS-DE-217` |

| 约束 | 判定 |
|---|---|
| C1 技术栈 | 符合（纯 stdlib urllib/sqlite3，无新增依赖） |
| C2 存储口径 | 符合（只读 SQLite） |
| C3/C4/C5/C6 | 不适用 |
| C7 降级显式告知 | 符合（NOT_RUN/SKIP/AUDIT 三分状态留痕） |
| C8 依赖 | 符合 |

**数据抽查 / 指标抽查 / 口径校验抽查**：本单无新落库数据、无指标重算 → 三项不适用；替代为 §二 B3（3 只原始值直连比对）+ §二 B4（as-of）+ §二 B5（单位）。

---

## 九、观察项（不阻断）

- **O-1** 上交所返回的 `COMPANY_CODE` 字段为 `None`（我直连样本所见），脚本按 `TRADE_DATE` 与首行取值仍正确；若未来返回多行，[L200-201](file:///home/super/workbuddy/fusion-trade/scripts/dsde122_monthly_spotcheck.py#L200-L201) 的 `field_code` 过滤会因 `None` 失配——当前 12 只均为单行，暂不影响，建议回归时留意。
- **O-2** `raw_rel` 已留痕但未设独立告警阈值（如 raw_rel>1% 而量化 rel=0 时可提示"精度不可判"），可作为后续改进。
- **O-3** 深市 `agzgb=0.84` 与本地总股本一致的判断依赖交付 §五手工描述，未在 run json 中留痕（不影响本单结论）。
- **O-4** 我实跑使用系统 `python3`（与交付同），未验证其他解释器版本兼容性。

---

## 十、边界自证

- 未改代码/配置/库；未拉数入库；未安装任何包；未启停 systemd；未 `git add`/`commit`/`push`；未创建或修改他人复核报告。
- 只读/临时动作：py_compile 生成的 `scripts/__pycache__/dsde122_monthly_spotcheck.cpython-310.pyc` 已即时删除（仓库零残留）；实跑产物全部落 `/tmp/dsqa131/**`；直连交易所仅 GET 取原始值，未落库。
- 新增文件仅本报告 + 台账追加。

**结论：PASS_WITH_CAVEAT** —— 交易所源链路单日跑通、口径可比、零写库、iFinD 未切断；**验收条件 1 未闭合**，11-30 第二次实跑（P-1）为 12-01 首跑前的硬前置；另须按 CAVEAT-2 细化深市精度边界表述。

---

*测试/质量 · 2026-11-28 · DS-QA-131 · PASS_WITH_CAVEAT · 红线 0 · 前置：11-30 第二次 12/12 实跑 · CAVEAT：E1 未闭合 / 量化粒度掩蔽 / E2·E4·E5 开放*
