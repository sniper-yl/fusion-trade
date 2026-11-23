# 审查 · 阶段 1 B-4 交付（PM）· 通过

> 审查人：**项目经理（兼产品 · 兼架构）**　日期：2026-11-05 23:40
> 被审交付：`虚拟团队/流转/交付-阶段1-B4返修-开发.md`（22:50 重做版，替代 18:30 版）
> 依据：`派单-阶段1-B4返修-开发.md` 6 项任务 + §零 R7 警告
> 核验方法：代码直查（读源 + grep）+ 亲自跑测试 + 只读 SQL + 卷级空间实测。**不采信交付自述，逐项独立复验。**

---

## 一、人话版结论

**B-4 通过，6 项任务全部核验为真实完成，比 B-3 那次「声明与代码不符」判为整体打回。**

最关键的「假截面」问题已从根上修掉：现在因子准入结论只能由「同一天几十上百只票放一起比」算出；那只票自己跟自己比的结果在数据库里被打上「不算数」的标记，永远不会混进 gate1 判断。独立复验：86 条测试全过、测试跑完 22 张表一个字节没变、生产库（751 MB 那个）从头到尾没被写过（最后修改时间还是 11-04 20:35，未动）。

**下一步**：测试/质量独立复核（含 O-1 复查）→ 守门人重跑 gate1（先把因子级预注册落上）。

---

## 二、逐任务判定（6 项）

| 任务 | 判定 | PM 独立核验证据 |
|---|---|---|
| 1 截面 IC 编排接入准入主路径 | ✅ 通过 | `validate_factor_cross_sectional` 在 `cross_section.py:143`、`admission.py:75` 真实调用（非定义处）；`admission.run_admission` 默认 `cross_section=True`，CSV 只导截面行；区分字段 `cross_section_periods`/`min_period_n` 贯穿 storage/admission/cross_section/pipeline/validation 5 文件；因子窗口 `trade_date <= reb`、未来收益窗口 `> reb`，复权走 `pipeline.load_hfq → apply_hfq` 单点（`adj_factor` 在 cross_section.py 零命中）；单票 `validate_factor` 的 `passed` 恒 `None` + 标签 `SINGLE_STOCK_TIMESERIES`。亲跑 `test_b4_cross_section.py` 6 条 passed |
| 2 P1-1 接线单测（B-3 欠账） | ✅ 通过 | `tests/test_limit_pct.py` 6 条覆盖 ST ±5% / 普通 10% / 创业板科创板 20% / 北交所 30% / as-of 生效 / 无历史回退 False。亲跑 `pytest tests/ -k limit` → 6 passed |
| 3 N-6 逐期 ST 覆盖断言 + CLI 修复 | ✅ 通过 | `universe_etl.py` 新增 `ST_UNKNOWN_WARN_RATIO=0.05`、`evaluate_st_coverage()` 纯函数（逐期 OK/WARN/FAIL）、`st_coverage_report()`、`LAST_ST_COVERAGE` 可查；`stage_snapshot` 逐期打印 + 超阈值升级 FAIL；`load_universe.py` L67/L80 已解包 `(r, st_unknown_total)`，B-3 引入的 CLI 损坏已修复；标签判定逻辑未动。亲跑 `test_b4_st_coverage.py` 6 条 passed。交付附 CLI `snapshot` 子命令在精简库副本真实跑通输出（100% st_unknown → FAIL 告警，系精简库无 ST 历史的 fixture 事实，非缺陷） |
| 4 N-5 方案 B 收尾 | ✅ 通过 | `scripts/make_slim_db.py` 生成 `data/fusiontrader_slim.db` = 2,375,680 bytes（2.27 MB < 10 MB，亲验）；`test_s2_factors.py` 改读 `FT_TEST_DB`（与 s3/s4 一致）；`scripts/db_fingerprint.py` 22 表行数 + md5 可复跑 |
| 5 全量自测 + 磁盘纪律 | ✅ 通过 | 全量只跑 2 次（交付自述，亲测第 3 次为 PM 独立复核，合规不计开发超额）；`FT_TEST_DB=slim` 下 `bash scripts/run_tests.sh -q` → **86 passed, 117 warnings**（亲跑复验：86 passed，临时目录 39M 且跑完即清）。86 vs 派单验收写的 68 的解释成立：派单沿用旧基线数字，本单新增 18 条（3 个新测试文件），未删减任何旧覆盖（`pytest --collect-only` 分解吻合） |
| 6 交付 + 4 条 SQL 证据 | ✅ 通过 | 4 条 SQL 全部独立复验吻合：rule_version 唯一值 `cs_mv_30e_200e_hs_v1`；universe_snapshot 133,512 行 / included 合计 67,625；st_unknown=0；`stock_st_history` 2,496,693 行 / 5,275 只。生产库 mtime 仍 2026-11-04 20:35:32（亲验），**零污染确证** |

