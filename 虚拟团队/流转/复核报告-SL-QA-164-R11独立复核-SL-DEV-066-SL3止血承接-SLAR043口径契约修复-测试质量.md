# 复核报告：SL-QA-164 · R11 独立复核 SL-DEV-066 SL3 止血承接（SL-AR-043 口径契约修复）· 测试质量

> **单号**：SL-QA-164（策略线 #5094）｜**被复核单**：SL-DEV-066（#5093）｜**R11 依据**：派单 SL-QA-164 §六（R11 适用）
> **本报告**：第 2 次（attempt 2）独立重做｜**复核日期**：2026-12-30
> **复核基线**：自建隔离 worktree `/tmp/qa164-review`，detached at `a33bde69`（clean），`git apply --check` 通过后应用 `patch-SL-DEV-066-1.patch`
> **性质**：纯只读复核。未写生产库、未改现役源码、未跑回测/OOS、未校准、未消耗试验格、未产生交易指令。

## 三必答

- **数据口径声明**：生产库全程只读（`file:...?mode=ro&immutable=1` + `PRAGMA query_only=1`），未写、未复制、未快照、未做 integrity_check/count(*) 全表扫；生产库复核前后 size=9,375,498,240 B、mtime=2026-12-30 01:36:14 未变，`signals`=1005 行、`selection_results`=1007 行未变。全部施工验证在 `/tmp` 隔离 worktree + `tmp_path` 级 sqlite 夹具中完成，`writes_tables=[]`；未访问分钟线库。
- **指标来源声明**：本单为 R11 独立复核，不做回测、不做因子计算试验、不校准、不寻优、不消耗试验格。G1 双门口径取 SL-AR-043 §2.2（沿用 SL-AR-042 §〇 第 2 条）`IC≥0.03 且 RankIC≥0.03`（双门、不取绝对值、不翻转）；不准入代理项 `passed` 仅保留原值、不消费。
- **未成交·未执行记录声明**：本复核无未成交/未执行记录；`signals` 与 `selection_results` 在全部夹具实跑中仅在 admitted 正对照下产生 1 行（机制验证用），未向任何生产库写入。无回测、无委托、无成交记录。

## §一 复核对象与取证基线

五份取件指纹重算与派单登记**逐项一致**（size/mtime/MD5 全同）：

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `派单-SL-DEV-066-…-开发.md` | 17,225 | 1798619827 | `f183be7d28bcf9655dd455a2b43f74a7` |
| `交付-SL-DEV-066-…-开发.md` | 14,973 | 1798626112 | `e12cc4e8691e7f2bb860d94e4972bf5c` |
| `粗评-SL-DEV-066-…-守门人.md` | 5,349 | 1798633737 | `06cf1912c26ad68012a9e8c7fb1c1503` |
| `裁定-SL-AR-043-…-架构.md` | 24,361 | 1798624271 | `573bb4d18f7fb0f7c2ad0ac78fba4561` |
| `patch-SL-DEV-066-1.patch` | 78,087 | 1798626112 | `07044be9680d695a3d0abb804fedc0d4` |

变更集核对（`git apply` 后 `git diff --stat` + 未跟踪 3 件）：**13 文件 = 10 修改 + 3 新增**，与 E6-1 逐行一致（`src/backtest/engine.py` 11、`src/scheduler/s14.py` 16、`src/selection/engine.py` 325、`src/selection/pipeline.py` 62、`src/signals/generator.py` 48、`tests/test_s3_selection.py` 344、`web/server.py` 17、`web/src/api.ts` 2、`web/src/components/WatchView.tsx` 5、`web/src/copy.ts` 4、`src/selection/scoring_policy.py` 136、`tests/test_sldev066_outlets.py` 248、`tests/test_sldev066_scoring.py` 236）。未出现他单文件、`data/`、台账/索引改动；`web/dist/index.html` mtime 2026-12-19 未被覆盖（隔离构建输出在 `.worktrees/SL-DEV-066/web/dist-verify`）。

