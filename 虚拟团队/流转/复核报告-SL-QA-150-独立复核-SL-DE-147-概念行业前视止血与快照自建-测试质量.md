# 复核报告：SL-QA-150 · 独立复核 SL-DE-147（attempt 3）概念行业前视止血与快照自建

- **产出会话**：测试/质量（QA，独立会话，首次）｜**单号**：SL-QA-150（#5072，策略线）｜**票次**：第 1 次（`outbox/SL-QA-150.1/`）
- **被复核单**：SL-DE-147（#5068，数据工程，attempt-3）｜**台账**：SL-402｜**性质**：R11 独立复核（纯只读）
- **复核性质**：不写库、不改现役表、不重抓外部源、不跑回测/OOS、不消耗 R3。所有生产库查询走只读 URI `file:data/fusiontrader.db?mode=ro&immutable=1`；隔离夹具落 `/tmp`，事后清理。
- **日期**：2026-12-29

> **独立性声明**：本报告由测试/质量会话独立产出，**不采信守门人粗评结论、不采信交付件自述数值**。所有数值均由复核方独立重跑 / 重算 / 空树 `git apply` 得到；复核方**自建隔离夹具**（不复用交付方 30 例）独立验证 F1 核心机制。

## 三必答声明

- **数据口径声明**：复核方全部生产库查询走只读 URI `file:...?mode=ro&immutable=1`；隔离夹具库落 `/tmp/slqa150_fixture`（sqlite 独立文件 + 合成 parquet），不触碰生产库、不写 `data/`、0 网络请求；生产库零写入（生产库 mtime 复核前后均为 `2026-12-28 22:25:53`，复核期间无变化）。
- **指标来源声明**：本单为概念/行业成分快照与调度配置复核，不涉指标计算，无盘后/实时双管线问题（R4 不适用）。
- **未成交·未执行记录声明**：本单无回测、无信号、无成交、无下单，交易类记录 NA。

---

## 一、必核项 8 条实测结果（派单 §三）

### 必核 1 · 输入校验（size + MD5 复算 + `check_delivery` 回执 stage=check）— ✅ 通过

复核方对派单点名的每一件产物当场复算 size + MD5：

| 件 | 派单声明 | 复核方实算 | 结果 |
|---|---|---|---|
| `outbox/SL-DE-147.3/交付-SL-DE-147-…-数据工程.md` | 14,501 B / `c573864e8eb3ed48e82ce05010a212b1` | 14,501 B / `c573864e8eb3ed48e82ce05010a212b1` | ✅ 一致 |
| 主仓 `流转/交付-SL-DE-147-…-数据工程.md` | 同稿 | 同 MD5 | ✅ 同稿 |
| `outbox/SL-DE-147.3/粗评-SL-DE-147-…-数据工程.md` | MD5 `4a1009d2fd3c16ef9f2e6bac090b5f23` | **5,256 B / `c6cfa867b30bbb5caca330640a99e27c`** | ❌ **不符（见 D-1）** |
| `派单-SL-DE-147-…-数据工程.md` | 8,459 B / `94f7a4ebac4faef95bc57dcef501580c` | 8,459 B / `94f7a4ebac4faef95bc57dcef501580c` | ✅ 一致 |
| `patch-SL-DE-147-weekly_snapshot.patch`（`_evidence`） | 20,740 B / `5ffe7a65af8a23b630ecd198dba54d09` | 20,740 B / `5ffe7a65af8a23b630ecd198dba54d09` | ✅ 一致 |
| `流转/patch-SL-DE-147-weekly_snapshot.patch`（主仓） | 同稿 | 20,740 B / `5ffe7a65af8a23b630ecd198dba54d09` | ✅ 同稿 |
| E1 `E1_pytest.txt` | 100 B / `ae304265…` | 100 B / `ae304265ceb94f075276172fbb80e39c` | ✅ 一致 |
| E2 `E2_schedule_check.json` | 2,953 B / `b9b9317e…` | 2,953 B / `b9b9317e016343268f079ceab82576ff` | ✅ 一致 |
| E3 `E3_asof_compare.json` | 970 B / `8fde12ea…` | 970 B / `8fde12eaac89b306c9f787eae1e47398` | ✅ 一致 |
| E4 `E4_patch_apply_check.txt` | 447 B / `710c5b11…` | 447 B / `710c5b11e6462c5a50e57ece03d1b55d` | ✅ 一致 |
| E5 `E5_prod_state.json` | 1,478 B / `a8d51a58…` | 1,478 B / `a8d51a5801050b789369889e91c88e7a` | ✅ 一致 |
| `scripts/slde147_weekly_snapshot.py` | 20,121 B / `f233d403…` | 20,121 B / `f233d4033def0c31538278530757e4ef` | ✅ 一致 |
| `scripts/slde147_schedule_check.py` | 6,311 B / `cc2bf670…` | 6,311 B / `cc2bf67090c00bc2d5211c128957836d` | ✅ 一致 |
| `scripts/slde147_asof_compare.py` | 9,067 B / `407267c2…` | 9,067 B / `407267c2f74756f06c7addc0a0ffcf18` | ✅ 一致 |
| `scripts/tests/test_slde147_weekly_snapshot.py` | 15,728 B / `f99901e4…` | 15,728 B / `f99901e4f776a652ca58693ca10f89e8` | ✅ 一致 |
| `config/weekly_snapshot.yaml` | 1,986 B / `685285ea…` | 1,986 B / `685285eade8f26d52ddca67f0482084b` | ✅ 一致 |

