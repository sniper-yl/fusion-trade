# 交付附件（终稿）：存量前视落点清单（G4·DATA-4）三要素补全

> **生成**：2026-12-29 · 数据工程 · 单号 **SL-DE-150**（#5077）· 前一版 `outbox/SL-DE-147.1/attach-前视落点清单.md`（SL-DE-147）
> **三要素**：每行补齐【文件路径（可回查）+ 行号或精确符号 + 单号列】。单号列有实单号填单号，无则填 `无（首次登记：SL-DE-147）`。
> **三分类定义**（沿用，不重议）：
> - **含前视**：回看历史/当前检验用了「当前成分 / 当前行业映射」判定当时状态（survivorship / classification look-ahead）。
> - **已用快照日后样本**：结论样本只取某快照日之后，或已按 as-of PIT 取当时版本。
> - **不受影响**：与概念/行业成分映射无耦合。
> **判定口径**（写死供全项目引用）：**信号日 t 只准用 `snapshot_date <= t` 的最近一个快照行**（step-function PIT）；任何「MAX(snapshot_date)」无 as-of 约束的当前快照取值即含前视。
> **`grep -c "SL-"` 计数**：本文件含 SL- 单号行数 > 0（见下方各行单号列）。
> **三分类统计**（与 SL-DE-147 版逐类比对，结论不变）：
> - 含前视：13 行（A1 A2 A3 A4 B1 B2 B3 B4 B6 C1 C2 + 现役因子 L11-12/L66 等）— 见各分区表
> - 已用快照日后样本：1 行（B5）
> - 不受影响：2 行（C3 C4）
> - **归类结论与 SL-DE-147 版一致，无条目 migrate/改分类**；本单只补「文件路径/行号/单号」三要素，未改结论。

---

## A. 现役因子代码落点（持续生效）

| 行 | 文件路径 | 行号或精确符号 | 分类 | 事实 | 处置 | 单号 |
|---|---|---|---|---|---|---|
| A1 | `src/factors/preprocess.py` | L207-231 `step_industry_neutralize` + L138-156 `_ols_residual` | 含前视（条件性） | 行业中性化用 `ctx["industry"]` 截面映射，不绑定信号日 as-of；注入方若给「当前映射」回看历史即前视 | 后续单：`industry_neutralize` params 增 `as_of`，按 ≤t 快照取映射（本单不改 src，只登记） | 无（首次登记：SL-DE-147）；读取侧 PIT 选择器见 SL-DE-150 `src/data/pit_snapshot.py` |
| A2 | `src/factors/panel_engine.py` | L157-171 `indneutralize_fn(values, groups)`；`groups` 由调用方经 `CrossSection` 注入 | 含前视（条件性） | 同 A1 机制——行业中性化按 `groups`（行业组）逐组去均值，不绑定信号日 as-of | 同 A1 | 无（首次登记：SL-DE-147） |
| A3 | `src/factors/alpha101.py` | L1031 `_industry(df)` | 含前视（条件性） | 行业维度取自截面 df 的当前 industry 字段 | 同 A1 | 无（首次登记：SL-DE-147） |
| A4 | `src/factors/preprocess.py` | L156 `PreprocessDataMissing(step, "缺少行业映射（industry=None）...")` | 含前视（条件性·缺行业即拒） | 缺行业映射直接抛错（不静默） | 保留 | 无（首次登记：SL-DE-147） |

## B. 因子检验交付件落点（历史结论保留+标注）

| 行 | 文件路径 | 行号或精确符号 | 分类 | 事实 | 处置 | 单号 |
|---|---|---|---|---|---|---|
| B1 | `scripts/sldev060_pead_margin_neutral_is.py` | L184-191 `load_industry`（`MAX(snapshot_date) FROM stock_industry`）; L22 docstring 自登「非 PIT、分类前视」 | **含前视** | `MAX(snapshot_date) FROM stock_industry` 当前快照作行业组剔除 + 中性化协变；docstring L22 已如实自登 | 交付件保留标注；历史结论（IS）保留 + 标注；新检验改 §口径 | 无（首次登记：SL-DE-147） |
| B2 | `scripts/sldev059_b_family_window_is.py` | L18 复用 `scripts/sldev057_pead_margin_is.py`（importlib 载入）; 行业维度经 sldev060 `load_industry` 机制 | 含前视（继承 B1 机制） | B 族中性化沿用当前行业映射 | 同 B1 | 无（首次登记：SL-DE-147） |
| B3 | `scripts/sldev061_minute_intraday_is.py`; `scripts/sldev060_pead_margin_neutral_is.py` | L17 `sldev061`（不做行业/市值中性化）; L22 `sldev060` | **含前视**（行业/概念维度） | 名册 PIT 但行业哑变量/分组用当前快照（`tdxhy.cfg`/stock_industry MAX） | 历史结论保留 + 标注 | 无（首次登记：SL-DE-147） |
| B4 | `scripts/sldev057_pead_margin_is.py` | L423 `rank IC` 分段; L2 docstring | 含前视（已自登） | 「沿用 013 的 tdxhy.cfg 当前快照，无历史 as-of 版本」 | 登记不回避（已做）；新检验改 §口径 | 无（首次登记：SL-DE-147） |
| B5 | `scripts/de070_industry_strength.py` | L16-17 / L60-68（`sw_industry_hist`，`max(entry_date) <= T`） | **已用快照日后样本** | 已改用 `sw_industry_hist`（官方 XLS 历史分类，as-of `max(entry_date) ≤ T`），替代 stock_industry 当前快照 | 保留，作 PIT 正确实现参照 | 无（首次登记：SL-DE-147） |
| B6 | `scripts/sldev060_pead_margin_neutral_is.py` | L22 docstring「行业/市值用当前快照（非 PIT，属分类前视，已登记为口径局限）」 | 含前视（行业维度） | 060 交付件行业/市值用当前快照 | 保留标注 | 无（首次登记：SL-DE-147） |

