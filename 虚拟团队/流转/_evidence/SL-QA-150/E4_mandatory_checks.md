# SL-QA-150 · 派单 §三 必核 1–8 逐条实测记录（复核方独立执行）

> 单号 SL-QA-150（#5072，策略线）｜被复核单 SL-DE-147（#5068，数据工程，attempt-3）
> 性质：R11 独立复核（纯只读）｜日期 2026-12-29｜执行会话：测试/质量（独立会话，首次）
> 本文件是复核报告 §一「必核项 8 条实测结果」的可追溯留档；所有数值均为复核方独立重跑 / 重算 / 空树重放所得，不采信守门人粗评与交付件自述。

## 环境与基线

- 生产库只读 URI：`file:/home/super/workbuddy/fusion-trade/data/fusiontrader.db?mode=ro&immutable=1`
- 生产库 mtime 复核前 = 复核后 = `2026-12-28 22:25:53`（复核期间零写入）
- 隔离夹具：`/tmp/slqa150_fixture`（sqlite 独立文件 + 合成 parquet），补丁重放：`/tmp/slqa150_replay`（空 git 仓库）
- 交付件：`outbox/SL-DE-147.3/交付-SL-DE-147-概念行业前视止血与快照自建-数据工程.md` 14,501 B / `c573864e8eb3ed48e82ce05010a212b1`

---

## 必核 1 · 输入校验 ✅

16 件产物 size + MD5 逐件复算：

| 件 | 派单声明 | 实算 | 结果 |
|---|---|---|---|
| 交付件（outbox） | 14501 B / c573864e8eb3ed48e82ce05010a212b1 | 14501 B / c573864e8eb3ed48e82ce05010a212b1 | OK |
| 交付件（主仓 流转/） | 同稿 | 同 MD5 | OK |
| 粗评（outbox） | MD5 4a1009d2fd3c16ef9f2e6bac090b5f23 | 5256 B / c6cfa867b30bbb5caca330640a99e27c | **不符 → D-1** |
| 派单 SL-DE-147 | 8459 B / 94f7a4ebac4faef95bc57dcef501580c | 8459 B / 94f7a4ebac4faef95bc57dcef501580c | OK |
| patch（_evidence） | 20740 B / 5ffe7a65af8a23b630ecd198dba54d09 | 20740 B / 5ffe7a65af8a23b630ecd198dba54d09 | OK |
| patch（主仓 流转/） | 同稿 | 20740 B / 5ffe7a65af8a23b630ecd198dba54d09 | OK |
| E1_pytest.txt | 100 B / ae304265… | 100 B / ae304265ceb94f075276172fbb80e39c | OK |
| E2_schedule_check.json | 2953 B / b9b9317e… | 2953 B / b9b9317e016343268f079ceab82576ff | OK |
| E3_asof_compare.json | 970 B / 8fde12ea… | 970 B / 8fde12eaac89b306c9f787eae1e47398 | OK |
| E4_patch_apply_check.txt | 447 B / 710c5b11… | 447 B / 710c5b11e6462c5a50e57ece03d1b55d | OK |
| E5_prod_state.json | 1478 B / a8d51a58… | 1478 B / a8d51a5801050b789369889e91c88e7a | OK |
| scripts/slde147_weekly_snapshot.py | 20121 B / f233d403… | 20121 B / f233d4033def0c31538278530757e4ef | OK |
| scripts/slde147_schedule_check.py | 6311 B / cc2bf670… | 6311 B / cc2bf67090c00bc2d5211c128957836d | OK |
| scripts/slde147_asof_compare.py | 9067 B / 407267c2… | 9067 B / 407267c2f74756f06c7addc0a0ffcf18 | OK |
| scripts/tests/test_slde147_weekly_snapshot.py | 15728 B / f99901e4… | 15728 B / f99901e4f776a652ca58693ca10f89e8 | OK |
| config/weekly_snapshot.yaml | 1986 B / 685285ea… | 1986 B / 685285eade8f26d52ddca67f0482084b | OK |

`check_delivery` 机械体检（直接调 `scripts/queue_ticket.py` 实现，未改工具源码；目标 SL-DE-147 / role=de / attempt=3 / stage=check）：