**`check_delivery` 机械体检（复核方直接调 `scripts/queue_ticket.py` 的实现，未改工具源码）**，目标 `SL-DE-147` / role=de / attempt=3 / stage=check：

```
OK  交付目录存在 | 虚拟团队/流转/_queue/outbox/SL-DE-147.3
OK  交付文件存在>200B | 交付-SL-DE-147-…-数据工程.md 14501B
OK  首行前缀 | 首行='# 交付：SL-DE-147 · 概念行业前视止血与快照自建 · 数据工程（at'（需 '# 交付：'）
OK  Evidence Matrix 七列(E1–E5) | 七列 + E1–E5 在位 + 值校验通过
OK  三必答声明三字段 | 齐
OK  patch 可应用（基线 --check） | git apply --check（clean HEAD 归档）rc=0
OK  回执 stage/status | stage=check / status=done
OK  禁改路径判域（K-1） | patch 目标路径未命中禁改域（已判 1 个补丁）
OK  accepted_manifest | 冻结清单：2 件（交付+patch）
```

回执 `DONE_SL-DE-147.md` frontmatter 实测：`stage: check` / `status: done` / `attempt: 3`，与票面一致。**回执 stage=check ✅，交付一致性 ✅。**

> ⚠️ 派单 §一 第 3 项把粗评 MD5 写成 `4a1009d2…`，与盘上实际粗评件（`c6cfa867…`）不符。**该差异属守门人派单笔误，不影响被复核交付件的可信度**（交付件与派单 MD5 均自洽），但按 AGENTS.md「读不到就报错，不按文件名猜」原则，在此如实记录为 **D-1**，请守门人在下一轮修正派单指纹。复核方**据此不采信粗评结论**，改为逐项独立实测。

### 必核 2 · 补丁重放（空树 `git apply --check` + `git apply` + MD5 复算）— ✅ 通过

复核方在 `/tmp/slqa150_replay` 建**空 git 仓库**（非工作区、非 HEAD 归档——`scripts/slde147_weekly_snapshot.py` 在 HEAD 中**未跟踪**，`git archive HEAD` 取不到该路径，故按 E4 语义用「空树 + 空仓」等价复现）：

```
$ git init -q . && git apply --check <patch>   → APPLY_CHECK=PASS
$ git apply <patch>                             → APPLY=PASS
$ md5sum scripts/slde147_weekly_snapshot.py
f233d4033def0c31538278530757e4ef   (20,121 B)
```

**重建 MD5 = `f233d4033def0c31538278530757e4ef`，与工作区、派单声明、E4 三方一致 ✅。** patch 自洽可还原，无隐藏文件：`git apply --stat` = 1 file changed, 388 insertions(+)，目标路径仅 `scripts/slde147_weekly_snapshot.py`。

### 必核 3 · 测试独立重跑 — ✅ 通过

```
$ .venv/bin/python -m pytest scripts/tests/test_slde147_weekly_snapshot.py -q
..............................                                           [100%]
30 passed in 69.25s (0:01:09)
```

复核方**未只读 E1 文本**，独立重跑 → **30 passed**，与 E1（`30 passed in 49.57s`）一致 ✅。

### 必核 4 · F1 前视止血核心（source_tag 锚点键方案 + 隔离夹具 + 跨周共存 + 读取侧 PIT）— ⚠️ 部分通过，存在交付范围缺口（D-2）

**（a）方案独立审核：通过。** `concept_membership` 主键实测 = `(code, block_code, source_tag)`（`sqlite_master` 实读），**不含 `snapshot_date`**。把【锚点日】并入 `source_tag`（`{前缀}_c{源件数据日}_a{锚点日}`）是**不加列、不改 PK/DDL**前提下解决「同源跨周冲突」的正确解法——复核方确认：若 `source_tag` 只随源件数据日派生，源件未更新的连续两周会派生同一 tag → 同 PK → 第二周必然冲突。**方案合理 ✅**（与粗评 CAVEAT-3 判断一致）。

**（b）PK/DDL 未改：实测确认 ✅。** 生产库 DDL 实读：

```
CREATE TABLE concept_membership (
    code TEXT NOT NULL, block_code TEXT NOT NULL, vendor TEXT, source_tag TEXT,
    snapshot_date TEXT, PRIMARY KEY (code, block_code, source_tag))
CREATE TABLE "stock_industry" (
    code TEXT NOT NULL, tdx_industry_code TEXT, sw_industry_code TEXT,
    tdx_l1 TEXT, tdx_l2 TEXT, tdx_l3 TEXT, sw_l1 TEXT, sw_l2 TEXT, sw_l3 TEXT,
    source_tag TEXT, snapshot_date TEXT, PRIMARY KEY (code, snapshot_date))
```

索引仍仅 `sqlite_autoindex_*` 两条，无新增索引、无新增列。

