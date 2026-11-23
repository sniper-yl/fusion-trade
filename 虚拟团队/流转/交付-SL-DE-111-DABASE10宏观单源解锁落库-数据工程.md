# 交付 · SL-DE-111 · DA-BASE-10 宏观单源解锁 validation 落库（数据工程）

> **单号**：SL-DE-111（策略线数据工程段）
> **性质**：执行落库——按守门人真实裁定 `裁定-SL-204-DABASE10宏观单源解锁validation-守门人.md` §三逐字段照做，不重新裁定、不改口径、不判 gate
> **承接角色**：数据工程（真独立会话，非子代理）
> **执行时间**：2026-11-20 16:1x
> **前置**：数据工程先前对口头号 PM-390 的三点拒绝（依据错/解锁权/akshare 与实测不符）已被 SL-204 全部采纳并纠正——现依据合法（守门人行使 validation 解锁职权）、source 已纠正为实测「中债+统计局」、ruling 为真实裁定号 SL-204

---

## 一、落库结果（台账 idx44 DA-BASE-10）

| 字段 | 改前 | 改后（SL-204 §三） |
|---|---|---|
| status | blocked | **active** |
| health | blocked | **ok** |
| admission | （无/None） | **admitted（单源）** |
| source | akshare（派单误写值，未落库） | **中债(chinabond_10y)+国家统计局(nbs_cpi/nbs_pmi)**（实测值） |
| anchor | kind=none | **kind=table / macro_indicator / 5121 行**（chinabond_10y 4217 行 2010-01-04~2026-11-18 + nbs_cpi 452 行 + nbs_pmi 452 行各 2008-02-15~2026-11-15；as_of/value 零 NULL；as_of=2026-11-20） |
| last_verified | 2026-11-09 | **2026-11-20** |
| ruling | （无） | 追加 **SL-204** 真实裁定号 + 误引 SL-198/误写 akshare 已更正注记 |

**写盘前独立复核实测**（`mode=ro`，16:1x）：`macro_indicator` 5,121 行；chinabond_10y 4,217 / nbs_cpi 452 / nbs_pmi 452（CPI/PMI 各 226 期 × value+同比 双列口径由表内实数验证）；三组 as_of/value 均零 NULL——与 SL-204 §1.1 逐项一致后方落库。

## 二、字节级验证与留痕（DS-DE-008 精神）

| 项 | 值 |
|---|---|
| 备份 | `data/slde111/资产台账_backup_slde111_20261120_161206.json`（md5=改前 `39c4fd25ca9bd544d1ba3e8166e9ca97`） |
| diff 留痕 | `data/slde111/diff_slde111_ledger_20261120_161206.json`（before/after 全字段 + 断言结果） |
| 改后 md5 | `b397f0dbbae7aea0367f9d99e29bad49`（记录 `data/slde111/md5_after_20261120_161206.txt`） |
| 改动范围断言 | `changed_idx==[44]` ✅ 其余 58 条零改动；顶层键（meta 等）零改动 ✅ |
| 格式保真 | indent=1 + CRLF + ensure_ascii=False，round-trip 实测字节级一致（写盘前自检 `round-trip equal: True`） |
| 落库脚本 | `scripts/slde111_dabase10_unlock.py`（dry-run→apply 两步，断言内建：idx44=data_id 校验、仅单条变化、source 无 akshare、无"双源交叉验证通过"字样） |

## 三、验收对账（派单 §五逐项）

| # | 验收项 | 实测 | 判定 |
|---|---|---|---|
| 1 | status=active、health=ok、admission=admitted | 重读 idx44 三字段一致 | ✅ |
| 2 | source=中债+统计局、禁写 akshare | `"中债(chinabond_10y)+国家统计局(nbs_cpi/nbs_pmi)"`，全文无 akshare | ✅ |
| 3 | anchor 补 macro_indicator 5121 行 | kind=table/rows=5121+分源行数与覆盖起止 | ✅ |
| 4 | last_verified=2026-11-20、ruling 含 SL-204 | 均一致；ruling 无独立 SL-198 引用（仅"误引已更正"注记） | ✅ |
| 5 | 其余条目 diff 零变化 | 断言 `changed==[44]` 通过 | ✅ |

## 四、零越权声明

- **仅改台账 JSON idx44 一条**；registry DA-BASE-10 行本单未动（SL-204 §四：系统线 exhibit 已签，本单仅策略线 validation，归台账）。
- **未写生产库**：`fusiontrader.db` 全程 `mode=ro`，mtime 保持 14:17（早于本单）；`macro_indicator` 已存在未重建未动数。
- source/ruling 一律实测值/真实裁定号（R1）；禁写「双源交叉验证通过」（PM-088，事实型宏观单源）——落库文本已断言不含该字样。
- 不改 `src/`、不判 gate（仍 0/23）、不触 OOS、不起子代理、不创建/修改任何 `复核报告-*.md`（R11）。
- 造假事件产物目录与本单无关，未引用。

## 五、复跑取证命令

```bash
PY="C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe"
# ① idx44 六字段
$PY -c "import json;a=json.load(open('data/底座-数据资产台账.json',encoding='utf-8'))['assets'][44];print(a['status'],a['health'],a['admission'],a['source'],a['anchor']['rows'],a['last_verified'])"
# ② 仅一条变化（备份 vs 现文件逐条 diff）
$PY -c "import json;b=json.load(open('data/slde111/资产台账_backup_slde111_20261120_161206.json',encoding='utf-8'));a=json.load(open('data/底座-数据资产台账.json',encoding='utf-8'));print([i for i in range(59) if json.dumps(b['assets'][i],sort_keys=True)!=json.dumps(a['assets'][i],sort_keys=True)])"
# ③ 生产库未写：mtime 应仍为 11-20 14:17
ls -la data/fusiontrader.db
# ④ macro_indicator 独立复数（mode=ro）
$PY -c "import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True);print(c.execute('SELECT source_tag,COUNT(*) FROM macro_indicator GROUP BY source_tag').fetchall())"
```

## 六、依据链

`派单-SL-DE-111` §二/§五/§六；`裁定-SL-204` §三（改动内容）/§四（越权边界——validation 解锁职权归守门人、本单为执行非裁定）；生产库 `macro_indicator` mode=ro 实测（5121 行分源计数、零 NULL）；台账 DE-129 回合；`01-红线与约束.md` R1/R5/R7/R11；PM-088；DS-DE-008 备份→diff→md5 范式；`slde109_dacmn14_readmit.py` 既定字节保真范式（indent=1+CRLF）。

---

*数据工程（独立执行会话）· 2026-11-20 16:1x · SL-DE-111 交付 · 台账 DE-129*
