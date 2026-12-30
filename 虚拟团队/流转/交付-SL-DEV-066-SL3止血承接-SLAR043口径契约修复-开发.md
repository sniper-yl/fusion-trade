# 交付：SL-DEV-066 · SL3止血承接（SL-AR-043 口径契约修复）

> **单号**：SL-DEV-066（策略线 #5093）｜**台账回合** SL-453｜**基线** clean HEAD `master@a33bde69`｜**施工 worktree** `.worktrees/SL-DEV-066`（detached at `a33bde69`，未提交 git、未改台账/索引/共享暂存区）
> **本回合**：第 1 次交付（领票 attempt 1，`stage=check`）
> **产出会话声明**：本交付由开发角色按 `虚拟团队/流转/派单-SL-DEV-066-SL3止血承接-SLAR043口径契约修复-开发.md` 独立施工；全部结论基于本 worktree 实跑与机出指纹，未代写 PM / 守门人 / 测试质量产出。
>
> **三必答**：
> - **数据口径声明**：生产库 `data/fusiontrader.db` 全程只读（`file:...?mode=ro&immutable=1` + `PRAGMA query_only=ON`），仅做只读核对取证，未写、未复制、未快照；分钟线库未访问；未外部取数。全部写库分支只在隔离临时 sqlite 夹具（`storage.init_schema` 建库 + `tmp_path`）中验证，`writes_tables=[]`；本单未跑生产写入口、未创建快照。
> - **指标来源声明**：本单为代码口径契约修复，不做回测、不做因子计算试验、不校准、不寻优、不消耗试验格；G1 双门取 SL-AR-042 §〇 第 2 条 `IC≥0.03 且 RankIC≥0.03`（双门、不取绝对值、不翻转）；方向恒 `+1`，负向/异号一律不准入；全部断言来自隔离夹具与只读核对。
> - **未成交·未执行记录声明**：本单不产生交易指令、不写 `signals`（pending/admitted 夹具中 `run()` 均 0 行 signals；admitted 正对照仅用于机制验证，不代表策略准入）；未执行任何成交/委托/回测。

## 一、交付落点（13 路径，与派单 §十三 workspace_paths 一致）

| # | 路径 | 改动摘要 |
|---|---|---|
| 1 | `src/selection/engine.py` | 新增 `CAVEAT_UNLOCK_TOKEN="calibrated_ok"`、`UNVERIFIED_TEXT="未校准，仅供研究"`、`_norm_as_of`、`_caveat_allows`（允许清单精确放行）、`_admitted_factor_set`（七项 SQL 硬过滤 + G1 双门 + 方向同号 + as_of fail-closed）、`_factor_status_map`（三态枚举）；重写 `compute_scores(..., as_of=None)`（有效评分集合 ∩ 准入集合、行级 `factor_status`、不补零）与 `run(...)` 写库门禁（非 admitted/空 → 0 行，永不写 signals，只 INSERT 新 batch）；`__main__` 输出 `verification_status: 未校准，仅供研究` |
| 2 | `src/selection/pipeline.py` | `--as-of` 或 `MAX(rebalance_date) WHERE included=1` 派生（缺失 fail-closed）；`gate_and_generate(res)` 门禁（仅 admitted 才 `generate_signals`/`persist_signals`，pending 0 行）；打印 `label` 与 `verification_status` |
| 3 | `src/selection/scoring_policy.py`（新增） | 23 因子元数据 `FACTOR_META`、`DUP_GROUPS`（MA20_BOLLMID / VOLRATIO_TURNOVER）、`SCORING_EXCLUDE`、`SCORING_FACTORS`、`select_scoring_factors`、`is_level_factor`、`is_duplicate_removed`、`factor_direction`（恒 +1） |
| 4 | `src/signals/generator.py` | `generate_signals` 白名单仅 `factor_status=="admitted"`（缺键/None/空串/unknown/pending/no_valid_data/NaN 一律跳过）；`gate_and_generate`（统一门禁，N5-3）；`persist` 同日同 (code, signal_type) 去重（N5-4）；`__main__` 门禁读 `res["label"]` 与行 `factor_status`（不读 `level_tag`） |
| 5 | `src/scheduler/s14.py` | `compute_scores(..., as_of=reb)` 显式 as_of；仅 label admitted 且行 admitted 才 `generate_signals`；pending → 0 条 |
| 6 | `src/backtest/engine.py` | `_signals_from_s3`：`compute_scores(..., as_of=date)` 显式 as_of；非 admitted → `[]`；items 携带 `factor_status` |
| 7 | `web/server.py` | `UNVERIFIED = "未校准，仅供研究"`；`postclose_run` 显式 `as_of=reb` + 仅 admitted 才 `generate_signals` |
| 8 | `web/src/api.ts` | `UNVERIFIED = '未校准，仅供研究'` |
| 9 | `web/src/copy.ts` | `UNVERIFIED = '未校准，仅供研究'`；GLOBAL_CAPTION 改「未校准（未验证）」 |
| 10 | `web/src/components/WatchView.tsx` | 引入 `UNVERIFIED` 常量替换 2 处字面量（不再有「未验证 · 仅供研究参考」） |
| 11 | `tests/test_s3_selection.py` | 去除生产库副本依赖，改最小隔离夹具；适配新契约（pending→空、准入正对照、no_valid_data 行、N5 旧行只读、signals 白名单） |
| 12 | `tests/test_sldev066_scoring.py`（新增） | C1/C5：23 元数据、水平量/重复组零叠权、七项过滤逐项反例、window_end NULL/future、G1 双门/异号/负向、as_of 缺失/不可解析、caveat 允许清单精确放行、registry 名称直通反例、不补零 |
| 13 | `tests/test_sldev066_outlets.py`（新增） | C2/C3/C4：pipeline pending/admitted/N5-1、as_of 派生、gate N5-3、persist 去重 N5-4、engine.__main__ stdout、s14/backtest as_of、Web API 三态只读、前端常量/组件引用 |