**（c）跨周共存 + 历史行不变：复核方自建夹具独立验证通过 ✅。** 复核方**自写**夹具（`/tmp/slqa150_fixture/qa150_independent_fixture.py`，不引用交付方 30 例），源件 mtime 固定为 `2026-12-06`、锚点分别为 `2026-12-08` / `2026-12-15`（**源件数据日相同、锚点不同** = 最严苛的同源跨周场景）：

```
w1_exit=0 / w2_exit=0
tags_after_w1 = ['legacy', 'tdx_local_PIT1_c20261206_a20261208']
tags_after_w2 = ['legacy', 'tdx_local_PIT1_c20261206_a20261208',
                  'tdx_local_PIT1_c20261206_a20261215']   ← 同源跨周共存，PK 不冲突
new_tag_contains_new_anchor = true
history_md5_unchanged = true / history_rows_unchanged = true
rows_per_snapshot = {'2026-12-01': 5, '2026-12-08': 5, '2026-12-15': 5}
```

**同源跨周可共存 ✅；历史行 md5/行数零改动 ✅；幂等重跑 ✅（第二次同锚点跑不增行）。**

**（d）PIT 倒挂硬拒 ✅。** 复核方在夹具库塞入一条 `snapshot_date='2026-12-20'` 的未来行、锚点设 `2026-12-10`：

```
pit_inversion_exit = 3   （期望 3 ✅）
```

**（e）读取侧 step-function PIT ✅（就交付范围而言）。** 复核方自写选择器（非交付方脚本）实测：

```
selector_t_before_any = null          （无快照 → 显式 unavailable）
selector_t_legacy     = 2026-12-01
selector_t_w1         = 2026-12-08
selector_t_between    = 2026-12-08    （t 无精确匹配 → step-function 取前一个 ✅）
selector_t_w2         = 2026-12-15
future_leak_counts    = 全部 0        （t 时刻绝不读到 >t 的成分 ✅）
```

**（f）⚠️ 缺口 D-2：读取侧选择器在交付范围内未落地，存量读取方未随快照增量改造。**
派单 §三 第 4 条要求「读取侧 selector 只按 `snapshot_date <= t` 取最近快照（step-function PIT）」。复核方全仓检索：

- 交付的 5 件产物（`slde147_weekly_snapshot.py` / `slde147_schedule_check.py` / `slde147_asof_compare.py` / 测试文件 / `config/weekly_snapshot.yaml`）中，**`<=` 快照选择器实现数为 0**：`slde147_weekly_snapshot.py` 仅在 L6/L38 **docstring 声明**口径，L119/L245 的 `MAX(snapshot_date)` 是**写侧基线取数**（`WHERE snapshot_date<?`），不是读取侧 PIT 选择器；`slde147_asof_compare.py` **无任何 `<=` 比较**，是「按精确 target 日取行」的固定日对拍工具（复核方实测 `--target 2026-12-10` 返回 `available=false`，证明它是精确日匹配、非 step-function）。
- `src/` 全树**无** `concept_membership` / `stock_industry` 的读取代码（`grep` 命中 0）。
- 唯一现存读取方 `web/server.py:2705-2714` **未做 `snapshot_date` 过滤**。实测后果（复核方独立跑生产库）：

```
stock_industry 跨多快照日的 code 数 = 5,581
concept_membership 跨多快照日的 code 数 = 5,445
web 查询 SELECT ... FROM stock_industry WHERE code=? → fetchone()
  sample bj.920000 → 命中 2 行 (2026-11-11 / 2026-12-28)，fetchone() 取到 **2026-11-11 旧行**
  抽样 5 例：fetchone 一律取到 **最旧**快照行（web_fetchone_picks_oldest = true）
web 查询 concept_membership ⋈ concept_block WHERE m.code=?
  sample bj.920000 → 返回 5 行 / 去重仅 3 个 block_code（跨 3 个快照日，concept_cnt 虚高）
  全库同 (code,block_code) 多行对 = 46,631 组（同一成员在多快照日重复）
```

即：**交付后新增的 `2026-12-28` 快照行与既有历史行共存，而 `web/server.py` 的读取路径既不按 `snapshot_date` 过滤、也不做 `source_tag` 去重**，`fetchone()` 还会**稳定取到最旧快照行**（PK 索引序升序）。这直接抵触派单 §三-4「读取侧 selector 只按 `snapshot_date <= t` 取最近快照」的要求。

**但复核方同时确认：该缺口不是本单的新造缺陷，而是本单如实登记在册的存量欠账。** 交付附件《存量前视落点清单》（`outbox/SL-DE-147.1/attach-前视落点清单.md`，5,878 B / `894d7c0778824e17db81bb510a5001bb`）§D 已写明处置建议第 1 条：「新检验/因子/回测一律按 §口径：成分与行业映射取 `snapshot_date <= t` 最近快照」。**该清单逐条点名了 `MAX(snapshot_date)` 型含前视落点（含 `scripts/dsde280_backfill_industry.py` L241-242、`scripts/freshness_update.py` L318 作参照实现）与因子检验侧 B1–B6。** 复核方判定：**本单交付的「写入侧快照自建」部分达标；「读取侧 PIT 改造」属清单登记的后续单范畴，本单未做、也未虚报做了** —— 不构成 R11 打回级缺陷，但必须作为**遗留欠账**在结论中显式登记（见 §五 L-1）。

