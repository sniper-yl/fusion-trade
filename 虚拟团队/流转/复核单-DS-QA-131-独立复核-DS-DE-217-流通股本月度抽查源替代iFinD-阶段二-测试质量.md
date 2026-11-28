# 复核单：DS-QA-131 独立复核 DS-DE-217（流通股本月度抽查源替代 iFinD · 阶段二实装）

> **复核单号**：DS-QA-131　**委托**：PM　**承接**：测试/质量（独立会话）
> **被复核**：DS-DE-217（索引 #450，P0）　**签发**：2026-11-28 12:17
> **交付件**：`流转/交付-DS-DE-217-流通股本月度抽查源替代iFinD-阶段二实装-数据工程.md`（10:20，台账 DE-202）
> **架构依据**：DS-AR-065 裁定 v2（PM-671，分档 A）
> **取证**：`data/dsde217/`（run/audit/error JSON，不入 git）
> 📌 提示词见会话正文

---

## §零 对象与交付方结论

| # | 对象 | 说明 |
|---|---|---|
| 1 | `scripts/dsde122_monthly_spotcheck.py` | +559：新增交易所官方源（深 1110 / 沪 GBJG_C）、口径守卫、精度对齐、as-of 规则；**iFinD 函数与 `--source ifind` 原样保留**；默认源切交易所 |
| 2 | `config/dsde122/exchange_source.json` | 新配置（`source_tag=exchange_official_gbjg`，纯 HTTP 无凭证） |
| 3 | `config/ifind_connector.json` | **未改** |

**交付方结论**：本机 Ubuntu 无凭证实跑 `COMPARED=9 / AUDIT=3 / NOT_RUN=0`（12/12 命中）；反例 R1-R4 按预期拒绝/留痕；零写库。

**PM 初核事实（不作结论）**：
- `run_20261128_101837.json` 实测 `n=12, COMPARED=9, AUDIT=3, NOT_RUN=0`、`data_date=2026-11-27`、`threshold=0.001`、`source_mode=exchange`；
- `config/ifind_connector.json` 无改动（git status 未列）；
- **验收条件 1「连续 2 个交易日 12/12」只完成 11-28 一次，11-30 待跑**——本次复核须带此 CAVEAT。

---

## §一 复核目的

确认 12-01 dsde122 首跑前，交易所源链路**可独立跑通、口径可比、零写库、iFinD 未切断**，并验证「同一源精度/口径差异」不会产生假 AUDIT。

---

## §二 必验点

### A. 三机械
报告 mtime 晚于本复核单；首屏「产出会话：测试/质量」；结论可复跑。

### B. 独立正向
- **B1** `python3 -m py_compile scripts/dsde122_monthly_spotcheck.py`；
- **B2** 在 `/tmp` 工作目录独立实跑：`python3 scripts/dsde122_monthly_spotcheck.py --ignore-trading-day --work-dir /tmp/dsqa131` → 核对 `counts`、`data_date`、`threshold`、`source_mode`；
- **B3** 抽 3 只样本（含 1 只 AUDIT）手工比对交易所页面值与 run json 的 `exchange_circulating_shares`；
- **B4** 核对 as-of：本地值取 `change_date <= 交易所数据日期`，不是「今天」；
- **B5** 单位：深市亿股×1e8、沪市万股×1e4，抽 2 只验算；
- **B6** 精度：深市 2 位截断逻辑生效，`raw_rel` 有留存。

### C. 反例（不得只用交付提供的 `/tmp` 产物）
- **C1** 字段换总股本（szse→`agzgb`、sse→`TOTAL_DOMESTIC_VOL`）→ 必须 `caliber_not_comparable`，不落 audit、不落 error；
- **C2** 端点不可达（`invalid.invalid`，timeout=3/retry=0）→ 12 条 NOT_RUN + `error_*.json`（`EXCHANGE_SOURCE_UNAVAILABLE`），iFinD 不动；
- **C3** `data_date` 与上次相同 → 12 条 `SKIP_NO_NEW_DISCLOSURE`，不判 AUDIT；
- **C4** 阈值：`FLAG_THRESH=0.001` 硬编码未被放宽；自造一条 >0.1% 差异必须入 audit。

### D. 兜底与边界
- **D1** iFinD 未切断：`--source ifind` 路径存在、函数未删、`config/ifind_connector.json` 未改；
- **D2** 零写库：`data/fusiontrader.db` mtime 仍 `2026-11-28 00:17:23`；无 INSERT/UPDATE；
- **D3** 未装包、未改定时器/`install_all_units.sh`、未启停服务；
- **D4** 表述合规：不得出现「双源交叉验证通过」；须写「一手单源 + 抽查」；
- **D5** 端点配置可改、无凭证硬编码（检查 `exchange_source.json` 无 token/cookie）。

### E. CAVEAT 必列（不得隐去）
- **E1** 连续 2 个交易日未满（仅 11-28；11-30 待跑）→ 验收条件 1 未闭合；
- **E2** 3 项 AUDIT 原因未回查公告原文；
- **E3** 深市 2 位亿股精度对极小市值标的的判别限制；
- **E4** 上交所 `A_UNLIMIT_VOL` 在 B 股/CDR 等极端口径未验证；
- **E5** iFinD 兜底链路未实跑（仅静态保留）。

---

## §三 必答三问

1. 12-01 首跑前，这条交易所源链路在 Ubuntu 无凭证环境下能不能稳定跑通？
2. 交易所口径与本地「巨潮-已流通股份」到底可不可比？0.1% 阈值会不会制造假 AUDIT？
3. iFinD 是否真的没被切断？有没有任何写库动作？

---

## §四 输出与边界

- 报告落 `流转/复核报告-DS-QA-131-…-测试质量.md`；
- 四档总评，每条带「命令+输出」；C1-C4 须自造并贴命令；
- **只读**：不改仓库、不写库、不启停 systemd、不 `git add`；允许 `/tmp` 工作目录与真实网络取数；
- 因 E1 未闭合，总评**不得给无条件 PASS**，最高 PASS_WITH_CAVEAT，且须单列「12-01 前必须补 11-30 第二次实跑」。

---

*PM · 2026-11-28 · PM-680 · DS-QA-131*
