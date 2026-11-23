# 复核报告 · DS-QA-053 · 独立复核 DS-DE-121 任务块 C（sina 缓存 TTL 落地）（测试/质量 · 系统线）

> **产出会话**：测试/质量真独立会话（非 PM/守门人/架构/数据工程自兼、非编排子代理、不代写交付件/脚本/台账/DDL）
> **复核单**：`派单-DS-QA-053-独立复核-DS-DE-121缓存TTL落地-测试质量.md`
> **复核对象**：**仅任务块 C**（`scripts/dsde119_monthly_spotcheck.py` 的 `sina_factors()` TTL 改动 + run json 缓存字段）。A/B 两处纯文档勘误 PM 已审核通过、不在本单范围（派单 §〇/§四、DS-DE-121 §五.5 写死条款）。
> **被复核交付**：`交付-DS-DE-121-DSDE119三项遗留交付件勘误与缓存TTL落地-数据工程.md`（DE-144，mtime 21:02:17）+ 脚本改动（20:59:16）+ `scripts/dsde121_ttl_verify.py` + `data/dsde121/ttl_verify.json` / `ttl_verify.pm421-rerun.json` + `data/dsde119/run_*.json` 5 份
> **取证隔离**：`data/dsqa053/`（`qa_verify.py` + `qa_evidence.json` + `ttl_verify.qa053-rerun.json` + `s1_field_landing.py/.json` + `s1_real_run.py/.json` + `run_iso/run_*.json` + `iso_cache/`；**全程只读生产库/实时库，TTL 复跑与 S-1 探针只写 dsqa053/，未污染 dsde119/ 既有 5 份证据与 12 份缓存，未改任何角色产出/证据时间戳**）
> **QA 段回合自检**：落盘前 `grep -n '^## 回合 QA-'` 台账末为 QA-010（无 DS 号附随旧号）；本单为 PM 统一分配 DS-QA-053（PM-421），与 DS-QA-044~052 先例一致，不另占 QA-### 附随回合，不在台账写任何回合。`grep DS-QA-053` 命中 2（派单+PM-421 提及），报告落盘前=0 自证。
> **结论定级**：**PASS_WITH_CAVEAT** —— TTL 逻辑与零越权机械层全过、S-1 字段落盘经我"真实主流程隔离跑"取得实证（12/12 标的 run 文件含 `sina_cache`）；但**交付自带的 5 份 `run_*.json` 仍全部生成于脚本改动前、无一含 `sina_cache`**，交付 §四"随 run_*.json 落盘"的表述缺自身证据闭环。复核放行 ≠ 抽查达标 ≠ 改 admission ≠ R5 闭环。

---

## 一、R11 三机械校验（自证表）

| # | 校验项 | 结论 | 独立证据 |
|---|---|---|---|
| 1 | mtime 正序（派单<脚本<验证/交付<本报告） | ✅ PASS | 派单 DS-DE-121 20:29:58 < 脚本改动 20:59:16 < TTL 验证脚本 20:59:43 < 交付 21:02:17 < 派单 DS-QA-053 21:09:06 < 本报告 21:4x（`mtime_chain_ok=true`）。注：`ttl_verify.json` mtime 21:08:35 系 PM 复跑恢复时点，PM 原件 md5 `5c4df911…`、PM 复跑 `c58796ab…` 已在派单 §一.3 声明 |
| 2 | 署名真独立 | ✅ PASS | 本报告首屏署名"测试/质量真独立会话、非子代理、非 PM/开发/数据工程自兼"；取证全在 `data/dsqa053/`，未代写任何角色产出 |
| 3 | 证据可复跑（R7 另存） | ✅ PASS | `scripts/dsde121_ttl_verify.py` 独立重跑（项目解释器 3.14）全 PASS，两场景逐项与交付证据一致；**复跑前备份原件 md5 `5c4df911…`、跑完恢复内容+mtime（21:08:35）、自己的结果另存 `data/dsqa053/ttl_verify.qa053-rerun.json`**；未污染 dsde119/。我的复跑 vs 原件差异全为 6 处运行时刻元数据（checked_at + 5×cache_mtime），业务字段（ttl_sec/阈值/判定/抽查源）零差异 |

---

## 二、常规验收六项（逐项结论 + 独立证据）