```
OK  交付目录存在 | 虚拟团队/流转/_queue/outbox/SL-DE-147.3
OK  交付文件存在>200B | 交付-SL-DE-147-…-数据工程.md 14501B
OK  首行前缀 | '# 交付：SL-DE-147 · 概念行业前视止血与快照自建 · 数据工程（at'
OK  Evidence Matrix 七列(E1–E5) | 七列 + E1–E5 在位 + 值校验通过
OK  三必答声明三字段 | 齐
OK  patch 可应用（基线 --check） | git apply --check（clean HEAD 归档）rc=0
OK  回执 stage/status | stage=check / status=done
OK  禁改路径判域（K-1） | patch 目标路径未命中禁改域（已判 1 个补丁）
OK  accepted_manifest | 冻结清单：2 件（交付+patch）
```

回执 `DONE_SL-DE-147.md` frontmatter 实测：`stage: check` / `status: done` / `attempt: 3`。

---

## 必核 2 · 补丁重放 ✅

```
$ cd /tmp/slqa150_replay && git init -q .
$ git apply --check <_evidence/SL-DE-147/patch-SL-DE-147-weekly_snapshot.patch>   → APPLY_CHECK=PASS
$ git apply        <同上>                                                        → APPLY=PASS
$ md5sum scripts/slde147_weekly_snapshot.py
f233d4033def0c31538278530757e4ef   (20,121 B)
```

`git apply --stat` = 1 file changed, 388 insertions(+)，目标路径仅 `scripts/slde147_weekly_snapshot.py`。
注：该脚本在 HEAD 中未跟踪（`git archive HEAD` 取不到），故按 E4 语义用空树 + 空 git 仓等价复现。

---

## 必核 3 · 测试独立重跑 ✅

```
$ .venv/bin/python -m pytest scripts/tests/test_slde147_weekly_snapshot.py -q
..............................                                           [100%]
30 passed in 69.25s (0:01:09)
```

E1 原文为 `30 passed in 49.57s`；复核方实跑 30 passed，用时差异属机器负载，不影响判定。

---

## 必核 4 · F1 前视止血核心 ⚠️ 部分通过（D-2 / D-3）

### (a) 方案独立审核 ✅

生产库 DDL 实读（`sqlite_master`）：

```
CREATE TABLE concept_membership (
    code TEXT NOT NULL, block_code TEXT NOT NULL, vendor TEXT, source_tag TEXT,
    snapshot_date TEXT, PRIMARY KEY (code, block_code, source_tag))
```

PK 不含 `snapshot_date`。若 `source_tag` 只随源件数据日派生 → 源件未更新的连续两周派生同 tag → 同 PK → 第二周必然冲突。把锚点日并入 tag 是「不加列、不改 PK/DDL」前提下唯一自洽解。**方案正确。**

### (b) 复核方自建隔离夹具（独立于交付方 30 例）

夹具源件 mtime 固定 `2026-12-06 16:00`，锚点 `2026-12-08` / `2026-12-15`（**源件数据日相同、锚点不同** = 最严苛同源跨周场景）。结果（`E1_qa150_independent_fixture.json`）：

```
w1_exit=0 / w2_exit=0
tags_after_w1 = ['legacy', 'tdx_local_PIT1_c20261206_a20261208']
tags_after_w2 = ['legacy', 'tdx_local_PIT1_c20261206_a20261208', 'tdx_local_PIT1_c20261206_a20261215']
new_tag_contains_new_anchor = true
history_md5_unchanged = true / history_rows_unchanged = true
rows_per_snapshot = {'2026-12-01': 5, '2026-12-08': 5, '2026-12-15': 5}
pit_inversion_exit = 3   （库内塞未来行 snapshot_date=2026-12-20，锚点 2026-12-10 → 期望 3）
```

### (c) 读取侧 step-function PIT（复核方自写选择器）

```
selector_t_before_any = null        无快照 → 显式 unavailable
selector_t_legacy     = 2026-12-01
selector_t_w1         = 2026-12-08
selector_t_between    = 2026-12-08  t 无精确匹配 → step-function 取前一个
selector_t_w2         = 2026-12-15
future_leak_counts    = 全 0        t 时刻绝不读到 >t 的成分
```

### (d) ⚠️ D-2 · 读取侧选择器未落地、存量读取方未改造