## §二 判据逐项结论（7 条 + A/B 门槛）

| 判据 | 结论 | 关键实测 |
|---|---|---|
| 1 C1 七项 SQL 硬过滤 + G1 + 方向 + as_of fail-closed + caveat 允许清单 + 三态枚举 | **PASS** | 7 条件全部落在 SQL `WHERE`（`engine.py:36-46` `_FIVE_FILTER_SQL`/`:156` 拼接）；9 例逐项反例（因子名/is_latest/code/evaluation_method/holding_period/level_tag/window_end NULL/未来/空白）全部不命中；G1 7 例（双低、单门低×2、异号×2、双强负、恰好 0.03 边界）全符；`as_of=None`/不可解析 → 空集 + pending；caveat 6 例（含 `Calibrated_OK`、尾部冗余、任意微调）仅 `calibrated_ok` 放行；枚举 admitted/pending/no_valid_data 与 AR §2.6 一致 |
| 2 C2 键名统一（`label`，禁 `level_tag` 作运行键）+ CLI 文案 | **PASS** | `res.get("level_tag")` 运行期用法 0 处；`engine` CLI 实跑 stdout 含精确行 `verification_status: 未校准，仅供研究` |
| 3 C3 `pipeline --as-of`/派生 + 缺失 fail-closed + pending 0 写 + N5 重入 | **PASS** | 无 as_of → 打印 fail-closed 提示、`signals`=0/`selection_results`=0；无准入行 → pending、0 写；admitted 夹具首跑/次跑 `signals`=1/1（幂等） |
| 4 C4 三态 `verification_status` + 旧记录只读 + 界面明示 | **PASS_WITH_CAVEAT** | API 三态 JSON 均 `未校准，仅供研究`（E4 三份 JSON MD5 与交付登记一致）；`selection_results` 仅 INSERT 新 batch、无 UPDATE/DELETE；隔离构建 bundle 同时含新文案（WatchView/服务端）；**残留**：`src/scheduler/s14.py:38` `UNVERIFIED` 常量仍为旧文案（写入 `postclose_runs` 并被 s14 JSON 返回），`web/src/components/DashboardView.tsx:685` 旧文案（不在本单 13 文件范围） |
| 5 C5 评分集合（23 项：12 keep / 10 水平量退出 / 1 重复组） | **PASS** | `scoring_policy.FACTOR_META` 23 项、direction 全 +1、12/10/1；重复组等价经源码公式核实（`boll_mid = close.rolling(20).mean()` ≡ `ma_20`；`vol_ratio`/`turnover_anomaly` 同为 `volume/rolling(20).mean()`），E5 数值探针 `max|diff|=0.0` 佐证 |
| 6 C6 交付范围与可复现性 | **PASS** | 洁净基线应用 patch 无冲突，13 文件；`__pycache__`/夹具未污染主干（worktree 内新生成）；交付件 14 份 E 证据 size/MD5 与登记 14/14 一致 |
| 7 B 负向门槛（反例必须被拒/停） | **PASS** | 自建 32 例探针全 PASS（0 FAIL）：七项条件反例 9、G1 7、caveat 6、as_of 2、registry 反例 2、`passed` 干扰 2、行级 NaN 2 |

回归（红线 2）：**独立实跑，未采信交付方数字**。同一命令在同机两 worktree（baseline `a33bde69` vs 应用 patch）对比：baseline `36 failed / 485 passed / 1 skipped / 18 errors`，patched `30 failed / 531 passed / 1 skipped / 18 errors`；失败集合差集 **新增失败 0**、**修复 6**（`test_s3_selection.py` 中旧契约用例：等权/排名/pending/持久化 6 例）。3 个文件在基线即 collection error（`NameError: Path`），与本 patch 无关，已 `--ignore` 排除并记录。

## §三 独立复现明细（不引用交付方测试文件）

