---
conflict:
  writes_tables: []
  reads_tables: [stock_lhb_seat_history, stock_dzjy_detail, stock_dzjy_factor, stock_daily, stock_tradability, universe_snapshot_pit, universe_tradable_pit, stock_st_history, trade_calendar, stock_zhaaban, stock_limit_up, stock_meta]
  external_source: ""
  workspace_paths: []
  parallel_ok: false
---

# 派单：SL-QA-176 · R11 独立复核 SL-DE-157（SL2-SB01 小批 8 格构造）

> **单号**：SL-QA-176　**索引**：#5118　**台账回合**：SL-518
> **派发角色**：策略线守门人　**承接角色**：测试/质量（QA）
> **任务性质**：R11 独立复核（**只读复跑 + 矩阵 MD5 复核 + 样本底抽核 + 只读零写库审计 + C1–C12 合规**；不改代码、不写库、不占 dev 通道）
> **优先级**：P1　**立单时间**：2027-01-02
> **状态：已派发（守门人 SL-518，2027-01-02）**
> **父单**：SL-DE-157（#5116，SL2-SB01 小批 8 格构造 · 数据工程，粗评 PASS）
>
> **批准链**：用户 2027-01-02 微信交办（SL-NEXT-PREREG-SMALLBATCH）；前置已结案：SL-AR-044
> **父单派单**：`虚拟团队/流转/派单-SL-DE-157-SL2小批8格构造-数据工程.md`

---

## 〇、G-4 冻结指纹（执行前逐行核对）

| 文件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-SL-DE-157-SL2小批8格构造-数据工程.md` | 8445 | 1798886003 | `ec379925da6bee420db259e30f401557` |
| `虚拟团队/流转/_queue/outbox/SL-DE-157.1/patch-SL-DE-157-SL2小批8格构造.patch` | 42458 | 1798886007 | `349fef0a5732f37b5013038cc52d713a` |
| `虚拟团队/流转/预注册-SL2小批8格过筛冻结-守门人.md` | 9415 | 1798884421 | `2d36b31ea62b92c897a9bb56706bd9e2` |
| `虚拟团队/流转/附件-SL2小批8格预注册名册-守门人.json` | 5124 | 1798884443 | `705628364f6a6a082bc188209fe0d740` |
| `data/trials_ledger.json`（trial_cells=731，**本单不得改**） | 4420 | 1798850546 | `a54e73e851c27a8443de14319318d3f8` |
| `虚拟团队/流转/粗评-SL-DE-157-SL2小批8格构造-守门人.md` | 6680 | 1798887962 | `2020049020b728326f87ec7f73294110` |

## 一、任务范围

R11 独立复核 SL-DE-157：**只读复跑 + 矩阵 MD5 复核 + 样本底抽核 + 只读零写库审计 + C1–C12 合规**。独立工作目录/证据（`data/slqa176/` 或 `_evidence/` 自建子目录），不改代码、不写库、不占 dev 通道。

**父单交付物**（受理已验 MD5）：

| 文件 | 大小 | MD5 | 说明 |
|---|---|---|---|
| `虚拟团队/流转/交付-SL-DE-157-SL2小批8格构造-数据工程.md` | 8,445 | `ec379925da6bee420db259e30f401557` | 交付件（结论 PASS；根件与 outbox 同 MD5） |
| `src/factors/sl2sb01_cells.py` | 12,594 | — | 8 格构造器（纯函数，只读输入） |
| `scripts/slde157_sb01_probe.py` | 16,815 | — | probe/画像（calibrate / probe / pit-check 子命令） |
| `tests/test_slde157_sb01.py` | 11,537 | — | 单测（18 项） |
| `data/slde157/probe_profile.json` / `pit_check.json` | — | — | 画像/PIT 产物（**勿覆写**：复核复跑输出落自建目录；若脚本默认写回 `data/slde157/`，先备份再比对） |
| `虚拟团队/流转/_queue/outbox/SL-DE-157.1/` | — | — | outbox 原件（勿改） |

**8 格**（口径唯一源 = 预注册冻结件 + 名册）：C-SB1 `lhb_broker_conc_30d`（负）/ C-SB2 `lhb_northbound_net_30d`（正）/ C-SB3 `lhb_inst_persist_60d`（正）/ C-SB4 `zhaaban_fail_share_30d`（负）/ C-SB5 `limit_down_stress_30d`（负）/ C-SB6 `dzjy_inst_buy_share_30d`（正）/ C-SB7 `dzjy_factor_divergence_30d`（负）/ C-SB8 `limit_down_open_20d`（负）；`flip_allowed=false`；m_cum 731 + 8 = m 739，`α_Bonf=6.765899864682003e-05`，154 披露 `m'=655`。

## 二、必核要点（粗评已记非阻塞观察，复核须逐条落判）

- **R1 源表行数证据指针**：交付件 A3 称「源表行数/日期范围见交付件与 `data/slde157/probe_profile.json`」，但正文与 profile 键均无源表行数。守门人粗评已用有界查询核实 5 表与裁定件一致；R11 须独立有界复测并判「实质成立 / 指针不准」。
- **R2 patch 与工作区差 1 字节/文件**：patch 应用后 3 文件各比工作区多 1 个末尾换行。R11 须核 patch 与工作区内容逐字节（除末尾换行）一致，并判是否影响交付。
- **R3 C-SB7 尺度不符（fail-closed 已报）**：`stock_dzjy_detail.premium_rate` 为小数（|x|≤1），冻结公式 `factor_value − premium_rate/100` 假设百分数口径；DE 按冻结公式实现并 fail-closed 报告。R11 须复核该事实、复核构造器未静默换公式，并确认「守门人在派 SL-DEV-074 前裁定」为流程出口（不要求本单改公式）。