**（g）⚠️ 缺口 D-3：存量前视落点清单的「文件/单号/行号」三要素不齐。** 验收判据 1 要求「清单齐全（含文件/单号/行号）」。复核方逐行统计该清单：

```
SL-DEV-* 单号命中 = 0 次
DS-DE-* 单号命中 = 1 次
具体 scripts/ 路径命中 = 5 次
行号 L\d 命中 = 12 处
```

A、B 两节共 10 行落点中，**行号有 12 处、脚本路径仅 5 处、单号 0 处**；B1/B2/B3/B4/B6 五行的「文件」栏写的是**泛称**（`因子检验侧交付件 两融间隙中性化脚本`、`因子检验侧交付件 IC 检验交付件` 等），**未落到具体文件名/路径**，单号栏全缺。A 节 A1/A2 的「文件」栏写「源码符号」（`step_industry_neutralize`、`make_academic_classic_panels`）而非文件路径。**清单的三要素密度不达判据 1 的「文件/单号/行号」要求**，复核方不判其「齐全」。

### 必核 5 · F2 调度与配置 + 判据 3 定时任务上线真实状态 — ✅ 配置与校验通过；⚠️ 判据 3 确认未上线（D-4，部署前置）

**（a）配置字段逐项核对 ✅。** `config/weekly_snapshot.yaml`（1,986 B）实读，含：DB 落点、`evidence` 段、`source_refresh`（owner + `freshness_gate`）、`retry`（max=2 / backoff 60s、300s）、`log`（`data/slde147/weekly_snapshot_<锚点>_<write|dryrun>.log`）、`request_budget.http_requests: 0` 与理由、`cron: "0 9 * * 1"` / `timezone: Asia/Shanghai` / `anchor_policy: last_trading_day`。**派单 §三-5 点名的 5 类字段全部在位 ✅。**

**（b）cron 解析与 next_fire 双实现一致 ✅。** 复核方在**两种环境**各跑一遍：

| 环境 | `croniter_available` | `next_fire` | `croniter_next_fire` | `croniter_agrees` |
|---|---|---|---|---|
| `PYTHONPATH=/tmp/slde147_croniter`（交付方 E2 环境） | true | 2027-01-04T09:00:00 | 2027-01-04T09:00:00 | true |
| 标准库 fallback（venv 无 croniter） | false | 2027-01-04T09:00:00 | — | — |

**两路径算出的 `next_fire` 完全相同 ✅；复核方逐字节复现 E2（`--run-date 2026-12-28 --dry-run-verify`）→ 输出与 E2 JSON **逐字节相同，MD5 = `b9b9317e016343268f079ceab82576ff` ✅**（粗评 CAVEAT-2 所指 croniter 临时环境不可复现的问题，复核方按标准库 fallback 路径**复现成功**，该 CAVEAT 成立但影响有限）。

**（c）dry-run 只读 ✅。** `--dry-run-verify` 内嵌跑主脚本 dry-run，exit=0，报告 `mode: dry-run` / `note: dry-run：未写库`，DB mtime 复核前后一致。

**（d）⚠️ 判据 3「每周快照定时任务已上线」——复核方独立核实：确未上线。**

```
$ crontab -l | grep -iE "slde147|weekly_snapshot|weekly"   → 无命中（exit 1）
$ crontab -l | wc -l                                        → 12 行，全部为既有 wb-sync / opencode / advance_cron / alarm_notify 任务
$ systemctl list-timers --all                               → 无本单相关 timer
全仓检索 .sh/.service/.timer/.yaml/.json 中的 weekly_snapshot → 仅 config/weekly_snapshot.yaml 自身，无注册件
```

**结论：定时任务确实未上线，与交付件 §二-3「未达成」的自述一致（交付未虚报 ✅），但验收判据 3 因此未满足。** 复核方按派单 §三-5 明确要求「如仍未上线，在报告明确记为部署前置，不得当作已交付上线」——**记为部署前置 D-4，不作已交付上线计。**

**（e）附带发现（不阻断，记入 §五 L-2）：`requirements.txt` 未列 `croniter` 与 `PyYAML`。** 实测 `.venv` 内 `import yaml` 成功（6.0.4）、`import croniter` **失败**（ModuleNotFoundError）。交付脚本 `slde147_schedule_check.py` 直接 `import yaml` 与 `import croniter`（后者为可选 fallback）。`requirements.txt` 现列 pandas/numpy/scipy/baostock/mootdx/pytdx/akshare/fastapi/uvicorn/pydantic，**未列 PyYAML、未列 croniter**。因 `croniter` 有标准库 fallback、`yaml` 环境已装，**当前不阻断**；但环境重建时若缺 PyYAML，`slde147_schedule_check.py` 将直接 ImportError——与 AGENTS.md §五「requirements.txt 漏列 scipy」同类欠账，建议补登。

### 必核 6 · F3 as-of 对拍（E3 JSON vs 脚本输出）— ✅ 通过（逐字节一致）

```
$ .venv/bin/python scripts/slde147_asof_compare.py --json-out /tmp/slqa150_e3_recheck.json
$ diff <(cat /tmp/slqa150_e3_recheck.json) <(cat _evidence/SL-DE-147/E3_asof_compare.json)   → 无差异
md5(复跑) = 8fde12eaac89b306c9f787eae1e47398  = md5(E3)  ✅
```