**未改动**：`web/dist` 未触碰（隔离构建输出 `.worktrees/SL-DEV-066/web/dist-verify`）；无他单文件、无 `data/`、无台账/索引。

## 二、覆盖与未覆盖

**已覆盖（C1–C6）**：
- C1：七项 SQL 硬过滤（`factor=:name`、`is_latest=1`、`code='CROSS_SECTION'`、`evaluation_method='CALIBRATED_CROSS_SECTIONAL'`、`holding_period='h5'`、`level_tag='advice'`、`window_end` 非空且 `<= as_of`）全部写在 SQL WHERE，不在 Python 层后过滤；G1 双门 `ic>=0.03 AND rankic>=0.03`（同号正 → 方向 +1）；`as_of=None/空/不可解析` fail-closed；caveat 允许清单 `caveat.strip()=="calibrated_ok"` 精确放行（无行/NULL/空/其它文本一律阻断）；`factor_status` 三态 `admitted / pending / no_valid_data`。
- C2：三入口实跑（`engine.__main__`、`pipeline.main`、`generator.__main__`/`gate_and_generate`）输出见 E2；`res.get("level_tag")` 运行时状态键用法 grep = 0；`engine.__main__` stdout 含精确 `未校准，仅供研究`。
- C3：`pipeline --as-of` 或 `universe_snapshot` 派生（缺失 fail-closed）；pending 写 0 行 `signals`/`selection_results`；写库门禁与 N5 重入（N5-1 空结果重入幂等、N5-2 旧 batch 逐行不变只 INSERT、N5-3 忽略 label 调用方 → `[]`、N5-4 admitted 重入 `persist` 去重）。
- C4：Web API `/api/selection/results` 三态（有结果批次 / 存量历史批次 / 空）均返回 `verification_status='未校准，仅供研究'`，读取前后 DB 字节不变；界面实显（Playwright headless 渲染 DOM 文本 + 截图）含精确 `未校准，仅供研究`，无旧文案「未验证 · 仅供研究参考」；`web/dist` 未动。
- C5：`scoring_policy` 剔除项零权重/零贡献；两组等价原式数值恒等探针（`ma_20` vs `boll_mid`、`vol_ratio` vs `turnover_anomaly` 最大绝对差 0.0）。
- C6：13 文件范围干净；patch 对 clean `a33bde69` `git apply --check` 通过；在 clean `a33bde69` 上 apply 后 48 测试全过。

**未覆盖 / 说明**：
- 未做任何策略准入或阶段放行（批准只到止血，符合派单）。
- 未运行生产写入口、未写生产库、未复制生产库、未碰分钟线库。
- 生产全库当前 caveat 为长句（含 `not calibrated`）→ 预期终态全 `pending`/`no_valid_data`、0 信号（裁定 §1.2 A 层终态），未把生产正对照当验收项。
- 本地全量 `pytest tests/` 的失败项均为环境性/基线既有（`data/` 目录在 worktree 与主仓均不存在：`test_s4_backtest.py`、`test_factor_weight_adaptive.py`、`test_s2_factors.py`、`test_realtime_intraday_integration.py`、`test_slde241_adj_baseline.py` 等；另有 3 个测试文件自身缺 `from pathlib import Path` 收集错误，均与本次 13 文件无关）。
- `doc_maintenance_check.py` 开工自检 2 项既有 WARN（索引滞后 +33；备份/ git 同步 A 类审计证据）非本单范围，未改。
- 为渲染取证临时在 `/tmp` 建了一个 detached 校验 worktree（`/tmp/ft-sl066-base`，已 apply 补丁跑测）；该临时目录位于仓外、不在交付范围，未纳入任何提交。