全仓检索交付 5 件产物：`slde147_weekly_snapshot.py` 仅 L6/L38 docstring 声明口径，L119/L245 的 `MAX(snapshot_date)` 属写侧基线取数；`slde147_asof_compare.py` 中 `<=` 比较数 = 0（实测 `--target 2026-12-10` 返回 `available=false`，证明为精确日匹配而非 step-function）；`src/` 全树无 `concept_membership` / `stock_industry` 读取代码。

唯一现存读取方 `web/server.py:2705-2714` 无 `snapshot_date` 过滤、无 `source_tag` 去重。生产库实测后果：

```
stock_industry     跨多快照日 code 数 = 5,581
concept_membership 跨多快照日 code 数 = 5,445
web: SELECT … FROM stock_industry WHERE code=? → fetchone()
  bj.920000 → 2 行 (2026-11-11 旧 / 2026-12-28 新)，fetchone() 取到 2026-11-11
  抽样 5 例 fetchone 一律取最旧快照行（web_fetchone_picks_oldest = true）
web: concept_membership ⋈ concept_block WHERE m.code=?
  bj.920000 → 5 行 / 去重仅 3 block_code（跨 3 个快照日，concept_cnt 虚高）
全库同 (code,block_code) 多行对 = 46,631
```

该缺口已由《存量前视落点清单》§D 处置建议第 1 条如实登记在册（交付未虚报），属后续单范畴，不判 R11 打回，记为遗留欠账 L-1。

### (e) ⚠️ D-3 · 存量前视落点清单三要素不齐

清单 `outbox/SL-DE-147.1/attach-前视落点清单.md`（5,878 B / `894d7c0778824e17db81bb510a5001bb`）统计：

```
SL-DEV-* 单号命中 = 0
DS-DE-* 单号命中 = 1
scripts/ 路径命中 = 5
行号 L\d 命中 = 12
分类计数：含前视 14 / 已用快照日后样本 2 / 不受影响 5
```

A1/A2「文件」栏填源码符号；B1/B2/B3/B4/B6「文件」栏填泛称（「因子检验侧交付件 …脚本」），单号栏全缺。清单可支撑止血登记与整改方向，但不可按单号 / 路径逐条回查，未达判据 1「含文件/单号/行号」的齐全要求。

---

## 必核 5 · F2 调度与配置 ⚠️ 配置通过，判据 3 未上线（D-4）

`config/weekly_snapshot.yaml` 实读含 DB 落点、`evidence` 段、`source_refresh`（owner + freshness_gate）、`retry`（max=2，backoff 60s/300s）、`log`（`data/slde147/weekly_snapshot_<锚点>_<write|dryrun>.log`）、`request_budget.http_requests: 0`、`cron: "0 9 * * 1"`、`timezone: Asia/Shanghai`、`anchor_policy: last_trading_day`。派单点名的 5 类字段全部在位。

cron 解析双实现实测：

| 环境 | croniter_available | next_fire | croniter_next_fire | agrees |
|---|---|---|---|---|
| `PYTHONPATH=/tmp/slde147_croniter` | true | 2027-01-04T09:00:00 | 2027-01-04T09:00:00 | true |
| 标准库 fallback（venv 无 croniter） | false | 2027-01-04T09:00:00 | — | — |

配 `--run-date 2026-12-28 --dry-run-verify` 后输出与交付 E2 逐字节相同，MD5 `b9b9317e016343268f079ceab82576ff`。dry-run exit=0、`mode: dry-run`、`note: dry-run：未写库`，生产库 mtime 未变。

判据 3 独立核实（三路）：

```
crontab -l | grep -iE "slde147|weekly_snapshot|weekly"  → 无命中（crontab 共 12 行，全为既有任务）
systemctl list-timers --all                               → 无本单相关 timer
全仓 .sh/.service/.timer/.yaml/.json 检索 weekly_snapshot → 仅 config/weekly_snapshot.yaml 自身
```

**确认未上线 → 记部署前置 D-4，不作已交付上线计。** 上线步骤见交付 §四（PM 在宿主注册 `0 9 * * 1`，命令须用 `.venv/bin/python`——复核方确认该判定成立，脚本依赖 pandas/pyarrow）。

附带（非阻断）：`requirements.txt` 未列 PyYAML 与 croniter；实测 venv 内 `import yaml` 成功（6.0.4）、`import croniter` 失败（脚本有标准库 fallback 故不阻断）。环境重建缺 PyYAML 时 `slde147_schedule_check.py` 会 ImportError → 记 L-2。