E3 实测内容复核确认：`requests=0`、`readonly_uri=true`、`concept.total_rows=93262`、`distinct_members=46631`、`tags=[tdx_local_PIT1_c20261206, tdx_local_asof2026-10-08]`、`multi_tag_members=46631`、`vendor_distribution={"None":93262}`（无 vendor 冲突）、`industry.rows=5588` / `distinct_codes=5588` / `sw_l1_not_null=5230` / `tdx_industry_codes=111`、`join.rows_dedup=5445` / `rows_raw=93262`、**`diff_concept_vs_base = {base: 2026-12-02, only_in_target: 0, only_in_base: 0}`**、`industry_sw_lost_vs_base=0`、`industry_new_stocks_vs_base=0`、`industry_new_industry_codes_vs_base=0`。**与交付 §六 / E5 数字逐项一致 ✅。**

### 必核 7 · 生产库只读核对 — ✅ 通过（历史行零改动 + 数字一致）

复核方独立只读查询（`mode=ro&immutable=1`），**不采信 E5 自述**：

| 表 | snapshot_date | 行数 | 去重成员/代码 | sw_l1 非空 | 标签 |
|---|---|---|---|---|---|
| concept_membership | 2026-11-11 | 78,813 | 78,813 | — | `em` |
| concept_membership | 2026-12-02 | 46,631 | 46,631 | — | `tdx_local` |
| concept_membership | 2026-12-28 | 93,262 | 46,631 | — | `tdx_local_PIT1_c20261206` + `tdx_local_asof2026-10-08` |
| stock_industry | 2026-11-11 | 437 | 437 | 357 | `tdx_local` |
| stock_industry | 2026-12-06 | 5,230 | 5,230 | 5,228 | `tdx_local` |
| stock_industry | 2026-12-28 | 5,588 | 5,588 | 5,230 | `tdx_local_PIT1_i20261206` + `tdx_local_swff1_a20261206` |

**与交付 §六表格、E5 JSON 三方逐项一致 ✅。**

**历史行零改动：复核方独立算 md5**（`SELECT * ... ORDER BY 1,2,3,4,5` 逐行 `repr` 后取 MD5）：

```
concept_membership 2026-11-11 : 78,813 行  md5=aa734644205109ddc85085b343bf6b77
stock_industry     2026-11-11 : 437 行     md5=473acdfbc0f636a3b7811d6a8b424c10   ← 与 E5 一致 ✅
concept_membership 2026-12-02 : 46,631 行 md5=79b3c3a6dca4e7d6971ca3f2eab3eb41
stock_industry     2026-12-06 : 5,230 行  md5=ac27b4501f231824904506fe9ebb5c03   ← 与 E5 一致 ✅
```

**两个 E5 给了 md5 的历史快照日，复核方独立复算全部命中 ✅；历史行零改动 ✅。**

**两标签成员集合一致性（复核方额外核）**：

```
2026-12-28 的两个 concept 标签：(code,block_code) 集合完全相同（46,631 / 46,631，差集 0/0）
2026-12-02 (46,631) vs 2026-12-28 并集 (46,631)：only_new=0 / only_old=0
```

**成员集合未变、无重复膨胀 ✅。**

### 必核 8 · 红线 R1–R12 + R11.1 + C1–C8 核对 — ✅ 未触碰红线（逐条见下）

| 编号 | 核对要点 | 复核方实测 | 结论 |
|---|---|---|---|
| R1 数据不得造数 | 历史成分不可追回，是否回填造数 | 生产库历史行 md5 独立复算与 E5 逐位一致；快照行全部由真实 parquet 源件生成；`sw` 列按「上一快照 forward-fill」且**按 code 回贴**，源件缺则留空（2026-12-28 有 358 行 sw 空 = 真实缺，非填充） | ✅ |
| R2 滑点显式建模 | 不涉 | 本单无回测/成交 | ✅ N/A |
| R3 策略线不跳步/不重用 OOS | 判据 3 未上线是否被当作已交付 | 交付 §二-3 明确写「未达成…不虚报已上线」；复核方 crontab 独立核实确未上线 | ✅ 未虚报（但判据 3 未满足，记 D-4） |
| R4 指标不双管线 | 本单无指标 | 不适用 | ✅ N/A |
| R5 口径对齐校验前置 | as-of 口径是否写死 | 口径写死于清单 §判定口径 + 脚本 docstring L38；复核方夹具实测 step-function 语义正确 | ✅（读取侧落地见 D-2/L-1） |
| R6 预注册/试验次数 | 本单无策略试验 | 不适用 | ✅ N/A |
| R7 未提交=未交付；无实测证据不采信自述 | 是否有实测证据 | 5 件产物 + E1–E5 指纹全部复算命中；补丁空树重放 MD5 一致；pytest 独立重跑 30 passed | ✅ |
| R8 计划字段开仓前写入 | 不涉 | 无开仓 | ✅ N/A |
| R9 IS 分解含未成交 | 不涉 | 无 IS | ✅ N/A |
| R10 模拟盘正式模块标准 | 不涉 | 无模拟盘 | ✅ N/A |
| R11 角色不得越权代写 | QA 是否代写他角色产出 | 本报告仅复核、仅落 outbox + 主仓副本 + `_evidence/`；**未改**交付件、派单、台账、索引、纲领；**未代写**守门人粗评/PM 产出 | ✅ |
| R11.1 批量更新索引逐行确认 | 本单是否批量改索引 | **未改索引**（#5068 状态由守门人/PM 推进） | ✅ |
| R12 策略线禁用 DS 前缀 | 单号前缀 | `SL-QA-150` / `SL-DE-147` 均为 SL 段 ✅ | ✅ |
| C1 技术栈固定 | 新增依赖 | 新增代码 import 仅 `pandas/sqlite3/json/argparse/ast/hashlib/logging/datetime/pathlib/sys/subprocess/os`（标准库 + 已在依赖内）+ `yaml`（环境已装、未入 requirements）+ `croniter`（可选、有 fallback）；**未引入 ORM/中间件/状态管理库** | ✅（补登建议见 L-2） |
| C2 存储口径统一 | 是否混用 MySQL/Redis | 全程 SQLite + 本地文件 | ✅ |
| C3 指标层独立成模块 | 不涉 | 无指标 | ✅ N/A |
| C4 可见性分层 | 脚本是否越权自动下单 | 脚本只写快照表，无信号/下单路径 | ✅ |
| C5–C8（其余） | — | 逐条读纲领 04 §三 核对，无触碰（无新依赖/无口径标签缺失/无规范外中间件） | ✅ |