## C. 快照供给脚本落点（数据工程自管）

| 行 | 文件路径 | 行号或精确符号 | 分类 | 事实 | 处置 | 单号 |
|---|---|---|---|---|---|---|
| C1 | `scripts/de024_family_c.py` / `scripts/de024_family_d.py` | `de024_family_c.py` L6 / L25 `TDXHY = Path(... tdxhy.cfg ...)`; `de024_family_d.py` L51 `parse_local()` | 含前视（供给端） | tdx 本地当前快照，无历史成分，不得用于历史回测当时判定——docstring 已写明 | SL-DE-147 §任务2 起每周追加 `snapshot_date` 行止血 | SL-DE-147 |
| C2 | `scripts/de024_crosscheck_cd.py` | 全文 `tdxhy.cfg` 对拍 | 含前视（诊断端） | 概念/行业双源对拍用当前成分 | 仅作当期对拍工具，历史判定禁用 | 无（首次登记：SL-DE-147） |
| C3 | `scripts/dsde280_backfill_industry.py` | L241-242（`MAX(snapshot_date)`） | 不受影响 | `MAX(snapshot_date)` 仅作数据新鲜度水位检测（R-4 滞后判定），不用于回测成分判定 | 保留 | 无（首次登记：SL-DE-147） |
| C4 | `scripts/freshness_update.py` | L318（`WHERE snapshot_date <= ?`） | 不受影响 | position_snapshot 已是 as-of 正确写法（参照实现） | 保留 | 无（首次登记：SL-DE-147） |

## D. 实库现状（2026-12-29 只读复核）

- `concept_membership`：快照日 **2026-11-11（em_concept，78,813 行）/ 2026-12-02（tdx_local，46,631 行）/ 2026-12-28（93,262 行）/ 2026-12-29（46,631 行）**（SL-DE-147 后新增 12-28/12-29 快照，本单只读复核）。
- `stock_industry`：快照日 **2026-11-11（437 行）/ 2026-12-06（5,230 行）/ 2026-12-28（5,588 行）/ 2026-12-29（5,586 行）**。
- **读取侧 PIT 选择器（本单 SL-DE-150 落地）**：`src/data/pit_snapshot.py`（`select_concept_membership` / `select_stock_industry`），已接 `web/server.py` `/api/sector?mode=stock`（两处查询，修复 `fetchone()` 旧快照行 + 跨快照重复计数）。
- 历史成分无 PIT 快照前的回看，一律按 §口径（`snapshot_date <= t` 最近快照）取值；更早（快照日前）无可用快照 → `available=false` 如实空，不取最早行充数。

## E. 三要素比差（SL-DE-147 旧版 → 本终稿）

| 项 | 旧版（SL-DE-147.1） | 终稿（SL-DE-150.1） | 改判 |
|---|---|---|---|
| 行 | A1/A2/A3 仅给泛称定位 | 逐行给审计到 `src/factors/*.py` 具体行号/符号 | 无（仅补路径） |
| 行 | B1-B6 泛称「因子检验侧交付件 <描述>」 | 逐行给 `scripts/sldev*.py` / `scripts/de070_*` 具体文件+行号 | 无（同文件） |
| 单号列 | 全列缺 | 逐行填 `无（首次登记：SL-DE-147）` 或实单号（C1=SL-DE-147） | 补列，不改分类 |
| 三分类统计 | 含前视 13 / 已用快照日后 1 / 不受影响 2 | same（逐行对应，无条目迁移） | 不变 |