1. **七项 SQL 硬过滤**：构造「全部条件合规」正对照 → `label=admitted`、2 行 `factor_status=admitted`；逐项把单一条件改成不合规 → 全部 `label=pending`、0 行、0 信号（E1 N1–N9）。
2. **G1 双门**：`(0.02,0.02)/(0.02,0.05)/(0.05,0.02)/(-0.05,0.06)/(0.05,-0.06)/(-0.05,-0.06)` → pending；`(0.03,0.03)` → admitted（边界含等号）。生产样本 `limit_streak`（ic=0.0361、rankic=-0.0011）同属异号，按口径不得准入。
3. **caveat 允许清单**：仅 `caveat.strip() == "calibrated_ok"` 放行；`IC method not calibrated…`（生产现文案）、`not calibrated`、`已校准`、`Calibrated_OK`、`calibrated_ok; extra` 均阻断；无 `factor_pool_scale` 行亦阻断。
4. **行级 NaN**：整行 NaN → `score=NaN`、`factor_status=no_valid_data`，`run()` 与三处消费者再按 admitted 过滤，不产信号（E5 5-5）；混合面板得到 `['admitted','no_valid_data']` 两态并排除后者。
5. **CLI 五场景**：engine admitted（写 1 行 selection、0 信号）/ engine 无 as_of（pending、0 写）/ pipeline admitted（1 信号，重跑仍 1 信号）/ pipeline 无 as_of（0 写）/ pipeline 无准入行（0 写）。
6. **聚焦测试**：`test_sldev066_outlets.py` 11 + `test_sldev066_scoring.py` 28 + `test_s3_selection.py` 9 = **48 passed**（独立复跑）。

## §四 生产只读核对（复核方独立查询，与 AR-043 §1.2 一致）

| 项 | 实测 |
|---|---|
| 五重过滤命中行 | 23 |
| 七项过滤（含 `window_end IS NOT NULL AND trim<>''`） | **0** |
| `passed=1` | 0 |
| IC/RankIC 双正 | 0 |
| 双负 | 20 |
| 异号 | 3 |
| `ic≥0.03 且 rankic≥0.03` | 0 |
| `window_end` 取值 | 全 `NULL`（DISTINCT = `(None,)`） |
| 最新 `factor_pool_scale.caveat` | 长句含 `not calibrated…`（非 `calibrated_ok`） |
| `custom_factor_registry` | `['gtja191_171']` |
| `universe_snapshot` 最大 `rebalance_date`(included=1) | 2026-11-20 |
| `factor_validation_results` 是否有 `factor_status` 列 | **无**（该列不存在，状态为 Python 层枚举；本 patch 未改库结构，与 E4 一致） |
| `signals` / `selection_results` 行数 | 1005 / 1007（复核前后不变） |

**生产语义结论**：在当前生产数据下，七项过滤命中 0 行且 caveat 未放行 → `label=pending`、`selected=[]`、`signals` 0 行。**止血目标达成**（不再产出未校准信号）；同时意味着策略线在 `window_end` 回补与 caveat 放行前**无任何 S3 输出**，这是 AR-043 §1.2「不存在不放宽约束的真实正对照来源」的必然结果，非实现缺陷，但须由守门人/PM 明确后续数据回补单。

## §五 C4 界面与产物证据核查

- API 三态（有结果批次 / 仅存量历史 / 空）：三份 JSON 均 `verification_status="未校准，仅供研究"`；`web/server.py:52` 与 `api.ts`/`copy.ts` 常量一致。
- 隔离构建（`web/dist-verify`，Vite 输出 2026-12-30 18:08）含新文案；DOM 文本证据存在；截图 `E4_watchview_screenshot.png` 88,717 B 存在（本复核不具备图像识读能力，未对像素内容作断言，仅核文件存在与指纹）。
- **残留旧文案（C4 扣分项）**：①`src/scheduler/s14.py:38` 常量 `UNVERIFIED = "未验证 · 仅供研究参考"`（本单在改文件，被 `:187/:201/:212/:261` 使用，写入 `postclose_runs` 并在 s14 JSON 返回）——与「全文统一为未校准，仅供研究」不一致；②`web/src/components/DashboardView.tsx:685` 旧文案仍在构建产物中（该文件不在本单 13 文件范围，§七 亦规定「不改其他页面」）；③`web/server.py:3445` 为文档串残留（非运行路径）。
- 主仓 `web/dist/index.html` mtime 2026-12-19，未在本次施工中被覆盖。