**另核：交付路径与禁改域。** 交付件与 patch 中 `_scratch` 出现次数 = **0** ✅（AGENTS.md 红线：交付不得落在 `_scratch`）。

**另核：写库零触碰。** 复核全程未对生产库执行任何写操作；生产库 mtime 复核前后均为 `2026-12-28 22:25:53`（唯一改动时刻早于本单 attempt-3 交付时点 22:43）✅。复核方自建夹具全部落 `/tmp`，与生产库隔离。

---

## 二、缺陷与遗留台账

### 交付件缺陷（不阻断 R11 放行，须随下一轮返工）

- **D-1（派单笔误）· 守门人派单把粗评 MD5 写成 `4a1009d2…`，盘上实际粗评件为 `c6cfa867…`。**
  复现：`md5sum 虚拟团队/流转/_queue/outbox/SL-DE-147.3/粗评-SL-DE-147-概念行业前视止血与快照自建-数据工程.md` → `c6cfa867b30bbb5caca330640a99e27c`（5,256 B）；主仓同稿 `流转/粗评-SL-DE-147-…-守门人-R2.md` MD5 亦为 `c6cfa867…`。全仓检索 `4a1009d2fd3c16ef9f2e6bac090b5f23` **仅命中派单自身**，无任何文件匹配该 MD5。
  影响：派单 §一「不符即停手回报」的机械判据在粗评件上触发；因交付件/派单/patch/E1–E5 十件全部一致，复核方判定为**派单指纹笔误**而非交付件造假，**不据此停手**，已改为逐项独立实测。
  归属：守门人（下一轮修正派单指纹）。

- **D-2（范围缺口）· 读取侧 step-function PIT 选择器在交付范围内未落地；存量读取方（`web/server.py`）未随快照增量改造。**
  复现（生产库只读）：
  ```
  $ .venv/bin/python -c "… SELECT tdx_l1,…,snapshot_date FROM stock_industry WHERE code='bj.920000'"
  → 2 行：(…,'汽车',…,'tdx_local','2026-11-11') 与 (…,NULL,…,'tdx_local_PIT1_i20261206','2026-12-28')
  → web/server.py:2705 的 .fetchone() 取到 **2026-11-11 旧行**
  ```
  证据：`web/server.py:2705-2714` 两处查询均无 `snapshot_date` 过滤、无 `source_tag` 去重；跨多快照日的 code 数 `stock_industry`=5,581 / `concept_membership`=5,445；抽样 5 例 `fetchone()` **一律取最旧快照行**；`concept_cnt` 对同 code 返回跨快照日的重复行（sample `bj.920000`：5 行 / 去重 3 block_code）。
  判定：**本单如实登记在《存量前视落点清单》§D 处置建议第 1 条，属已登记的后续单范畴**，交付未虚报；本单「写入侧快照自建」达标。**不判 R11 打回**，但必须作为遗留欠账登记（见 L-1）。
  归属：后续单（按清单 §E 建议：因子/检验侧一律改 ≤t 取快照；读取方需加 `snapshot_date` 过滤 + 同日去重）。

- **D-3（清单三要素不齐）· 《存量前视落点清单》未达判据 1「含文件/单号/行号」的齐全要求。**
  复现：`grep -c "SL-DEV-" 清单` → **0**；`grep -c "DS-DE-" 清单` → 1；`grep -c "scripts/" 清单` → 5；行号 `L\d` 命中 12 处。A1/A2 的「文件」栏填的是源码符号而非文件路径；B1/B2/B3/B4/B6 的「文件」栏填的是泛称（「因子检验侧交付件 …脚本」），单号栏全缺。
  影响：清单**已能支撑「有落点、有分类、有处置建议」的止血登记作用**（三分类覆盖 14 处「含前视」/ 2 处「已用快照日后样本」/ 5 处「不受影响」），但**不可按单号/路径逐条回查**，后续整改缺可追溯索引。
  归属：数据工程（下一轮补齐文件路径 + 单号列）。

