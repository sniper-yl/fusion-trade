# 交付：SL-DE-150 · SL-DE-147 遗留收尾：读取侧 PIT 选择器 + 落点清单三要素 + requirements 补登 · 数据工程（attempt 4 返工）

> **产出会话声明**：本交付由数据工程会话按 `派单-SL-DE-150-读取侧PIT选择器与清单补全-数据工程.md` 独立完成；结论均基于本会话对生产库只读 URI 的实测、隔离夹具实跑、盘上产物重算与 `git apply --check` 复验，未代写 PM / 守门人 / R11 产出，未引用本机不存在路径。本轮**未写入生产库**，未改 `stock_daily` / `concept_membership` / `stock_industry` 任何数据行，未改快照写入脚本。
> **attempt4 返工说明**：本件为 R11 FAIL（`复核报告-SL-QA-155`）打回后的**真实返工**，非复制 attempt1/attempt3。核心改三处：① `select_concept_membership` 同日同 `(code, block_code)` 多 source_tag 去重为 1 行（代表行按 `(source_tag, vendor)` 字典序取最小，确定性输出）；② 显式留 vendor 冲突计数（`vendor_conflict_cnt` / `source_row_cnt` / 每条概念 `vendor_conflicts`），不静默丢弃冲突事实；③ 单测断言 `concept_cnt` 2→1（`test_reverse_3`、`test_normal_step_function_across_snapshots`）并补无冲突对照用例。生产库真实冲突已只读复现：**46,631 组同日同 `(code, block_code)` 多 source_tag 冲突，覆盖 21,315 个 (snapshot, code) 重复组**（5,445 个去重后冲突 code）。
> **三必答**：
> - **数据口径声明**：全部查询走生产库只读 URI `file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON`；`concept_membership` / `stock_industry` 定点查，无全表扫；生产库未受任何写入；单测夹具落 `:memory:`，不写盘。PIT 判定口径写死：信号日 t 只取 `snapshot_date <= t` 的最近快照（step-function PIT）；t 早于最早快照 → `available=false`、零行，不取最早行充数；同日同 `(code, block_code)` 去重为 1 行，`concept_cnt` = 去重后计数，vendor 冲突计数显式留档。
> - **指标来源声明**：无回测、无因子、无信号、无成交、无下单；指标/产物仅为 selector 单测、生产库只读去重对拍、web 端点修复后 smoke 与 requirements diff。
> - **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。
> **结论**：PASS —— 判据 1–6 全部达成；R11 FAIL 三项全部修复（去重、vendor 冲突计数、单测 2→1）；新增只读 PIT selector `src/data/pit_snapshot.py`（step-function，单测 7 例实跑），`web/server.py` 两处查询改走 selector 并透出 `vendor_conflict_cnt` / `source_row_cnt`，《存量前视落点清单》终稿三要素补齐，`requirements.txt` 仅增 `PyYAML`、`croniter` 两行无重复。无未达成项。

---

## 一、判据对照（派单 §四 判据 1–6 + R11 三项）

| # | 判据 | 状态 | 证据 |
|---|---|---|---|
| 1 | PIT selector 模块 + 单测实跑 | 达成 | `src/data/pit_snapshot.py`；`tests/test_slde150_pit_snapshot.py` 7 passed（E1） |
| 1a | R11 ① 同日同 `(code, block_code)` 去重为 1 行 | 达成 | `test_reverse_3`：BK001 两 source_tag → 去重后 1 行、`concept_cnt==1`；`test_normal` r2 `concept_cnt==1` |
| 1b | R11 ② vendor 冲突计数显式留档 | 达成 | `vendor_conflict_cnt`/`source_row_cnt`/`vendor_conflicts` 字段；`test_reverse_3` 断言 `vendor_conflict_cnt==1`、`source_row_cnt==2`、`vendor_conflicts==2`；`test_reverse_3b` 无冲突对照 `==0` |
| 2 | 生产库只读抽验 ≥3 code（含 bj.920000）取 `max(snapshot_date<=t)` 且无未来行 | 达成 | E2：3 code（bj.920000/sh.600000/sz.000001）selector 与手工 SQL 逐格 MATCH=True；bj.920000 as_of=2026-12-28 去重前 `concept_cnt=2` → 去重后 `concept_cnt=1` |
| 3 | `web/server.py` `/api/sector` 已改：修复后正确值 + smoke | 达成 | E3：`bj.920000` as_of=2026-12-28 → `concept_cnt=1`、`vendor_conflict_cnt=1`、`source_row_cnt=2`、concepts 仅 1 行（880951）；E5 py_compile OK |
| 4 | 落点清单三要素：`grep -c "SL-"`>0、文件列可回查、无泛称残留、行号具体 | 达成 | E4：`grep -c SL-`=24、13 文件路径全 OK；三分类统计与旧版一致 |
| 5 | `requirements.txt` diff 仅新增 PyYAML、croniter 两行且无重复 | 达成 | E4：diff 仅 +PyYAML>=6.0 / +croniter>=1.3 |
| 6 | 零越界：仅授权文件；生产库零写证据；data/ 零污染 | 达成 | patch 仅 4 文件：`src/data/pit_snapshot.py`、`tests/test_slde150_pit_snapshot.py`、`web/server.py`、`requirements.txt`；生产库全程 mode=ro+query_only |

## 二、反例门槛（3 条，逐条实跑，E1）