| # | 验收项 | 结论 | 独立证据 |
|---|---|---|---|
| 1 | TTL 常量 / mtime 判定 / 无环境变量依赖 | ✅ PASS | `SINA_CACHE_TTL_SEC = 7 * 86400`（=604800s，7 天）字面在位（`SINA_CACHE_TTL_SEC_literal=true`）；判定基于 `ck.stat().st_mtime`（`mtime_based=true`）；`sina_factors()` 体内无 `os.getenv`/`environ`（`no_env_dependency=true`） |
| 2 | 陈旧刷新 / 新鲜命中两场景实测 | ✅ PASS | TTL 脚本三方 overall 全 true：交付原件 21:00:27、PM 复跑 21:08:17、我独立复跑 21:4x（`ttl_all_three_pass=true`）；我复跑场景1（陈旧回拨 TTL+1 天→刷新，hit=False/refreshed=True/was_stale=True/mtime 变新）与场景2（新鲜命中不重拉，hit=True/refreshed=False/mtime 未变/数据非空）逐项全 true |
| 3 | run_*.json 含缓存 mtime 字段 | ⚠️ **机制成立 + 我补实证，但交付自带证据缺位** | 见 S-1（本项核心缺口，单列裁定） |
| 4 | 抽查源四常量 / `REL_THRESHOLD=0.001` / PM-088 禁语未改 | ✅ PASS | 四源常量逐字未改（`sources_unchanged=true`）：复权 main=`local_tdx`/ext=`external_sina_hfq_factor`，流通 main=`local_daily_market_cap_em_component`/ext=`neodata_mcp_market_cap`；`REL_THRESHOLD = 0.001` 未改；PM-088 声明在位；"双源交叉验证通过"仅出现在"禁写「…」"声明语境（2 处，均合规） |
| 5 | 零写 SQL / mode=ro / 生产库实时库 src 未写 | ✅ PASS | 脚本零写 SQL（无 INSERT/UPDATE/DELETE/DROP/CREATE，`S4_zero_write_sql=true`）、`mode=ro` 在位；生产库 mtime 20:52:17（DS-DE-117 写）、实时库 11-20 17:28、src/ 最新 11-18 23:11:48、de038 脚本 11-20 17:27:20、资产台账 19:50:40 均未动；dsde119/ 5 份 run（19:36~19:43）+ 12 份缓存（19:37:47~19:38:08）mtime 全未变 |
| 6 | 运维提示 + R7 只增不改 | ✅ PASS（A/B 不在本单） | 交付件含"12 月首个交易日盘后前人工清一次 `data/dsde119/cache/`"运维提示（`ops_hint_in_delivery=true`）；A/B 勘误已落 `交付-DS-DE-119` §三 B-1/§四 A/B-2、原文保留标注被更正——**PM 已审核通过，本单不复核其内容** |

---

## 三、PM 实质点 S-1~S-4 逐项裁定

### S-1 · 缓存字段"真落到 run_*.json"缺实测证据（核心）——裁定：**代码级在位 ≠ 交付证据闭环；必须（且我已）补一次真实主流程产出取得含 `sina_cache` 的 run 文件证据**

**结论（明确）**：
1. **代码级字段在位不等同实测达标**。派单 C-验收写死"run_*.json 含缓存 mtime 字段"是**产物证据要求**，不是"源码里有这行"即可满足。
2. **交付自带证据存在缺口**：`data/dsde119/run_*.json` 现存 5 份全部生成于 19:36:46~19:43:59（均早于脚本 20:59:16 改动），逐份 `per_code[].adjust` **无一含 `sina_cache`**（`S1_all_runs_prechange=true`、`S1_no_run_has_sina_cache=true`）。交付 §四"随 run_*.json 落盘"的表述在交付自身证据内无法验证。
3. **必须补真实主流程产出**——本复核已按边界（隔离目录、只读生产库、不污染 dsde119）补齐，取得实证。故本项**不是 FAIL（机制与实证均成立），但给 PASS_WITH_CAVEAT**：交付件自身证据未闭环，建议 PM 将我这次隔离 run 纳入留痕或要求一次真实月度跑回填。