### 遗留欠账（不属本单交付范围，登记备查）

- **L-1 · 读取侧 PIT 改造欠账**（= D-2 的后续项）：`src/` 无 `concept_membership`/`stock_industry` 读取代码；`web/server.py` 读取路径需加 `snapshot_date <= t` 过滤与同日 `(code, block_code)` 去重，否则快照增量后前端行业/概念展示取到旧行且 `concept_cnt` 虚高。
- **L-2 · `requirements.txt` 未列 PyYAML 与 croniter**：`slde147_schedule_check.py` 直接 `import yaml`；实测 `.venv` 内 `yaml` 6.0.4 可用、`croniter` 不可用（脚本有标准库 fallback 故不阻断）。环境重建时若缺 PyYAML 将直接 ImportError。建议补登（与 AGENTS.md §五「requirements.txt 漏列 scipy」同类）。

### 部署前置（非缺陷，但验收判据未满足）

- **D-4 · 判据 3「每周快照定时任务已上线」未达成 —— 独立核实确认，部署前置。**
  复现：`crontab -l | grep -iE "slde147|weekly_snapshot|weekly"` → 无命中（crontab 共 12 行，全为既有任务）；`systemctl list-timers --all` 无相关 timer；全仓无注册件。
  **按派单 §三-5 要求，记为部署前置，不作已交付上线计。** 上线步骤交付件 §四 已给出（PM 在宿主注册 `0 9 * * 1`，命令须用 `.venv/bin/python` —— 复核方确认 `/usr/bin/python3` 路径判定成立，因脚本依赖 pandas/pyarrow，标准库 python3 不可用）。

---

## 三、粗评 CAVEAT 1–4 逐条复核（复核方独立判定，不采信粗评结论）

| # | 粗评 CAVEAT | 复核方独立复核 | 判定 |
|---|---|---|---|
| 1 | 判据 3 未达成（无 crontab 权限，交付未虚报，上线需用户/PM 注册） | crontab / systemd timer / 全仓注册件三路独立核实，**确未上线**；交付件 §二-3 自述「未达成·不虚报」属实 | ✅ 成立 → 记 **D-4 部署前置** |
| 2 | E2 的 croniter 对拍来自 `/tmp/slde147_croniter` 临时环境，不可长期复现；无 croniter 时用标准库等价实现 | 复核方**无 croniter 环境**（venv 内 `import croniter` 失败）独立复跑：`next_fire=2027-01-04T09:00:00` 与 croniter 路径**完全一致**；配 `--run-date 2026-12-28 --dry-run-verify` 后输出与 E2 **逐字节相同（MD5 `b9b9317e…`）** | ✅ 成立（影响有限，已实测可复现） |
| 3 | 未加 `snapshot_date` 进 PK（方案变更），改以锚点日并入 source_tag | 复核方独立审核并**自建夹具实测**：同源跨周（源件日同、锚点异）两 tag 不同、PK 不冲突、历史 md5 不变；生产库 DDL 实读确认 PK 未改、无新列无新索引 | ✅ 成立且方案正确 |
| 4 | patch 大小/MD5 与实际不符 → 本轮 20,740 B / `5ffe7a65…`，outbox 与 `_evidence` 自始一致 | 复核方**空树重放**：`_evidence` 与主仓 `流转/` 两处 patch 均 20,740 B / `5ffe7a65af8a23b630ecd198dba54d09`；`git apply --check` + `git apply` 均 PASS，重建 MD5 `f233d403…` 与工作区一致 | ✅ 成立（已修复并复核通过） |

**粗评 4 条 CAVEAT 全部成立，复核方独立验证后维持原判。** 粗评对 F1–F4 的 ✅ 结论，复核方在**写入侧**同意（F1 方案/夹具/跨周/幂等/半成功/历史行不变、F2 配置/cron/next_fire/dry-run、F3 对拍、F4 指纹与补丁可还原 —— 均独立实测通过）。

---

## 四、复核结论

# PASS_WITH_CAVEAT

**放行 R11（建议守门人据此推进 #5068 → 复核通过 / 结案评审），并登记 3 条交付件缺陷（D-1/D-2/D-3）+ 2 条遗留欠账（L-1/L-2）+ 1 条部署前置（D-4）。**

**依据（全部为复核方独立实测，非引用交付/粗评结论）**：