1. **未来行零命中**：夹具注入 `snapshot_date=2026-12-28` 行，`as_of=2026-12-01` → 结果 `snapshot_date=2026-11-11`，BK003/BK004 未来行零命中、`all(snapshot_date<=2026-12-01)` 真。`test_reverse_1_no_future_rows` PASSED。
2. **t 早于最早快照**：`as_of=2020-01-01` → `available=False`、`snapshot_date=None`、`concepts=[]`、`concept_cnt=0`，不抛异常、不取最早行充数。`test_reverse_2_t_before_any_snapshot` PASSED。
3. **同日同 (code, block_code) 多 source_tag → 去重后 1 行且 vendor 冲突计数留档**（§三-B 门槛3）：`as_of=2026-12-02` → BK001 两来源去重后 1 行、`concept_cnt==1`、`vendor_conflict_cnt==1`、`source_row_cnt==2`、`vendor_conflicts==2`，代表行 source_tag=`s_w2a`（字典序最小）。`test_reverse_3_same_day_multi_source_tag` PASSED。另 `test_reverse_3b_no_conflict_single_source`（2026-12-28 各 block 单 source）验证无冲突场景 `concept_cnt==source_row_cnt==2`、`vendor_conflict_cnt==0`。

（`test_normal_step_function_across_snapshots` 覆盖 11-11/12-01/12-02/12-28 四档 step-function 且含 R11 去重后计数；`test_stock_industry_pit_and_nodata` 覆盖行业表 PK 含 snapshot_date 的 PIT 与无数据；`test_norm_date_formats` 覆盖 `YYYYMMDD`/`YYYY-MM-DD`/非法抛 ValueError。）

## Evidence Matrix（七列）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys; print(sys.version.split()[0])" | 3.14.10 | 虚拟团队/流转/_queue/outbox/SL-DE-150.4/evidence/解释器_venv_python.txt | 1798554922 | 8 | 2222cf36cadc328f8669289d2cc6a3ea |
| E1 | .venv/bin/python -m pytest tests/test_slde150_pit_snapshot.py -v | 7 passed in 0.08s（含 R11 去重/冲突计数 2→1） | 虚拟团队/流转/_queue/outbox/SL-DE-150.4/evidence/E1_pytest.txt | 1798554516 | 1034 | ada40faa9a5d6076932698d047039a4a |
| E2 | python selector vs manual SQL cross-check read-only prod + 去重前后对拍 | 46,631 组冲突 / 21,315 重复组；bj.920000 去重前 cnt=2 → 去重后 cnt=1；3 code 全 MATCH | 虚拟团队/流转/_queue/outbox/SL-DE-150.4/evidence/E2_prod_dedup.txt | 1798554516 | 1875 | 14563ccf65bf1275dcc26c4962f9c748 |
| E3 | python TestClient /api/sector mode=stock smoke | 修复后 concept_cnt=1、vendor_conflict_cnt=1、source_row_cnt=2 | 虚拟团队/流转/_queue/outbox/SL-DE-150.4/evidence/E3_web_smoke.txt | 1798554516 | 708 | 4813e6ae5303c161458e2a770a613795 |
| E4 | grep inventory three-elements + path existence + requirements diff | SL-=24 13 paths OK diff 2 lines | 虚拟团队/流转/_queue/outbox/SL-DE-150.4/evidence/E4_inventory_req.txt | 1798554516 | 4887 | 1e1c7a9bd9abeac62e6440cfdd637f23 |
| E5 | py_compile + git apply --check + apply on clean HEAD archive | PY_COMPILE_OK APPLY_CHECK_OK 应用后 MD5 与工作区全一致 | 虚拟团队/流转/_queue/outbox/SL-DE-150.4/evidence/E5_patch_apply.txt | 1798554516 | 745 | 73b6266c1188a8cd086546756ca80d62 |

## 四、改动清单（授权文件）

1. **新增** `src/data/pit_snapshot.py`：`select_concept_membership(conn, code, as_of)` / `select_stock_industry(conn, code, as_of)`（step-function PIT，只读 SELECT，无写）；`select_concept_membership` 内含同日同 `(code, block_code)` 去重（代表行 = `(source_tag, vendor)` 字典序最小）+ vendor 冲突计数留档（`vendor_conflict_cnt` / `source_row_cnt` / 每条概念 `vendor_conflicts`）。
2. **新增** `tests/test_slde150_pit_snapshot.py`：7 用例（含 3 反例门槛 + 无冲突对照）；R11 修复后断言 `concept_cnt` 2→1。
3. **改** `web/server.py`：`/api/sector` 增 `as_of` 参数（空→今天）；`mode=stock` 两处查询改调 `pit_selector`，输出 `industry_snapshot_date` / `concepts_snapshot_date` / `concept_cnt` / `vendor_conflict_cnt` / `source_row_cnt`；`import` 增 `from src.data import pit_snapshot as pit_selector`。
4. **改** `requirements.txt`：+`PyYAML>=6.0`、+`croniter>=1.3`。
5. **附件** `虚拟团队/流转/_queue/outbox/SL-DE-150.4/attach-前视落点清单-终稿.md`：三要素补全（同 attempt1 终稿，本轮不重编）。
6. **patch** `虚拟团队/流转/_queue/outbox/SL-DE-150.4/patch-SL-DE-150-pit-selector.patch`（4 文件，从 clean HEAD `git apply --check` rc=0、应用后 MD5 与工作区全一致）。

## 五、指纹与 patch

- 全部交付物 mtime/size/MD5 当场实算，见 §三；不使用旧指纹。
- patch 从 clean HEAD 归档 `git apply --check` rc=0、应用后 4 文件 MD5 与工作区全一致（E5）。
- 指纹机出：`python3 scripts/fingerprint_check.py dump --tid SL-DE-150`。

## 六、零越界声明

- 改动仅限授权 4 文件 + 交付/附件/patch；未改 `stock_daily` / `concept_membership` / `stock_industry` 数据行；未改 `scripts/slde147_weekly_snapshot.py` 等快照写入脚本；未改 `data/`；生产库零写（只读 URI + query_only）。未触碰台账/索引/流转流水。