## 三、差异清单（相对 `SL-DEV-065` `.4` patch 的修复点）

| R3 失败项 | 本单处理 |
|---|---|
| F1 无 `as_of` 名称直通 + `pipeline.main` 无门禁落库 | `as_of` 显式 fail-closed（None/空/不可解析 → 空集+PENDING）；`_admitted_factor_set` 必须七项 SQL 命中；`pipeline.main` 走 `gate_and_generate`，pending 0 行 |
| F2 四重口径混杂准入 | 七项硬过滤（含 `level_tag='advice'`、`window_end` 非空）+ G1 双门 + 方向同号 + caveat 允许清单精确放行；`passed` 不作准入代理 |
| F3 `generator.__main__` 查 `res.get("level_tag")` 误杀正对照 + `engine.__main__` 缺未校准字样 | 统一读 `res["label"]` 与行 `factor_status`；`engine.__main__` 输出 `verification_status: 未校准，仅供研究` |
| F4 C4/C5 证据不符 | C4 实跑渲染（DOM 文本 + 截图 + 三态 API JSON）；C5 等价原式与权重/贡献探针实跑 |

## 四、逐项结论

| 项 | 结论 | 证据 |
|---|---|---|
| C1 | 达成 | E1（只读查询 + 28 项隔离夹具测试） |
| C2 | 达成 | E2（三入口实跑 + grep + gate 探针） |
| C3 | 达成 | E3（11 项出口测试：pending 0 行、N5、as_of 派生、写库门禁） |
| C4 | 达成 | E4（三态 API JSON + 渲染 DOM 文本 + 截图 + 隔离构建信息） |
| C5 | 达成 | E5（等价原式恒等 0.0 + 权重/贡献探针） |
| C6 | 达成 | E6（13 文件 stat + clean 基线 apply --check + 48 passed） |
| B 反例 | 全部拦住 | E1（无 as_of/仅 registry 名/异号/`window_end` NULL/`IC<0.03`/负向/非允许 caveat）；E2（`engine.__main__` 文案）；E3（pending 0 行 / N5-3 忽略 label）；E1（不补零） |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c 'import sys;print(sys.version.split()[0])'` | 3.14.10 | 虚拟团队/流转/_evidence/SL-DEV-066/E0_interpreter.txt | 1798626001 | 8 | 2222cf36cadc328f8669289d2cc6a3ea |
| E1 | `.venv/bin/python /tmp/ft_sl066_serve/e1_prod_queries.py`；`.venv/bin/python -m pytest tests/test_sldev066_scoring.py -v` | 五重过滤 23 行、window_end NULL 23/23、最新 caveat 未校准、registry=gtja191_171、异号样例 limit_streak 0.036/-0.001；夹具 28 passed（正对照/逐项反例/异号/双门/as_of/caveat/不补零） | 虚拟团队/流转/_evidence/SL-DEV-066/E1_fixture_tests.txt | 1798625899 | 3020 | 0ab2f3d431d61edf165acd6ae55b9c5a |
| E2 | `.venv/bin/python -m src.selection.engine ...`；`pipeline ...`；`grep -rn level_tag`；gate 探针 | admitted 夹具 label=admitted 出 2 行；pending 夹具 batch=None 0 行；`res.get("level_tag")`=0；gate pending/缺键→[]，admitted 正对照→buy | 虚拟团队/流转/_evidence/SL-DEV-066/E2_entries_stdout.txt | 1798625874 | 1789 | a0fb8fd3568844586b839d8437d03fd7 |
| E3 | `.venv/bin/python -m pytest tests/test_sldev066_outlets.py -v` | 11 passed：pending 两次 0 行、admitted 正对照落库、N5-1/N5-3/N5-4、as_of 派生、Web 三态只读、s14/backtest 显式 as_of | 虚拟团队/流转/_evidence/SL-DEV-066/E3_outlets_tests.txt | 1798625906 | 2454 | f57dba0ec782edf529fe111fae147f2c |
| E4 | `vite build --outDir dist-verify`（隔离）+ Playwright headless 渲染 + `/api/selection/results` 三态 | 渲染 DOM 含「未校准，仅供研究」、无旧文案；三态 API 均 `未校准，仅供研究`；旧记录只读；web/dist 未动 | 虚拟团队/流转/_evidence/SL-DEV-066/E4_watchview_screenshot.png | 1798625914 | 88717 | c9aaf63970b8a3f5c35ae0e947b2ad95 |
| E5 | `.venv/bin/python` 探针（等价原式 + 权重/贡献） | ma_20 vs boll_mid max|diff|=0.0；vol_ratio vs turnover_anomaly max|diff|=0.0；剔除项无权重无贡献，weights={rsi_14:0.5, vol_ratio:0.5} | 虚拟团队/流转/_evidence/SL-DEV-066/E5_scoring_policy_probe.txt | 1798625891 | 1122 | 7964f7418f3d573aaeac422a3c5b60be |
| E6 | `git -C .worktrees/SL-DEV-066 diff a33bde69 --stat`；`git apply --check` on clean a33bde69 | 13 files changed, 1258 insertions(+), 196 deletions(-)；apply --check PASS；apply 后 48 passed；patch MD5 07044be9680d695a3d0abb804fedc0d4 | 虚拟团队/流转/_evidence/SL-DEV-066/E6_patch_scope.txt | 1798625993 | 1799 | 775ed69ccd7f0900d5c960ef9a3203a5 |

**附加证据（同目录）**：
- `E1_prod_readonly_queries.json`（1798625852 / 787 B / f1f050aa8fcf4e40ba0916dfe2e24643）
- `E1_E3_selection_tests.txt`（1798625910 / 1159 B / cb886d6142d7c5b06bb495a6c5299c29，9 passed）
- `E4_api_state1_has_results.json`（1798625914 / 709 B / 8a9b9eaa52d09744cd522c3cced8e0c2）
- `E4_api_state2_legacy_only.json`（1798625914 / 459 B / 4011d970c6b901ed0c39f2da6866d4c2）
- `E4_api_state3_empty.json`（1798625914 / 191 B / a90096b45c1f0cdcceefed537b0f3fb7）
- `E4_build_info.txt`（1798625914 / 969 B / 67d7326ac62581996dc5fde6d46a222f）
- `E4_watchview_dom_text.txt`（1798625914 / 1200 B / 80dcecaff0172aaf3034275f8d8139e7）

## 五、基线、patch 与复跑命令

- **基线**：clean HEAD `master@a33bde69`；worktree `.worktrees/SL-DEV-066` detached at `a33bde69`。
- **patch**：`虚拟团队/流转/SL-DEV-066.patch`（78,087 B，mtime 1798626073，MD5 `07044be9680d695a3d0abb804fedc0d4`，含 3 个新增文件）。
- **`git diff --stat`**：`13 files changed, 1258 insertions(+), 196 deletions(-)`。
- **干净基线校验**：在 detached `a33bde69` worktree 执行 `git apply --check SL-DEV-066.patch` → rc=0；实际 `git apply` 后跑 3 个测试文件 → `48 passed`。
- **复跑命令**（在 worktree 根）：
  - `.venv/bin/python -m pytest tests/test_s3_selection.py tests/test_sldev066_scoring.py tests/test_sldev066_outlets.py -q`
  - `.venv/bin/python -m src.selection.engine --codes sh.600000 sz.000001 --db <隔离夹具> --as-of 20261126`
  - `.venv/bin/python -m src.selection.pipeline --codes sh.600000 sz.000001 --db <隔离夹具> --as-of 20261126`

## 六、未覆盖 / CAVEAT

1. 本地全量 pytest 失败项为环境性/基线既有（缺 `data/` 资产或生产库副本；3 个测试文件收集期 `NameError: Path` 与本次无关），非本次回归；已用「同批文件在 clean a33bde69+patch 上 48 passed」与主仓对照确认。
2. `doc_maintenance_check.py` 2 项既有 WARN 未改（索引滞后、备份/审计证据），属守门人/PM 维护动作，非开发越权范围。
3. 渲染取证使用仓库已装 Playwright（`web/node_modules/playwright`，chromium headless 临时装到 `/tmp/ft-pw-browsers`）；构建用主仓 `web/node_modules` 临时软链到 worktree 后已删除软链，隔离产物在 `.worktrees/SL-DEV-066/web/dist-verify`，`web/dist` 未触碰。
4. 临时校验 worktree `/tmp/ft-sl066-base` 位于仓外、未清理成功（权限层阻断对 /tmp 的删除），不影响仓库与交付；如需清理可执行 `git worktree remove --force /tmp/ft-sl066-base`。
