# 粗评：SL-DE-157 · SL2-SB01 小批 8 格构造 · 守门人

> 策略线守门人｜2027-01-02｜台账回合 SL-518｜单号 SL-DE-157（索引 #5116）｜交付 `.1` 结论 **PASS**（A1–A6 全过；证据矩阵 6 行 E1–E6 + 解释器行，MD5 7/7 与 outbox 实物一致）｜R11 另派 `SL-QA-176`（#5118）独立复核。

## 一、封章件与受理（outbox `SL-DE-157.1`，2027-01-02 18:33 seal）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/交付-SL-DE-157-SL2小批8格构造-数据工程.md` | 8,445 | 1798886003 | `ec379925da6bee420db259e30f401557` |
| `虚拟团队/流转/_queue/outbox/SL-DE-157.1/patch-SL-DE-157-SL2小批8格构造.patch` | 42,458 | 1798886007 | `349fef0a5732f37b5013038cc52d713a` |

- 根件与 outbox 交付件同 MD5（`ec379925…`）；manifest 2/2 一致；`DONE_SL-DE-157.md` 为 `queue_ticket.py seal` 自写（无手写 DONE）。
- 首行 `# 交付：`、行首 `结论：PASS——…`（L8，未加粗）；三必答字面齐：`数据口径声明` / `指标来源声明` / `未成交·未执行记录声明`；`## Evidence Matrix` 七列含 `解释器` 行（版本只写 `3.14.10`，命令 `.venv/bin/python -c "import sys;print(sys.version)"`）；`evidence_gen --check` PASS；`interpreter_version_check` PASS。
- `sign accept` 通过（受理识别结论行 L8）。

## 二、粗评亲跑（独立目录 `_evidence/SL-518-SL-DE-157-粗评亲跑/`，未覆写 outbox 证据）

| E | 命令 | 亲跑结果 | 与 DE 证据对比 |
|---|---|---|---|
| E1 | `.venv/bin/python -V` | Python 3.14.10 | 实质一致 |
| E2 | `scripts/slde157_sb01_probe.py calibrate` | rc=0，`37/37 PASS, 0 FAIL` | 实质一致 |
| E3 | `pytest tests/test_slde157_sb01.py -q` | rc=0，18 passed | 实质一致（仅耗时行差异） |
| E4 | 读 `data/slde157/probe_profile.json` 摘要 | 主判 2020-01-01..2026-11-20 84 期；floor 8 格全 True；C-SB7 事件 21,126；C-SB4 交集 0；scale_mismatch True；deterministic True | 一致 |
| E5 | `scripts/slde157_sb01_probe.py pit-check` | rc=0，checked=500 as_of_mismatch=0 pit_pass=True（50.3s） | 一致 |
| E6 | `scripts/sldev069_panel_screen.py sl1-regression` | rc=0，`all_match=true` | 一致 |
| 加验 | `probe` 重跑（184s） | `data/slde157/probe_profile.json` MD5 `5b73206ec95c75fa860455a5b695ab4c` 前后一致（字节相同） | 确定性成立 |
| 加验 | `pit-check` 重跑（50.3s） | `data/slde157/pit_check.json` MD5 `f9cc582f4e6b3c42db2c06156c5ed922` 两次一致 | 确定性成立 |
| 加验 | `md5sum data/trials_ledger.json` | `a54e73e851c27a8443de14319318d3f8`（4,420 B，mtime 1798850546） | 未改 |
| 加验 | `md5sum` E1–E6 outbox 证据 | 7/7 与 Evidence Matrix 行的 size/mtime/MD5 一致 | 一致 |
| 加验 | 有界查询源表（只读 URI） | `stock_lhb_seat_history` 2,561,462 / 2005-01-19..2026-12-25；`stock_dzjy_detail` 221,239 / 2010-01-04..2026-12-25；`stock_tradability` 15,075,959 / 2010-01-04..2026-12-25；`stock_zhaaban` 74,645 / 2010-01-05..2026-12-25；`stock_limit_up` 231,684 / 2010-01-05..2026-12-25 | 与 G-4-4 裁定件引用数字一致 |
| 加验 | `stock_zhaaban ∩ stock_limit_up`（code+trade_date） | 0 行 | 与交付 R1 一致 |
| 加验 | patch 应用到临时目录（`patch -p1`） | rc=0；3 个文件与工作区逐字节比对：内容相同、各多 1 个末尾换行（见 R2） | — |