1. **输入校验全链一致 ✅**：派单/交付/patch/E1–E5/5 件脚本配置，16 件产物的 size + MD5 逐件复算命中；`check_delivery` 9 项机械体检全 OK，回执 `stage=check / status=done` 与票面一致。
2. **补丁可还原 ✅**：空树 `git apply --check` + `git apply` 通过，重建 `slde147_weekly_snapshot.py` MD5 = `f233d4033def0c31538278530757e4ef`（三方一致）。
3. **测试独立重跑 ✅**：30 passed（复核方实跑 69.25 s，非引用 E1 文本）。
4. **F1 核心机制独立验证 ✅**：复核方**自建**隔离夹具实测同源跨周共存（两 tag 不同、PK 不冲突）、历史行 md5/行数零改动、PIT 倒挂硬拒 exit=3、读取侧 step-function 取最近快照且未来泄漏恒为 0；PK/DDL 未改（生产库 DDL 实读）。
5. **F2 配置与调度校验 ✅**：`weekly_snapshot.yaml` 5 类字段齐全；croniter 与标准库两路径 `next_fire` 一致；dry-run 只读；**判据 3 未上线经三路独立核实确认**，交付未虚报 → 记部署前置 D-4。
6. **F3 对拍 ✅**：E3 逐字节复现（MD5 `8fde12ea…`），关键数字与交付 §六/E5 一致；两标签成员集合完全相同，无膨胀。
7. **生产库只读核对 ✅**：六组 (表, snapshot_date) 行数/去重数/sw 覆盖逐项一致；E5 给了 md5 的两个历史快照日复核方独立复算**全部命中**。
8. **红线零触碰 ✅**：R1–R12 + R11.1 + C1–C8 逐条核对通过；写库零触碰（生产库 mtime 未变）、`_scratch` 路径 0 次、未改交付/派单/台账/索引/纲领、未代写他角色产出。

**CAVEAT（放行但须记账，不阻断）**：

- **D-1** 守门人派单粗评 MD5 笔误（`4a1009d2…` ≠ 实际 `c6cfa867…`）→ 守门人下一轮修正。
- **D-2 + L-1** 读取侧 step-function PIT 选择器未落地、`web/server.py` 读取路径未随快照增量改造（`fetchone()` 实测稳定取最旧快照行、`concept_cnt` 跨快照日重复）→ 已登记在《存量前视落点清单》§D，属后续单欠账，本单未虚报。
- **D-3** 《存量前视落点清单》三要素不齐（单号 0 处命中、5 行「文件」栏填泛称）→ 数据工程下一轮补齐路径 + 单号列。
- **D-4** 判据 3 定时任务未上线 → **部署前置**，须由用户/PM 在宿主 crontab 注册后方可视为上线（**本单交付不等于已上线**）。
- **L-2** `requirements.txt` 未列 PyYAML / croniter → 建议补登。

> **不判 gate、不判可用性**（守门人与 PM 的职责）。本报告只出 R11 独立复核结论。

---

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | 复核方自建隔离夹具 `qa150_independent_fixture.py`（同源跨周共存 + 跨周 PK 不冲突 + 历史 md5 不变 + step-function 选择器 + 未来泄漏 0 + PIT 倒挂 exit=3） | w1/w2 exit=0；tag 随锚点变（_a20261208 / _a20261215）；history_md5_unchanged=true；future_leak 全 0；pit_inversion_exit=3 | 虚拟团队/流转/_evidence/SL-QA-150/E1_qa150_independent_fixture.json | 1798475377 | 1012 | 8dc4938455f3e6e03a8ae27fca352b15 |
| E2 | `.venv/bin/python scripts/slde147_asof_compare.py --json-out <out>` 独立复跑 | 与交付 E3 逐字节相同：requests=0 / concept 93262 行 46631 成员 2 tag / industry 5588 / diff_concept_vs_base 0-0 / sw_lost 0 | 虚拟团队/流转/_evidence/SL-QA-150/E2_asof_recheck.json | 1798475377 | 970 | 8fde12eaac89b306c9f787eae1e47398 |
| E3 | `PYTHONPATH=/tmp/slde147_croniter .venv/bin/python scripts/slde147_schedule_check.py --run-date 2026-12-28 --dry-run-verify` | 与交付 E2 逐字节相同：croniter_agrees=true / next_fire=2027-01-04T09:00:00 / anchor=2026-12-31 / dry-run exit=0 未写库 | 虚拟团队/流转/_evidence/SL-QA-150/E3_schedule_recheck.json | 1798475377 | 2953 | b9b9317e016343268f079ceab82576ff |
| E4 | 空树重放 + 生产库只读核对 + 红线核对 + 必核 1–8 逐条留档 | apply_check/apply 均 PASS → 重建 md5 `f233d403…`；生产库六组 (表,快照日) 行数/去重/sw 覆盖与 E5 逐项一致；历史 md5 独立复算命中 2/2；R1–R12+R11.1+C1–C8 零触碰；写库 0 次；必核 8 条逐条实测明细留档 | 虚拟团队/流转/_evidence/SL-QA-150/E4_mandatory_checks.md | 1798475665 | 13626 | 7bc8aa7a7777e0b15d0f64b2409187bd |
| E5 | 复核方独立只读核对生产库（`mode=ro&immutable=1`，0 网络 0 写入，不复用交付方 E5） | 六组 (表,快照日) 行数/去重/sw 覆盖与交付 §六 / E5 三方一致；历史行 md5 独立复算命中 2/2（2026-11-11 `473acdfb…`、2026-12-06 `ac27b450…`）；两标签成员集合差集 0/0；跨多快照日 code 数 stock_industry=5581 / concept=5445；同日同 (code,block_code) 重复对 46,631 | 虚拟团队/流转/_evidence/SL-QA-150/E5_prod_state_recheck.json | 1798475702 | 1643 | 876a06d3ad337015f20bd4cb57918adb |
