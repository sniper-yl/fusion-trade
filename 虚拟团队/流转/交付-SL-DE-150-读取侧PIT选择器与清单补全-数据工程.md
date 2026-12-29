# 交付：SL-DE-150 · SL-DE-147 遗留收尾：读取侧 PIT 选择器 + 落点清单三要素 + requirements 补登 · 数据工程

> **产出会话声明**：本交付由数据工程会话按 `派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md` 独立完成；结论均基于本会话对生产库只读 URI 的实测、隔离夹具实跑、盘上产物重算与 `git apply --check` 复验，未代写 PM / 守门人 / R11 产出，未引用本机不存在路径。本轮**未写入生产库**，未改 `stock_daily` / `concept_membership` / `stock_industry` 任何数据行，未改快照写入脚本。
> **三必答**：
> - **数据口径声明**：全部查询走生产库只读 URI `file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON`；`concept_membership` / `stock_industry` 定点查，无全表扫；生产库未受任何写入；单测夹具落 `:memory:`，不写盘。PIT 判定口径写死：信号日 t 只取 `snapshot_date <= t` 的最近快照（step-function PIT）；t 早于最早快照 → `available=false`、零行，不取最早行充数。
> - **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标/产物仅为 selector 单测、生产库只读对拍、web 端点 before/after 与 requirements diff。
> - **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。
> **结论**：PASS —— 判据 1–6 全部达成；新增只读 PIT selector `src/data/pit_snapshot.py`（step-function，单测 6 例 + 反例门槛 3 条实跑），`web/server.py` 两处查询改走 selector（修复 `fetchone()` 取旧快照行 + 跨快照重复计数），《存量前视落点清单》终稿三要素补齐（`grep -c SL-`=24、零泛称残留、路径全可回查），`requirements.txt` 仅增 `PyYAML`、`croniter` 两行无重复。无未达成项。

---

## 一、判据对照（派单 §四 判据 1–6）

| # | 判据 | 状态 | 证据 |
|---|---|---|---|
| 1 | PIT selector 模块 + 单测实跑 | 达成 | `src/data/pit_snapshot.py`；`tests/test_slde150_pit_snapshot.py` 6 passed（E1） |
| 2 | 生产库只读抽验 ≥3 code（含 bj.920000）取 `max(snapshot_date<=t)` 且无未来行 | 达成 | E2：3 code × 2 as_of，selector 与手工 SQL 逐格 MATCH=True |
| 3 | `web/server.py:2705-2714` 已改：修复前复现 + 修复后正确值 + smoke | 达成 | E3：修复前旧值（bj.920000 ind=2026-11-11 / cnt=6 跨快照重复）→ 修复后按 as_of 正确值；E5 py_compile OK |
| 4 | 落点清单三要素：`grep -c "SL-"`>0、文件列可回查、无泛称残留、行号具体 | 达成 | E4：`grep -c SL-`=24、`grep -c 源码符号`=0、13 文件路径全 OK；三分类统计与旧版一致 |
| 5 | `requirements.txt` diff 仅新增 PyYAML、croniter 两行且无重复 | 达成 | E4：diff 仅 +PyYAML>=6.0 / +croniter>=1.3，查重 NONE_PRESENT |
| 6 | 零越界：仅授权文件；生产库零写证据；data/ 零污染 | 达成 | patch 仅 4 文件：`src/data/pit_snapshot.py`、`tests/test_slde150_pit_snapshot.py`、`web/server.py`、`requirements.txt`；生产库全程 mode=ro+query_only |

## 二、反例门槛（3 条，逐条实跑，E1）

1. **未来行零命中**：夹具注入 `snapshot_date=2026-12-28` 行，`as_of=2026-12-01` → 结果 `snapshot_date=2026-11-11`，BK003/BK004 未来行零命中、`all(snapshot_date<=2026-12-01)` 真。`test_reverse_1_no_future_rows` PASSED。
2. **t 早于最早快照**：`as_of=2020-01-01` → `available=False`、`snapshot_date=None`、`concepts=[]`、`concept_cnt=0`，不抛异常、不取最早行充数。`test_reverse_2_t_before_any_snapshot` PASSED。
3. **同日同 (code, block_code) 多 source_tag**：`as_of=2026-12-02` → BK001 两来源全收、`concept_cnt==len(concepts)==2`，不丢不重不跨日重复计数。`test_reverse_3_same_day_multi_source_tag` PASSED。