**依据**：
- **静态代码链完整**：`spotcheck_adjust()` L249~251 把 `"sina_cache": dict(_LAST_SINA_CACHE_INFO)` 加入返回值；`main()` L315 `entry["adjust"]=adj` → L346 `run["per_code"][code]=entry` → L355 `write_text(json.dumps(...))`，写盘链逐环在位（`S1_field_in_code=true`、`S1_main_wiring=true`）。
- **真实函数级取证**（`data/dsqa053/s1_field_landing.json`）：用 `mode=ro` 生产库 + 隔离缓存真实调用 `spotcheck_adjust(conn,'sh.600000',…)`，返回 `status=AUDIT`，**`sina_cache` 字段实含 7 键** `cache_mtime/age_sec/hit/refreshed/ttl_sec/sym/was_stale`；按 `main()` 同款装配链序列化后 `per_code[].adjust.sina_cache.cache_mtime` 非空（`S1_field_lands_mechanism_proven=true`）。
- **真实主流程隔离跑取证**（决定性，`data/dsqa053/run_iso/run_20261121_214221.json`）：注入历史 12 只代码集（当前时点 `pick_universe()` 因 universe/market_cap JOIN 空返回 0，仅替换选票函数、不改交付脚本），`main()` 实跑 return_code=0，`per_code_n=12`，**12/12 标的 `adjust` 含 `sina_cache`**（`S1_genuine_run_with_field=true`），样例 `sz.001400`：`sina_cache={sym, cache_mtime:2026-11-21 21:42:26, age_sec:0.0, hit:false, refreshed:true, ttl_sec:604800, was_stale:false}`。汇总 compared=12/audit=0/not_run=12(mktcap)/errors=0。
- **隔离性实证**：dsde119/ 5 份 run mtime 仍 19:36~19:43、12 份缓存仍 19:37:47~19:38:08，零新增零改写（`S4_dsde119_runs_intact=true`、`S4_dsde119_cache_untouched=true`）。

**影响范围**：机制层（TTL 判定 + 字段落盘）已实证可用；缺口仅在"交付证据未自带新 run"。**不影响抽查口径、阈值、源头，不影响 admission，不触 R5**。
**处置建议**：① PM 将 `data/dsqa053/run_iso/run_20261121_214221.json` 纳入 C 验证留痕，或在 12 月首个交易日真实月度跑后回填一份含 `sina_cache` 的 `run_*.json`；② 交付 §四"随 run_*.json 落盘"补一句"验证期隔离 run 见 dsqa053，正式 12 月跑回填"（R7 只增不改）。**复核放行 ≠ 抽查达标**。

### S-2 · NOT_RUN 早退路径不带缓存字段——裁定：**合理，可不补；建议补显式标记以消歧（非阻塞）**

**结论**：`spotcheck_adjust()` L202~203 `if len(tdx)<20: return {"status":"NOT_RUN","reason":...}` 早退 return 不含 `sina_cache`（`S2_early_return_no_sina_cache=true`）——**该路径压根没调用 `sina_factors()`、未用缓存**，缺字段符合事实，不构成 C-2 违约。

**依据**：早退发生在 L209 `sf = dict(sina_factors(sym))` **之前**，无缓存访问；`_LAST_SINA_CACHE_INFO` 是模块级"最近一次调用"变量，早退时它保留的是**上一只票**的元信息——若此时强行写入 `dict(_LAST_SINA_CACHE_INFO)` 反而会张冠李戴、误导下游。我真实主流程隔离跑中 12 只 adjust 全 COMPARED（无 NOT_RUN），未触发该路径。

**影响范围**：仅下游解析便利性；无数据正确性风险。
**处置建议（只建议，不改脚本）**：如需消歧，建议早退 return 补显式哨兵 `sina_cache: {"used": False, "reason": "主源窗口<20，未调用 sina 缓存"}`，而非 `{}`（空字典易与"漏记"混淆）。**非阻塞项，可由 PM 决定是否在后续单处理**。

### S-3 · TTL 验证隔离性与真实路径——裁定：**隔离验证对生产路径的推出成立，运维目标达成**

**结论**：`ttl_verify.py` 把 `M.CACHE` 重定向到 `data/dsde121/ttl_cache/`、用真实 akshare 拉取验证两场景，隔离合理；对生产路径推出**成立**（同一函数 `sina_factors()`、同一常量 `SINA_CACHE_TTL_SEC=604800`、仅 `CACHE` 路径不同，判定逻辑 `ck.stat().st_mtime` 与路径无关）。

**依据**：我独立复跑同样重定向隔离目录、真实拉取，three-scenario 全 PASS 且业务字段与原件零差异；S-1 真实主流程隔离跑又用了**第三套隔离目录** `data/dsqa053/run_iso/cache/`，12 只标的缓存字段照常落盘——三种不同缓存路径下同一函数行为一致，推出生产路径（`data/dsde119/cache/`）行为一致成立。运维目标"每票缓存 mtime 事后可判陈旧"由 `cache_mtime/age_sec/hit/refreshed/ttl_sec/was_stale` 七字段 + 交付的 12 月清缓存提示共同达成。

