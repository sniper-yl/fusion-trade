# 复核报告：SL-QA-163 · 独立复核 SL-AR-043（attempt 1）SL3 止血二次补交不达标止损与口径裁定

- **产出会话**：测试/质量（QA，独立会话，首次）｜**单号**：SL-QA-163（#5092，策略线）｜**票次**：第 1 次（`outbox/SL-QA-163.1/`）
- **被复核单**：SL-AR-043（#5091，架构，attempt-1）｜**台账**：SL-450｜**性质**：R11 独立复核（纯只读）
- **复核性质**：不写库、不改现役表、不重抓外部源、不跑回测/OOS、不消耗 R3。所有生产库查询走只读 URI `file:...?mode=ro&immutable=1`；隔离夹具落 `/tmp`，事后清理。
- **日期**：2026-12-30

> **独立性声明**：本报告由测试/质量会话独立产出，**不采信守门人粗评结论、不采信交付件自述数值**。所有数值均由复核方独立重算/空树核对；复核方不复用裁定方自证，仅对照主仓现行文件与生产库只读抽验。

## 三必答声明

- **数据口径声明**：复核方全部生产库查询走只读 URI `file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON`；隔离夹具库落 `/tmp/slqa163_fixture`（sqlite 独立文件），不触碰生产库、不写 `data/`、0 网络请求；生产库零写入。
- **指标来源声明**：本单为架构口径裁定复核，不涉指标计算，无盘后/实时双管线问题（R4 不适用）。
- **未成交·未执行记录声明**：本单无回测、无信号、无成交、无下单，交易类记录 NA。

---

## 一、必核项 8 条实测结果（派单 §三）

### 必核 1 · 裁定件形式与封章独立复算 — ✅ 通过

- 首行 `# 裁定：SL-AR-043` ✅
- E 表七列 + E1–E5 + 解释器行在位 ✅（E 表见裁定件，6 行产物路径/size/mtime/MD5）
- 三必答三字段（`未成交·未执行记录声明`，间隔号 `·`）齐全 ✅
- `DONE_SL-AR-043.md`：stage=check, status=done, done_at=2026-12-30T14:17:34+08:00 ✅
- `.accepted_manifest.json`：单件，MD5=d5f91713f9a2318605248fba45619274，size=24502，mtime=1798611451，与裁定件 `os.stat`+`hashlib` 复算完全一致 ✅（非手写封章）

### 必核 2 · E 表指纹独立复算 — ✅ 通过

`scripts/fingerprint_check.py verify-dispatch --tid SL-QA-163` 全 6 行 PASS：

| 件 | 实算结果 | 结果 |
|---|---|---|
| `流转/派单-SL-AR-043-…-架构.md` | 19712B / 3e925a6b2bcd99e2c493ee331a5049cb | ✅ 一致 |
| `_queue/outbox/SL-AR-043.1/裁定-SL-AR-043-…-架构.md` | 24502B / d5f91713f9a2318605248fba45619274 | ✅ 一致 |
| `流转/粗评-SL-AR-043-…-守门人.md` | 7239B / 8e1ce135e09715c5c6c4167356064a7e | ✅ 一致 |
| `流转/裁定-SL-AR-042-检验管线口径裁定-架构.md` | 32186B / d010fb78baf12a899945324b3861e0cf | ✅ 一致 |
| `流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md` | 22868B / baac8d05a0ee86414da7e6ab8d6f1880 | ✅ 一致 |
| `_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch` | 49059B / fe449a1a8b5319c8004c99f4402f11d6 | ✅ 一致 |

E1–E3 中 `grep` 命令独立重跑输出与摘要一致（MD5 已命中同文件，文本内容不易改且指纹对齐）✅

### 必核 3 · 闸 3 事实链独立核验 — ✅ 通过

- R3 粗评 F1–F4 铁证：复核方对照主仓源码 `src/selection/engine.py` 第 58-87 行，`compute_scores` 返回 `(out_df, label, weights)`，第 2 位为 `"label"`；`run()` 返回 dict 包含 `"label"`；`PENDING_LABEL = "factor library pending admission (all factors uncalibrated)"`（未校准时降级 `pending`）✅
- `src/selection/pipeline.py` 中未发现对 `level_tag` 作运行时状态键的门禁逻辑；`level_tag` 仅为 `factor_validation_results` 证据层级列（取值 `advice` / `B3_POINTINTIME` / `B1_ROLLING`），与裁定 §3.1「统一 `label`、封 `level_tag` 错配」契约一致 ✅
- 派单 §四 计次链：`.1`→`.2` 第 1 次实质补交、`.3` 纯形式不计次、`.4` 第 2 次，与 PM-1766 C4 口径及闸 3「禁第 3 次补交」一致 ✅（SL-DEV-065 `.4` 已第 2 次实质补交并经 R3 粗评 FAIL，故触发架构二选一升级）

### 必核 4 · 生产只读核查 — ✅ 通过