## §六 缺陷与注意事项（不改变 PASS 判定）

- **C-1（建议同批修正，1 处常量）**：`s14.py` 的 `UNVERIFIED` 仍为旧文案。若严格按 C4「界面/报告明示」判定，此项应视为未完全满足；建议改为引用 `engine.UNVERIFIED_TEXT` 或 `web.UNVERIFIED`，单常量改动、零逻辑影响。
- **C-2（设计限制，需知悉）**：`generator.__main__` 调用 `run(codes)` 未传 `as_of`，因此该 CLI 在任何数据下恒为 pending、恒 0 信号。fail-closed 正确，但该入口实际不可产出结果；若需可用，应比照 `pipeline` 增加 `--as-of` 或派生逻辑（另单，不属本单范围）。
- **C-3（契约注意）**：`compute_scores` 的返回 df 会保留 `no_valid_data` 行（仅打状态、不补齐分数）。安全性依赖调用方过滤；现存 3 处消费者（`run`/`pipeline`/`s14`/`server`）均已过滤，新增调用方须沿用同一门禁。
- **C-4（行为说明）**：`selection_results` 重跑按新 batch 追加（由「仅 INSERT 新 batch、不 UPDATE/DELETE 旧行」推得），单测量：首跑 1 行、次跑 2 行；`signals` 同输入重入幂等（1→1）。非缺陷，记录以免误判为重复写入。
- **C-5（后果提示）**：见 §四，S3 在无 `window_end` 数据期间恒 pending。止血达成，但策略线无产出，需数据侧排期。

## §七 结论

结论：PASS_WITH_CAVEAT（附条件通过）

**PASS_WITH_CAVEAT（附条件通过）**：C1、C2、C3、C5、C6 与全部 B 类负向门槛经独立复现成立；C4 在范围内成立但存在 1 处在改文件的旧文案残留（C-1）与 1 处范围外页面残留。核心止血语义（七项过滤 + G1 双门 + as_of fail-closed + caveat 精确放行 + 0 写门禁）无实质缺陷，**建议按 PASS 收口**，C-1 作为同批/后续小改条件，C-2/C-3/C-5 登记为知悉项。

若 PM 认为 C4「全文不得出现旧文案」应作为硬门，则本报告结论需改判为 FAIL（仅限 C-1 单点，1 处常量），其余判据不受影响。此判断点交守门人裁定，复核方不代拍。

## §八 未覆盖与边界

- 未做回测/OOS、未做正式统计检验、未验证因子经济学有效性（AR-043 §1.2 已判「无合规正对照来源」）。
- 未在真实浏览器渲染截图上做像素级核对（本角色无图像识读能力），C4 界面结论基于 DOM 文本、API JSON 与构建产物文本。
- 未复核 `DS-*` 线与他单改动；`web/dist` 现网构建未执行（遵守 AGENTS.md §七 与 AR-043 §3.4）。
- 生产结论仅基于 2026-12-30 时点快照，数据回补后需重跑。

## §九 attempt 1（已 accepted）报告与本报告的差异（提请 PM/守门人注意）

`outbox/SL-QA-164.1` 已于 2026-12-30 20:49 机械体检通过并 accepted（报告 MD5 `94115726ac33de30da1dfeae6b6183a3`）。经本次实跑比对，该报告存在 3 处与实测不符：