**粗评结论**：A1–A6 全 PASS，**粗评 PASS**。`sign review` 通过。

## 三、A1–A6 逐项

- **A1**：`calibrate` 37/37 PASS；`pytest` 18 passed（亲跑复现）。PASS
- **A2**：`pit-check` 500 抽样 `as_of_mismatch=0`，`pit_pass=True`（亲跑复现）。PASS
- **A3**：构造器源码无 `sqlite3` 连接（纯函数，只读输入 DataFrame）；probe 仅 `sqlite3.connect("file:...?mode=ro&immutable=1")`，`INSERT` 仅出现在 `:memory:` 夹具；`hm_map`/`seat_label_dict`/`seat_alias` 零引用；未访问分钟线库；`sl1-regression` `all_match=true`；源表在位（亲跑有界查询与裁定件一致）。PASS（见 R1）
- **A4**：主判 84 期 8 格 `included=1` 且窗内有效值票数 ≥50 期数均 84/84 ≥60；C-SB7 事件 21,126 ≥60；全史 204 期并列披露。PASS
- **A5**：`evidence_gen --check` PASS；probe 二次重跑 `probe_profile.json` 字节一致；`pit_check.json` 二次重跑字节一致；E1–E6 mtime/size/MD5 7/7 一致。PASS
- **A6**：首行/结论行/三必答/七列矩阵/解释器行（3.14.10）齐；patch 可在干净目录 `patch -p1` 应用；未预写 DONE（seal 自写）；新增 3 文件为 untracked（结案时由守门人点名 `git add`）。PASS（见 R2、R3）

## 四、非阻塞观察（记录不阻塞，R11 可复核）

- **R1（A3 证据指针不精确）**：交付件 A3 行「源表行数/日期范围：见交付件与 `data/slde157/probe_profile.json`」，但交付件正文未列行数、`probe_profile.json` 键中也无源表行数。守门人已用有界查询核实 5 张源表行数/日期范围与 G-4-4 裁定件一致（见 §二 加验行）。**非阻塞**：实质已核实，仅为证据指针不准。
- **R2（patch 与工作区差 1 字节/文件）**：patch 应用到临时目录后 3 个文件各比工作区多 1 个末尾换行（`sl2sb01_cells.py` 12,595 vs 12,594；`slde157_sb01_probe.py` 16,816 vs 16,815；`test_slde157_sb01.py` 11,538 vs 11,537），其余逐字节一致。**非阻塞**：工作区文件是实际交付物，patch 为记录件；结案以工作区为准并如实披露。
- **R3（C-SB7 尺度不符，守门人待裁）**：库内 `stock_dzjy_detail.premium_rate` 为小数（|x|≤0.917，亲跑复核 maxabs=0.7604 于有效行），冻结公式 `factor_value − premium_rate/100` 假设百分数口径；DE 严格按冻结公式实现并 fail-closed 报告（禁静默换公式）。**处置**：守门人在派 `SL-DEV-074`（#5117，暂缓）前裁定——按冻结口径照跑，或另立改口径单（预注册修订 + 名册 v1.1 + 重指纹），不得静默换公式。
- **R4（交付基线措辞）**：交付件称基线 `master@cb1697e2…`（tree=dirty），当前 HEAD 已前移至 `ac2d72a8`（PM 他单），不影响本单核验。

## 五、红线与边界

- 零写库、零写 `data/trials_ledger.json`（m=731 不动）；未改 outbox 证据与 DE 证据原件；粗评亲跑输出与重跑均在 `_evidence/SL-518-SL-DE-157-粗评亲跑/`；未提交代码（结案时点名 add）。
- R11 另派 `SL-QA-176`（#5118，测试/质量），复核要点：E1–E6 独立复跑、矩阵 MD5 复核、A4 样本底抽核、只读零写库审计、C-SB7 尺度 fail-closed 复核、C1–C12 合规。