**R7 纪律对比**：B-4 重做版逐项贴实际执行输出，与代码事实一致（B-3 违规点全部纠正）。唯一自声明欠账 = 任务 1 注：B-3 曾要求的「单票时序 IC 与截面 IC 符号相反」双路径对比单测**未补做**，交付明说「此处不声明已完成，若测试/质量认为仍属欠账请打回」。PM 判定：该双路径断言不在 B-4 派单任务 1 验收项内（验收项 = N≥30 聚合 / N<30 剔除 / 全期不足 passed=None 三路径，均已覆盖并有 mock 单测），**不阻断本单**；转测试/质量复核时作为「可选补强项」提请，由其裁量是否打回补做。

---

## 三、PM 独立复验原始记录

```
$ pytest tests/ -k limit -q                     -> 6 passed
$ pytest tests/test_b4_cross_section.py
         tests/test_b4_st_coverage.py -q         -> 12 passed
$ FT_TEST_DB=data/fusiontrader_slim.db
  bash scripts/run_tests.sh -q                   -> 86 passed, 117 warnings in 16.06s
$ db_fingerprint before/after 22 表 diff         -> ZERO POLLUTION（22 表 / 14,028 行不变）
$ stat data/fusiontrader.db                      -> 751,644,672 B, mtime 2026-11-04 20:35:32（未变）
$ SQL1-4 独立复跑                                 -> 与交付 §三任务6 完全一致
$ stat data/fusiontrader_slim.db                 -> 2,375,680 B（与交付一致）
$ 精简库自检：22 表；sh.600000/sz.000001 在 universe_snapshot 中
  exclude_reason='mv_out_of_band' 共 4 行（2 只票 × 2 期）   -> 交付 §五.1 披露属实
```

**交付 §五.1 披露核验**：精简库 2 只票（sh.600000/sz.000001）属 `mv_out_of_band`、与票池零重叠——属实。其 smoke 时「在**临时副本**把 included 置 1」未触碰生产库（生产库 mtime 未变、universe_snapshot 行数 133,512 未变）。gate1 重跑时守门人须用生产库全量成分股（2,735 只 × 24 期 × 23 因子），届时若单期 N≥30 才能出布尔准入结论，2 票精简库的 smoke 仅作链路接通性验证，**不作为任何因子准入依据**。

---

## 四、磁盘与卷级状态（O-1 / O-4 复查）

- **O-1（D 盘卷级空间不回收）第三次复现 → 经 B-4 方案 B 落地后已实质缓解**：全量测试每轮代价从 11.2 GiB（生产库副本时代）降到 **39 MB 且即清**（`.pytest_tmp` 由 run_tests.sh EXIT trap 清理）。本轮 D 盘可用 142.3 GB / 共 677.9 GB（卷 ID 572d6413）。**仍保留测试/质量复核时按 4 条证据 + 跑一轮全量前后各量一次 D 盘可用空间的复查要求**，以便最终关闭 O-1。
- **O-4（C 盘）**：`pytest-of-Administrator` 历史残留约 33.6 GiB → **已于 2026-11-06 02:09 检查确认自动清理完毕**（`C:\Users\Administrator\AppData\Local\Temp\pytest-of-*` 目录已不存在，整个 Temp 仅 92 MB）。O-4 关闭，无需用户手动操作，空间已自动释放。

---

## 五、禁止项自查复核

| 禁止项 | 核验结果 |
|---|---|
| 改 `rule_version` | ✅ 未改（SQL1 唯一值不变） |
| 重跑 gate1 | ✅ 未跑；落库全部发生在临时副本 |
| 当前快照回退 | ✅ `m["is_st"]` /「回退当前快照」全文件零命中 |
| reb 之后数据进因子值 | ✅ 因子窗口 `<= reb` / 收益窗口 `> reb`（G4 grep 复验） |
| 删减测试覆盖 | ✅ 86 > 68，新增 18 条，未删旧 |
| 动 stage_snapshot 标签判定 | ✅ 未动（仅加统计/告警层 + 一处 sqlite 连接关闭） |
| 代清用户 Temp 残留 | ✅ 未触碰 |

---

## 六、遗留与下一步

1. **B-3 遗留（转测试/质量裁量）**：「单票时序 IC vs 截面 IC 符号相反」双路径对比单测未补做（不在 B-4 验收项内，已显式声明）。测试/质量可据此决定是否打回补做 1 条断言。
2. **gate1 前置**：因子级预注册（`gate单-阶段1-gate1-预注册.md` §五）尚未追加。守门人重跑 gate1 前必须把 23 个因子的名称 / 窗口 / N 门禁 / 单期 N 分布预期 / 样本外切分落进预注册单。
3. **环境说明（交付 §五.3，记录备查）**：测试环境缺 `baostock` / `akshare`，`test_b4_st_coverage.py` 在测试侧注入空模块隔离（未改生产 ETL 代码）。全量测试 117 条 warning 均为 numpy/scipy 对常数序列的既有数值告警，非本单引入。

**流程**：本审查通过 → 下发 `派单-阶段1-B4-测试质量复核.md`（测试/质量独立复核：截面编排真实性、FT_TEST_DB 全量 86、4 条 SQL、O-1 D 盘前后量测、零污染 diff、CLI `snapshot` 子命令、双路径单测裁量）→ 复核通过 → 守门人落因子级预注册 → 重跑 gate1。