（另 `test_normal_step_function_across_snapshots` 覆盖 11-11/12-01/12-02/12-28 四档 step-function；`test_stock_industry_pit_and_nodata` 覆盖行业表 PK 含 snapshot_date 的 PIT 与无数据；`test_norm_date_formats` 覆盖 `YYYYMMDD`/`YYYY-MM-DD`/非法抛 ValueError。）

## 三、Evidence Matrix（七列）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | .venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -v | 6 passed in 0.08s | 虚拟团队/流转/_evidence/SL-DE-150/E1_pytest.txt | 1798504124 | 942 | 72732ee2b4d330c727ae06f54b8c6457 |
| E2 | python selector vs manual SQL cross-check read-only prod | 3 code x 2 as_of all MATCH=True | 虚拟团队/流转/_evidence/SL-DE-150/E2_prod_spotcheck.txt | 1798504136 | 620 | 07473c33440ef614795765752fb993ed |
| E3 | python TestClient /api/sector mode=stock before-after | OLD fetchone old-row cnt=6/28; NEW as_of correct | 虚拟团队/流转/_evidence/SL-DE-150/E3_web_before_after.txt | 1798504168 | 897 | 83f607fb3112dce4c7c76f7f8dca27a5 |
| E4 | grep inventory three-elements + path existence + requirements diff | SL-=24 源码符号=0 13 paths OK diff 2 lines | 虚拟团队/流转/_evidence/SL-DE-150/E4_inventory_req.txt | 1798504175 | 1114 | 985fc57e755df10344dd248bb4c2ced4 |
| E5 | py_compile + git apply --check --reverse patch | COMPILE_OK REVERSE_OK_rc=0 patch 17485B | 虚拟团队/流转/_evidence/SL-DE-150/E5_patch_smoke.txt | 1798504179 | 238 | 38509ee54fe1a02ac89864d40454a245 |

## 四、改动清单（授权文件）

1. **新增** `src/data/pit_snapshot.py`：`select_concept_membership(conn, code, as_of)` / `select_stock_industry(conn, code, as_of)`（step-function PIT，只读 SELECT，无写）。
2. **新增** `tests/test_slde150_pit_snapshot.py`：6 用例（含 3 反例门槛）。
3. **改** `web/server.py`：`/api/sector` 增 `as_of` 参数（空→今天）；`mode=stock` 两处查询改调 `pit_selector`，输出 `industry_snapshot_date` / `concepts_snapshot_date` / `concept_cnt`；`import` 增 `from src.data import pit_snapshot as pit_selector`。
4. **改** `requirements.txt`：+`PyYAML>=6.0`、+`croniter>=1.3`。
5. **附件** `虚拟团队/流转/_queue/outbox/SL-DE-150.1/attach-前视落点清单-终稿.md`：三要素补全。
6. **patch** `虚拟团队/流转/_queue/outbox/SL-DE-150.1/patch-SL-DE-150-pit-selector.patch`（4 文件，从 clean HEAD `git apply --check` rc=0）。

## 五、指纹与 patch

- 全部交付物 mtime/size/MD5 当场实算，见 §三；不使用旧指纹。
- patch 从 clean HEAD 归档 `git apply --check` rc=0、当前工作区 `--reverse` rc=0（E5）。
- 指纹机出：`python3 scripts/fingerprint_check.py dump --tid SL-DE-150`。

## 六、零越界声明

- 改动仅限授权 4 文件 + 交付/附件/patch；未改 `stock_daily` / `concept_membership` / `stock_industry` 数据行；未改 `scripts/slde147_weekly_snapshot.py` 等快照写入脚本；未改 `data/`；生产库零写（只读 URI + query_only）。