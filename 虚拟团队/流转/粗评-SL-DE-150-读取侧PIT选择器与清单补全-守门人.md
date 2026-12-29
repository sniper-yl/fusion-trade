# 粗评：SL-DE-150 · SL-DE-147 遗留收尾：读取侧 PIT 选择器 + 落点清单三要素 + requirements 补登 · 数据工程

- 单号：SL-DE-150（#5077，策略线）｜**性质**：代码改动（PIT 选择器 + web 读取方）+ 清单三要素 + 依赖补登｜**粗评方**：守门人｜**日期**：2026-12-29（回合 SL-416）
- 承接交付件：`outbox/SL-DE-150.1/交付-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（6,978 B / `455de22d0015bb57224878cd52edf7e2`，与 accepted_manifest 一致）
- 配套 patch：`patch-SL-DE-150-pit-selector.patch`（17,485 B / `566713e400ef559be3278b9ef0c4a0ed`，仅 4 文件）；附件：`attach-前视落点清单-终稿.md`（7,962 B / `03954059a744c150abb550e2ed9b93f7`）
- 派单件：`派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md`（12,290 B / `11ecfa28f7803e5f0c917dfe0c78e92d`）
- **标注：本粗评为「自查，非独立复核」。R11 独立复核派 `SL-QA-155`（#5080），本粗评结论不替代 R11。**
- **结论：PASS（放行 R11）。** 判据 8/8、反例 4/4；守门人复跑 pytest 6 passed、patch 反向核验 rc=0、requirements diff 仅 2 行、清单 grep 24/0、E2 抽验 6/6 MATCH。无阻断 CAVEAT。

## 一、受理检查（流程合规）

| 项 | 结果 | 证据 |
|---|---|---|
| 件名 / 首行 / 三必答 | ✅ | `交付-SL-DE-150-…md` 首行 `# 交付：SL-DE-150 · …`；产出会话声明 + 三必答（数据口径 / 指标来源 / 未成交·未执行）齐 |
| 封票回执 | ✅ | `DONE_SL-DE-150.md` 251 B：task_id=SL-DE-150、stage=check、role=de、status=done，done_at 2026-12-29T08:32:18+08:00；accepted 08:33 |
| 指纹 / MD5 | ✅ | 交付 6,978 B `455de22d…` 与 `.accepted_manifest.json` 一致；patch 17,485 B `566713e4…` 一致；附件 7,962 B `03954059…` |
| Evidence Matrix | ✅ | E1–E5 齐（E1 942 B `72732ee2…`、E2 620 B `07473c33…`、E3 897 B `83f607fb…`、E4 1,114 B `985fc57e…`、E5 238 B `38509ee5…`）；七列 + mtime 纯整数 |
| 零越界 | ✅ | patch 仅 4 文件：`src/data/pit_snapshot.py`（5,984 B）、`tests/test_slde150_pit_snapshot.py`（6,480 B）、`web/server.py`、`requirements.txt`；未写生产库（声明）；de 未执行 git add（R7） |
| 派单原文版本 | ✅ | 12,290 B / `11ecfa28…` 与派单登记一致 |

## 二、判据对照（8/8 + 反例 4/4）

| # | 判据 | 结果 | 守门人自查证据 |
|---|---|---|---|
| 1 | selector 测试五项全过 | ✅ | `.venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -q` → `6 passed in 0.08s`（E1 同）；夹具覆盖 t<最早快照 / 两快照之间 / 快照日 / 同日多 block_code / 未来行零命中 / 日期格式 |
| 2 | 只读抽验 ≥3 code 与手工 SQL 一致 | ✅ | E2：2 as_of × 3 code 共 6 行全 MATCH=True（bj.920000 2026-12-01 ind_sd=2026-11-11 cnt=2；2026-12-28 ind_sd=2026-12-28；sh.600000 / sz.000001 一致） |
| 3 | `web/server.py` 已改 + 修复前后对比 + smoke | ✅ | E3：OLD bj.920000 fetchone 旧行（ind 2026-11-11）concept_cnt=6（重复计）→ NEW as_of=2026-12-01 cnt=2；OLD sh.600000 cnt=28 → NEW 24；sh.600000 as_of=2026-12-28 取 12-28 行；语法/import smoke 通过 |
| 4 | 清单三要素 | ✅ | E4：`grep -c "SL-"`=24、`grep -c "源码符号"`=0、13 文件路径全部 OK、三分类统计不变（终稿 7,962 B `03954059…`） |
| 5 | requirements diff 仅新增 PyYAML、croniter 两行且无重复 | ✅ | `git diff requirements.txt` 仅 +`PyYAML>=6.0`、+`croniter>=1.3`；E4 查重 NONE_PRESENT |
| 6 | 零越界：仅授权文件；生产库零写；data/ 未入 git | ✅ | patch `diff --git` 仅 4 文件（上文）；交付声明只读 URI；`git status` 无 data/ 变更 |
| 7 | patch 空树 apply 通过、重建文件 MD5 一致 | ✅ | 守门人对工作区已应用改动做 `git apply --reverse --check` rc=0；`grep '^diff --git'` 4 文件；E5 py_compile OK |
| 8 | Evidence Matrix 七列、mtime 整数、三必答、dump 指纹、DONE | ✅ | 交付 Evidence Matrix E1–E5；指纹由 `python3 scripts/fingerprint_check.py dump --tid SL-DE-150` 机出；DONE stage=check status=done |

反例 4/4：交付 §三-B 逐条实跑（含未来行零命中 / 早于最早快照 available=false / 同日多 source_tag 去重）；守门人复跑单测中对应 test 通过。

## 三、守门人自查记录（非独立复核）

- 复跑单测：`6 passed in 0.08s`。
- patch 核验：`git apply --reverse --check patch-SL-DE-150-pit-selector.patch` rc=0（工作区 = 已应用态）；patch 只含 4 个文件。
- `git diff requirements.txt`：仅 `+PyYAML>=6.0`、`+croniter>=1.3`。
- 清单终稿：`grep -c SL-` = 24；`源码符号` 出现 0 行；E4 所列 13 路径存在；字符串全文 `SL-` 出现 31 次（一条行内可多次，grep -c 计行 24，与判据一致）。
- `web/server.py`：新增 `from src.data import pit_snapshot as pit_selector` 并改造两处查询（含 as_of 参数路径）。

## 四、CAVEAT 与转 R11 必核点

- 本单无阻断 CAVEAT。R11（SL-QA-155）须独立重跑：selector 边界语义（未来行零命中、无快照 available=false、同日去重）、web 两查询修复前后对拍、requirements diff、清单 grep、patch 反向 apply。
- 提醒：`web/server.py` 改动会影响 `/api/sector` 输出（as_of 缺省回退行为由 selector 决定），QA 须核缺省 as_of 不引入未来数据。