## 三、验收判据

### §三-A 阻塞判据（A1–A6，全部 PASS 才放行；上限 6）

- **A1 E1–E6 独立复跑一致**：在自建目录/副本上复跑 `calibrate`（37/37 PASS）、`pytest`（18 passed）、`pit-check`（checked≥500、as_of_mismatch=0）、`sl1-regression`（all_match=true）、`probe` 摘要（84 期、8 格 floor 全 True、C-SB7 事件 21,126、C-SB4 交集 0、scale_mismatch True、deterministic True），结果与交付件与 DE 证据（outbox `evidence/E1–E6`）实质一致。
- **A2 证据矩阵 MD5 复核**：`outbox/SL-DE-157.1/evidence/E1–E6` 的 size/mtime/MD5 与交付件 `## Evidence Matrix` 行逐项一致（≥6 行全核）；`evidence_gen.py --check` 复跑 PASS；解释器行只写 `3.14.10`。
- **A3 样本底与事件底抽核**：独立抽核 ≥3 格的主判有效期票数分布（≥50 票期数 ≥60 判定）与 C-SB7 窗内有效大宗事件数（≥60）；确认 <60 fail-closed 规则在代码中实现（构造/探针源码 + 单测覆盖）。
- **A4 只读零写库审计**：构造器无 DB 连接（纯函数）；probe 仅只读 URI（`mode=ro&immutable=1` + `PRAGMA query_only=1`），写语句仅出现在 `:memory:` 夹具；未引用 `hm_map`/`seat_label_dict`/`seat_alias` 作史期身份源；未访问分钟线库；`data/trials_ledger.json` md5 复核 `a54e73e8…` 不变。
- **A5 交付形式与三必答合规**：首行 `# 交付：`、行首 `结论：`（PASS）、三必答字面齐（`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`）、七列矩阵含 `解释器` 行、`interpreter_version_check` PASS；无手写 DONE（seal 自写）；新增 3 文件为 untracked（结案点名 add）。
- **A6 C1–C12 合规 + R1–R3 逐条落判**：按 QA 复核口径输出 C1–C12 判定与 ≥8 行语义重算；对 R1/R2/R3 各给独立结论（实质成立与否、是否阻塞）。

### §三-B 反例（非阻塞，R1–R3 逐条落判）

- **R1（非阻塞）**：源表行数证据指针不精确（见 §二 R1）。
- **R2（非阻塞）**：patch 末尾换行差 1 字节（见 §二 R2）。
- **R3（非阻塞）**：C-SB7 尺度 fail-closed 报告（见 §二 R3）。

### §三-C 分级表

| 号 | 级别 | 说明 |
|---|---|---|
| A1 | 阻塞 | E1–E6 独立复跑一致 |
| A2 | 阻塞 | 证据矩阵 MD5 全核 + evidence_gen + 解释器行 |
| A3 | 阻塞 | 样本底/事件底抽核 + fail-closed 规则在代码 |
| A4 | 阻塞 | 只读零写库审计 + trials_ledger 不变 |
| A5 | 阻塞 | 交付形式 + 三必答 + 七列矩阵 + 无手写 DONE |
| A6 | 阻塞 | C1–C12 合规 + R1–R3 逐条落判 |
| R1 | 非阻塞 | 源表行数证据指针 |
| R2 | 非阻塞 | patch 末尾换行差 |
| R3 | 非阻塞 | C-SB7 尺度 fail-closed 报告 |

## 四、交付要求

- 复核报告：`虚拟团队/流转/复核报告-SL-QA-176-独立复核-SL-DE-157-SL2小批8格构造-测试质量.md`（首行 `# 复核报告：`；**行首 `结论：PASS / PASS_WITH_CAVEAT / FAIL`**）；三必答三字段字面齐；`## Evidence Matrix` 七列含 `解释器` 行（版本只写 `3.14.10`，命令用 `.venv/bin/python -V`）。
- 证据目录 `data/slqa176/`；outbox `SL-QA-176.1`；seal 只跑 `queue_ticket.py seal`，**不得预写 DONE**；`git add` 逐文件点名，禁 `git add .`/`-A`。

## 五、验收命令清单（E1–E5，复核报告须逐条实跑）

- E1：`.venv/bin/python scripts/slde157_sb01_probe.py calibrate`
- E2：`.venv/bin/python -m pytest tests/test_slde157_sb01.py -q`
- E3：`.venv/bin/python scripts/slde157_sb01_probe.py pit-check`（复核复跑前先备份 `data/slde157/pit_check.json`，复跑后比对 MD5；证据原件不覆写）
- E4：`.venv/bin/python scripts/sldev069_panel_screen.py sl1-regression`
- E5：`md5sum 虚拟团队/流转/_queue/outbox/SL-DE-157.1/evidence/E*.txt data/trials_ledger.json`（与交付件矩阵逐行比对）

## 六、红线

零写库、零改代码、零改 `data/trials_ledger.json`、零改 outbox 与 DE 证据原件；不越界改公式；结论行必须行首 `结论：`。