1. **G1 口径写错**：该报告写 `IC≥0.03 且 coverage≥0.8`；AR-043 §2.2 与代码实际为 `IC≥0.03 且 RankIC≥0.03`（无 coverage 项，`engine.py:31-33`）。
2. **测试计数与构成不符**：该报告写「39 passed（outlets 18 + scoring 21）」；实测为 outlets 11 + scoring 28（+ `test_s3_selection.py` 9 = 48）。总数巧合接近，分项与文件构成错误。
3. **证据不实**：其 Evidence Matrix E1 产物路径指向交付方交付件本身，而非独立测试输出；且全篇未验证七项 SQL 过滤、G1 双门、as_of fail-closed、caveat 允许清单、B 类负向、回归对比、生产只读数字与 C4 三态。

据此，本次 attempt 2 按派单独立重做，全部结论以本报告 §二–§五 的机出证据为准；attempt 1 的 PASS 效力建议由 PM/守门人依本报告 §九 重新裁定。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | 虚拟团队/流转/_evidence/SL-QA-164/E0_interpreter.txt | 1798636809 | 15 | b701ed1bd823fffa52594f323a9e488e |
| E1 | `.venv/bin/python E1_probe_script.py /tmp/qa164-review` | 32 例探针 32 PASS / 0 FAIL（P1 正对照 + 七项条件反例 9 + G1 7 + caveat 6 + as_of 2 + registry 2 + passed 2 + NaN 2）；GATE 三例均 [] | 虚拟团队/流转/_evidence/SL-QA-164/E1_probe_results.txt | 1798637034 | 5531 | 8300d34556353f64cbbc07d3d88b94f3 |
| E2 | `.venv/bin/python -m pytest tests/ -q -p no:randomly --tb=no`（baseline a33bde69 vs patched，各跑一次） | base 36F/485P/1S/18E；patched 30F/531P/1S/18E；新增失败 0、修复 6 | 虚拟团队/流转/_evidence/SL-QA-164/E2_regression_compare.txt | 1798637006 | 995 | 05ad9df4517dbf1a92d7a5d2b93b6e30 |
| E3 | `.venv/bin/python -c`（`sqlite3` 只读 URI + `PRAGMA query_only=1`，七项过滤/双负异号/caveat/registry/行数） | 五重 23、七重 0、双正 0、双负 20、异号 3、≥0.03 双正 0、window_end 全 NULL、max rebalance 2026-11-20、signals 1005/sel 1007、无 factor_status 列 | 虚拟团队/流转/_evidence/SL-QA-164/E3_prod_readonly.json | 1798636839 | 929 | 6e682c55ca0eca500b83bacab140984b |
| E4 | `grep -rl/-rn`（dist-verify 与源码旧/新文案）+ `stat`（web/dist） | dist-verify 旧文案仅 DashboardView 来源；变更集内 s14.py 2 处、server.py 1 处文档串；web/dist/index.html mtime 2026-12-19 | 虚拟团队/流转/_evidence/SL-QA-164/E4_c4_text_check.txt | 1798636839 | 1979 | 93d26f9b6f8ac74b83f9a0e346c9ac07 |
| E5 | `.venv/bin/python -m src.selection.engine / src.selection.pipeline`（5 场景隔离夹具） | engine 有 as_of 写 1 sel/0 信号且 stdout 含精确文案；engine 无 as_of 0 写；pipeline admitted 1 信号且重入幂等、sel 1→2；pipeline 无 as_of / 无准入行均 0 写 | 虚拟团队/流转/_evidence/SL-QA-164/E5_cli_contract.txt | 1798636851 | 1435 | ad57397702b4b1514daca5ccb79edf53 |

## §十 Git 结案信息（供 PM/守门人锁定，本单不提交）

- 基线：`master@a33bde694fcf2506f901f36a2afecb8a3f06bc75`
- 施工 worktree：`/tmp/qa164-review`（detached，复核用，不入库）；交付方 worktree：`.worktrees/SL-DEV-066`（13 文件未提交）
- 本复核产出：`outbox/SL-QA-164.2/`（本报告）+ `虚拟团队/流转/_evidence/SL-QA-164/`（E0–E5 六件）
- 复核方未 `git add`、未提交、未推送、未改台账/索引/共享暂存区