**影响范围**：无缺口。唯一沿用事实：真实 `data/dsde119/cache/` 12 份缓存 mtime 仍 19:37~19:38（未重拉），下次真实月度跑由 TTL 判定新鲜度。
**处置建议**：无。可保留交付的运维提示。

### S-4 · 零越权与不越界复核——裁定：**成立，变更均不记到 DS-DE-121 头上**

**结论**：生产库 `stock_disclosure_schedule` MAX as_of=2026-11-21 20:19:49（DS-DE-118 写）、生产库 mtime 20:52:17（DS-DE-117 写）、实时库 11-20 17:28、src/ 最新 11-18 23:11、de038 报告 11-20 17:29——**全部早于本单 20:59 脚本改动**，不应记到 DS-DE-121 头上，确认（`S4_prod_change_not_this_task=true`、`S4_src_untouched=true`）。

**依据**：本单仅改 `sina_factors()` 缓存逻辑 + run json 字段；抽查源四常量/`REL_THRESHOLD`/PM-088 声明逐字未改（`sources_unchanged`/`REL_THRESHOLD_unchanged`/`pm088_declaration_in_code`/`forbidden_phrase_only_in_prohibition` 全 true）；零写 SQL、mode=ro 保持；admission `DA-CMN-02/06` 仍 `admitted`（`S4_admission_unchanged=true`）；dsde119/ 历史证据与缓存零改写；本复核**未写 `复核报告-*.md` 之外的任何角色产出、未起子代理、未判 gate（0/23）、未触 OOS、未升 admission**。

**影响范围**：无越权。
**处置建议**：无。

---

## 四、结论与边界

**三档结论：PASS_WITH_CAVEAT。**

**放行范围**：任务块 C 的 TTL 实现（7 天 mtime 判定、陈旧刷新/新鲜命中）、零写 SQL/mode=ro、抽查源/阈值/PM-088 未改、运维提示到位、字段落盘机制经真实主流程隔离跑实证（12/12 含 `sina_cache`）、零越权零污染。

**CAVEAT（不予无条件 PASS 的理由）**：
1. **S-1（核心）**：代码级字段在位 ≠ 实测达标；交付自带 5 份 `run_*.json` 全部早于脚本改动、无一含 `sina_cache`，交付 §四"随 run_*.json 落盘"缺自身证据闭环。本复核已用隔离目录补一次真实主流程 run 取得实证（dsqa053），建议 PM 纳入留痕或 12 月真实跑回填。**复核放行 ≠ 抽查达标**。
2. **S-2（非阻塞建议）**：NOT_RUN 早退不带字段属合理（未用缓存），建议后续补 `used:false` 显式哨兵消歧。

**边界遵守**：全程只读生产库/实时库（mode=ro），TTL 复跑与 S-1 探针只写 `data/dsqa053/`（隔离），复跑前备份原件、跑完恢复内容+mtime、自己结果另存（R7）；未污染 dsde119/ 5 份证据与 12 份缓存；未改索引主表/交付件/脚本/DDL/资产台账/任何角色产出；不判 gate（0/23）、不触 OOS、不升 admission、不起子代理；不复核 A/B（PM 已审核）；2 项 AUDIT 人工复核不在本单。阈值与抽查源裁定权归守门人/架构，本复核只裁定事实、证据与影响范围。

**在途未变**：DS-AR-053、DS-QA-051/052 待报告；DS-DE-108 的 R5 死线仍未闭环。**复核放行 ≠ 抽查达标 ≠ 改 admission ≠ R5 闭环 ≠ DS-DE-108 结案**。

**依据**：派单 DS-QA-053 / DS-DE-121（§四 C、§五.5）；交付 DS-DE-121（DE-144）；`scripts/dsde119_monthly_spotcheck.py`（L51/L154~190/L202~203/L251/L315/L346/L355）；`scripts/dsde121_ttl_verify.py` + `data/dsde121/ttl_verify.json`（md5 5c4df911…）+ PM 复跑（c58796ab…）；`data/dsde119/run_*.json` 5 份；`data/dsqa053/qa_evidence.json` + s1_field_landing.json + s1_real_run.json + run_iso/run_*.json；台账 PM-416/419/420/421、DE-144；索引 #319/#323；`01-红线与约束.md` R1/R7/R11。

---

*测试/质量真独立会话 · DS-QA-053 · 2026-11-21 · 复核放行仅限 C 块 TTL 实现与零越权，字段落盘已实证但交付证据待回填，不等于抽查达标/R5 闭环*