---

## 必核 6 · F3 as-of 对拍 ✅

```
$ .venv/bin/python scripts/slde147_asof_compare.py --json-out <out>
$ diff <(cat <out>) <(cat _evidence/SL-DE-147/E3_asof_compare.json)   → 无差异
md5(复跑) = 8fde12eaac89b306c9f787eae1e47398  = md5(E3)
```

关键数字：`requests=0` / `readonly_uri=true` / `concept.total_rows=93262` / `distinct_members=46631` / `tags=[tdx_local_PIT1_c20261206, tdx_local_asof2026-10-08]` / `multi_tag_members=46631` / `vendor_distribution={"None":93262}` / `industry.rows=5588` / `distinct_codes=5588` / `sw_l1_not_null=5230` / `tdx_industry_codes=111` / `join.rows_dedup=5445` / `rows_raw=93262` / `diff_concept_vs_base={base:2026-12-02, only_in_target:0, only_in_base:0}` / `industry_sw_lost_vs_base=0` / `industry_new_stocks_vs_base=0` / `industry_new_industry_codes_vs_base=0`。与交付 §六 / E5 逐项一致。

复核方额外核：2026-12-28 两个 concept 标签的 `(code,block_code)` 集合完全相同（46,631 / 46,631，差集 0/0）；2026-12-02（46,631）vs 2026-12-28 并集（46,631）only_new=0 / only_old=0。成员集合未变、无膨胀。

---

## 必核 7 · 生产库只读核对 ✅

| 表 | snapshot_date | 行数 | 去重成员/代码 | sw_l1 非空 | 标签 |
|---|---|---|---|---|---|
| concept_membership | 2026-11-11 | 78,813 | 78,813 | — | em |
| concept_membership | 2026-12-02 | 46,631 | 46,631 | — | tdx_local |
| concept_membership | 2026-12-28 | 93,262 | 46,631 | — | tdx_local_PIT1_c20261206 + tdx_local_asof2026-10-08 |
| stock_industry | 2026-11-11 | 437 | 437 | 357 | tdx_local |
| stock_industry | 2026-12-06 | 5,230 | 5,230 | 5,228 | tdx_local |
| stock_industry | 2026-12-28 | 5,588 | 5,588 | 5,230 | tdx_local_PIT1_i20261206 + tdx_local_swff1_a20261206 |

历史行 md5 独立复算（`SELECT * … ORDER BY 1,2,3,4,5` 逐行 repr 后取 MD5）：

```
concept_membership 2026-11-11 : 78,813 行  md5=aa734644205109ddc85085b343bf6b77
stock_industry     2026-11-11 : 437 行     md5=473acdfbc0f636a3b7811d6a8b424c10   ← 与 E5 一致
concept_membership 2026-12-02 : 46,631 行 md5=79b3c3a6dca4e7d6971ca3f2eab3eb41
stock_industry     2026-12-06 : 5,230 行  md5=ac27b4501f231824904506fe9ebb5c03   ← 与 E5 一致
```

E5 给了 md5 的两个历史快照日，复核方独立复算全部命中。历史行零改动成立。

---

## 必核 8 · 红线核对 ✅

R1（无造数）、R2（N/A）、R3（未虚报判据 3）、R4（N/A）、R5（口径写死）、R6（N/A）、R7（实测证据齐）、R8/R9/R10（N/A）、R11（未越权）、R11.1（未批量改索引）、R12（SL 前缀）、C1（未引入规范外依赖）、C2（纯 SQLite）、C3（N/A）、C4（无下单路径）、C5–C8（无触碰）——逐条通过，详见复核报告正文 §一 必核 8 表格。

另核：交付件与 patch 中 `_scratch` 出现次数 = 0；生产库 mtime 复核前后一致（零写入）；未改交付件 / 派单 / 台账 / 索引 / 纲领；未代写守门人 / PM 产出。

---

## 结论

**PASS_WITH_CAVEAT**：放行 R11；登记 D-1（派单指纹笔误）/ D-2 + L-1（读取侧 PIT 未落地）/ D-3（清单三要素不齐）/ D-4（判据 3 未上线，部署前置）/ L-2（requirements 未列 PyYAML、croniter）。