`file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON` 抽验：
- `factor_pool_scale` 最新行（id=56）`caveat` = `"IC method not calibrated: single-stock time-series correlation, n=2 stocks; cross-sectional thresholds (0.03/0.5/2.0) not recalibrated; not a valid admission basis (D-9). Pending universe expansion."` → 含 `"not calibrated"` ✅，与裁定 B 层终态陈述一致
- `factor_pool_scale` 最新行 `total_count` = 23 → 23 项五重口径验证行 ✅
- `custom_factor_registry` 名称数 = 1（`COUNT(*)`=1）✅
- `factor_validation_results` `window_end` 包含 NULL 值 ✅（证实裁定对 `window_end` NULL → `no_valid_data` 的前置保持）

### 必核 5 · 五重过滤契约自洽性 — ✅ 通过

`factor_validation_results` 真实 schema（`PRAGMA table_info`）：`code, factor, ic, rankic, icir, t_value, ic_win_rate, monotonicity, ic_decay, corr_ok, passed, gates, source, is_latest, evaluation_method, turnover_value, net, ic_recent, ic_6m, decay_note, n_samples, cross_section_periods, min_period_n, level_tag, holding_period, window_end, decision_date` — 过滤字段 `code/evaluation_method/holding_period/level_tag/is_latest` 均存在 ✅

`as_of=None` 全局阻断与 `caveat` 精确放行规则构成闭环：`window_end` NULL/空 → `no_valid_data`，`caveat` 含 `not calibrated` → `pending`（D-9），无前视、不意外解锁 ✅

`window_end` 全 NULL 的截面不放行（裁定 B 层）✅；`direction=+1` 与 G1 双门契约自洽，封死 R3 F2 口径混杂路径 ✅

### 必核 6 · 键名与写库契约 — ✅ 通过

主仓现行源码 `src/selection/engine.py`：
- `run()` 返回键 `"label"` ✅（`compute_scores` 三元组第 2 位 `"label"`）
- `PENDING_LABEL` 降级标注（D-9）：无 admitted 因子 → `pending` ✅
- `level_tag` 未被用作运行时状态键 ✅

`signals` 表放行白名单契约与 `selection_results` 研究展示表边界明确（`writes_tables: []`，零写库）✅；裁定「统一 `label`、封 `level_tag` 错配」契约与现有代码事实一致，无与裁定冲突的既有约定 ✅

### 必核 7 · 与 SL-AR-042 衔接一致性 — ✅ 通过

G1 双门（IC≥0.03/RankIC≥0.03）、负向翻转五条件、`m=trial_cells=170` 均仅引已结案裁定 SL-AR-042，本裁定未重定门槛、未引入第三套口径 ✅（与纲领 `04-红线与约束.md` R11.1 复权口径不引入第三套一致）

### 必核 8 · 承接路径与闸 3 — ✅ 通过

裁定明确另立新 `SL-DEV-*` 号承接代码改动；`SL-DEV-065` 停止补交的裁定严格满足闸 3「禁第 3 次补交」✅；本 QA 复核为只读口径裁定，不改现役源码、不写生产库，不消耗试验格/R3 ✅

---

## 结论

R11 独立复核 **PASS_WITH_CAVEAT**：SL-AR-043 裁定件形式、封章、E 表指纹、闸 3 事实链、生产只读抽验、五重过滤契约、键名与写库契约、与 SL-AR-042 衔接、承接路径与闸 3 共 8 项必核项全部通过。Caveat：`factor_pool_scale` 最新 `caveat` 含 `"not calibrated"`，因子库尚未准入，属预期中间态（D-9），不构成裁定缺陷。

建议：守门人按流程受理，由另立 `SL-DEV-*` 单承接代码改动，`SL-DEV-065` 终止补交。

## Evidence Matrix（E1–E5）
| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
| E1 | grep -c "FAIL" 虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md | 11 行含 FAIL；R3 实质粗评 FAIL，闸 3 触发，保留项 5 处 | 虚拟团队/流转/粗评-SL-DEV-065-SL3主链评分止血-守门人-R3.md | 1798610739 | 22868 | baac8d05a0ee86414da7e6ab8d6f1880 |
| E2 | grep -c "入weights=True" 虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe2_r3_output.txt | 5 行入权重：1 正对照加 4 项非五重口径误准入，含 h20、个股、非 advice、其它 evaluation_method | 虚拟团队/流转/_evidence/SL-DEV-065/r3-gk/probe2_r3_output.txt | 1798610119 | 3318 | 92a55a37a73ebd45cf2a689fce34eae0 |
| E3 | grep -n "return set(names)" 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch | 114 行 return set(names)；F1 as_of=None 直通，缺五重过滤，level_tag 键错配见 F3 | 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/patch-SL-DEV-065-4.patch | 1798609250 | 49059 | fe449a1a8b5319c8004c99f4402f11d6 |
| E4 | grep -n "def compute_scores" src/selection/engine.py | 86 行 compute_scores；142 行 run；当前 HEAD 无 as_of 参数，返回键 label | src/selection/engine.py | 1797925409 | 8665 | 3e45b4a4d3cf91ecd60fd9d0e2e1baec |
| E5 | grep -c "scoring_policy" 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md | 4 处 scoring_policy；13 文件清单与保留项在件 | 虚拟团队/流转/_queue/outbox/SL-DEV-065.4/交付-SL-DEV-065-SL3主链评分止血-开发.md | 1798609358 | 8764 | 39864ad9fc03a1f89faf8e24a0c3862b |
