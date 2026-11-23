# 复核报告 · DS-QA-077 · 独立复核 DS-DEV-013 因子权重自适应引擎（ICIR 动态调权）· 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-077（PM-486 派·系统线·测试/质量段，任务号照用）；台账回合号 **QA-080**（QA-070~079 均已被占用：QA-070=SL-QA-029、QA-071=DS-QA-070、QA-072~079=PM 在途派发与 QA-078=DS-QA-071、QA-079=DS-QA-072，按只增不复用自取 080，双轨注记；撞号按规则报 PM。注意：策略线 SL-DEV-013 系另一条已结案单，与本单不同轨）
> **复核对象**：`交付-DS-DEV-013-因子权重自适应引擎ICIR动态调权-开发.md`（10:44:44）+ `src/selection/weight_adaptive.py`（10:38:02）+ `src/selection/engine.py`（10:38:25）+ `web/server.py`（10:40:11）+ `config/factor_weight.json`（10:38:40）+ `tests/test_factor_weight_adaptive.py`（10:42:47）+ `data/dsdev013/`（6 文件）
> **复核单**：`复核单-DS-QA-077-独立复核-DS-DEV-013-因子权重自适应引擎ICIR动态调权-测试质量.md`（2026-11-23 10:5x）
> **复核执行**：2026-11-23 11:3x~11:4x，本会话独立执行，全程只读（mode=ro）

## 总评：**PASS_WITH_CAVEAT**

**核心功能成立（默认不配选股字节级一致 + 12 单测全过 + 零写库），但 C-1 as-of 缺口按复核单口径作为如实标注的边界定级：当前默认不触发、启用后构成前视风险，须补 as_of 传参+单测或另单跟踪，C-1 已给出明确结论与处置建议，不含糊。**

1. **C-1 定性（核心死线卡点）**：as-of 前视偏差防线**声称与实现不一致**——`load_icir_from_validation(db_path, as_of=None)` 函数层支持 `ts<=as_of` 过滤（实测过滤逻辑正确：69 行→46 行→0 行随 as_of 收紧），但**两个实际调用点（engine.py L97、server.py L493）均未传 as_of，当前实取全部 69 行/23 因子**。交付件 §一「选股时只用验证完成≤基准日的 ICIR」的声称在调用层未落实。**当前无害（默认 enabled=false 路径不读 ICIR、不触发），但启用自适应后构成前视偏差风险**——属**必须修复的潜在缺口**（非当前实际违规）。
2. **C-2 成立**：字节级一致**结论真实**——core_before==core_after 对象级全等，四口径 md5 复算 before==after 全部成立，weights/label/selected 字段级 md5 全等。交付件声称的 md5 数值 `38cd7efa…` 在原始字节/四口径序列化/字段级/文本切片下**均无法复现**，系开发计算时未说明的序列化口径，**非造假**。
3. **C-3 成立但有覆盖缺口**：12/12 PASS 独立复跑（3.41s），断言均非空壳；**`test_10` 未覆盖 as_of 过滤**（仅调无参版本、断言仅 dict 非空+float）——C-1 缺口的重要佐证；test_05b 真验默认不配选股一致、test_07/07b 零 SQL 写断言真实。
4. **C-4 全 PASS**：生产库 md5 `4c316448…` 复算未变；mtime 正序；取证 6 文件在位；R7 原函数保留；未越界声称 gate/admission，§八如实标注 ICIR 合规归架构/守门人；R4 indicators 未碰（该目录 10:31~10:32 改动系策略线 SL-DEV-031 产物，非本单所为）。

**不判 FAIL 的依据**：复核单 FAIL 触发条件（默认路径已读未来 ICIR、字节级造假、单测空壳、越界声称 gate/admission、R1 造数）均不满足——默认路径不读 ICIR、字节级结论真实、单测断言真实、无越界声称。**不判 PASS 的依据**：C-1 缺口须明确定性与处置，不能按无瑕疵放行。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | as-of 前视偏差防线（核心死线） | ⚠️ **潜在缺口（当前无害、启用后有风险）** | 两调用点实参无 as_of，实取全部 69 行/23 因子；过滤逻辑本身正确（69→46→0）；默认 enabled=false 不读 ICIR；启用后前视风险成立；交付件 §一声称与实现不一致 |
| C-2 | 字节级一致（核心） | ✅ **成立** | core_before==core_after 对象级全等；四口径 md5 before==after；字段级 md5 全等；38cd7efa 系未说明口径，非造假 |
| C-3 | 12 例单测实质性与覆盖 | ✅ **成立（有覆盖缺口）** | 12/12 PASS 独立复跑；断言非空壳；**test_10 未覆盖 as_of**（C-1 佐证）；test_05b/07/07b 真实 |
| C-4 | 机械项 + 边界如实性 | ✅ 成立 | md5 未变、mtime 正序、取证 6 文件、R7 保留、无越界声称、待裁定项如实标注、R4 未碰（indicators 改动系 SL-DEV-031） |

## 二、C-1~C-4 逐项证据（独立复算，不采信交付件自述）

### C-1 as-of 前视偏差防线——⚠️ 潜在缺口（当前无害、启用后有风险）

**（a）当前取数确为全部 69 行（无 ts 过滤）——核实：**

- 静态提取两调用点实参（留档 `qa_as_of_md5_probe.json`）：
  - `src/selection/engine.py` L97：`load_icir_from_validation(db_path)`——**无 as_of**
  - `web/server.py` L493：`load_icir_from_validation(PROD_DB)`——**无 as_of**
- 等价 SQL 实查（生产库 mode=ro）：`is_latest=1 AND icir IS NOT NULL` 全量 = **69 行 / 23 因子**，ts 范围 2026-11-12T12:26:12 ~ 13:13:55；代码实调 `load_icir_from_validation(DB)` 返回 **23 因子**——**当前实际取数无 ts 过滤，确认**。

**（b）as_of 过滤逻辑本身正确（缺口在调用层，非函数层）：**

- 加 `as_of=ts 中位时刻` 过滤 → **46 行**（过滤掉 23 行更晚时刻的验证行）；`as_of=2000-01-01` → **0 行**；代码实调 `load_icir_from_validation(DB, as_of=中位时刻)` 正常返回。**函数层 `ts <= as_of` 过滤实现正确，仅调用层未传参**——与 PM 粗评及复核单预判一致。

**（c）默认不配（enabled=false）路径不读 ICIR、当前不触发——确认：**

- `config/factor_weight.json` 实测 `enabled=false`、`algorithm=equal`；
- 代码路径：`engine.py` L96 `if _wcfg.get("enabled")` 为 False → `_icir=None`，**不调 load_icir**；`compute_adaptive_weights` 在 `config is None or not config.get("enabled")` 时强制等权 1/N，**不读 icir_map**。**当前选股完全不读 ICIR，事实确认，当前无害**。

**（d）启用后是否构成前视偏差风险——是，风险成立：**

- 用户改 `enabled=true + algorithm=icir_weight` 后，`engine.py` L97 将调 `load_icir_from_validation(db_path)` 取**全部 69 行/23 因子**的 ICIR（每个因子取最后 ts 行的值）。若选股基准日早于某些因子的验证完成时刻 ts（或后续验证滚动更新产生新行），未过滤取数将用到「验证完成时刻晚于基准日」的 ICIR——**即交付件 §一声称的 as-of 控制未落实，前视偏差风险成立**。

**（e）定性结论（必答，不含糊）：**

- **这属于「当前无害的潜在缺口」，不是「当前实际违规」**：默认路径不触发、当前选股不读 ICIR，无实际前视发生。
- **但属必须修复的死线隐患，不是可搁置的边角**：派单 §三.1 前视偏差死线要求「允许的 ICIR 来源须按 as-of 时点可获得」，交付件 §一声称已落实 as-of 控制，**声称与实现不一致**；函数 docstring 自承「as_of 为 None 时调用方须自行保证不含未来信息」——防线留口、调用层未落实。一旦用户启用自适应即暴露。
- **处置建议（归开发，二选一须明确）**：① 本单修复：engine.py 传选股基准日作 as_of、server.py 传当前日期（或明确标注无 as_of 的边界），补单测覆盖 as_of 过滤（修 test_10 缺口），并更正交付件 §一声称；② 若判另单跟踪，须在后台/研究侧显著标注「启用自适应前须先补 as_of 传参」，不留模糊。**ICIR 取数合规最终裁定归架构/守门人，本复核不越权判因子准入**。

### C-2 字节级一致——✅ 成立（数值差异系口径未说明）

**（a）内容一致性独立复算（留档 `qa_as_of_md5_probe.json`、`qa_md5_origin_stdout.txt`）：**

- `core_before == core_after` **Python 对象级全等**（content_equal=true，顶层键 weights/selected/label 一致）；
- **四口径 md5 复算 before==after 全部成立**：
  - 口径 A（sort_keys+紧凑分隔+ensure_ascii=True，即 PM 口径）：`d11b08db1425a913d1da06162ab9b353` 两边相等；
  - 口径 B（不排序+默认分隔）：`2b5699ce472c2b0a7eea97852ce92ece` 两边相等；
  - 口径 C（indent=2）：`90a113d11e46396f1be93d3b72504c56` 两边相等；
  - 口径 D（ensure_ascii=False）：同口径 A，两边相等。
- **字段级 md5 全等**：weights_before==weights_after（`c638d6a3…`）、label（`68b942ef…`）、selected（`b9b8ddd4…`）——**默认不配选股输出字节级一致的结论真实成立**。

**（b）38cd7efa 数值差异来源澄清：**

- 交付件声称 `core_before_md5=core_after_md5=38cd7efa66c0c2b48945d6c4e39e8e62`。独立复算：原始文件字节（`d7d27e21…`/`cdcbc07f…`，键名 weights_before/after 不同致文件 md5 天然不同）、四口径 JSON 序列化、字段级、core_before 原始文本切片（`b5a005c7…`）**均无法复现 38cd7efa**。
- **结论：38cd7efa 系开发计算时未说明的序列化口径（可能含额外字段或不同序列化方式），但任何口径下 before==after 均成立，内容逐字一致——数值差异未掩盖内容不一致，不构成造假**。建议开发在返工/后续说明中补明该数值的计算口径。

### C-3 12 例单测实质性与覆盖缺口——✅ 成立（有覆盖缺口）

- **独立复跑**：`FT_TEST_DB=data/fusiontrader_slim.db pytest tests/test_factor_weight_adaptive.py -v` → **12 passed in 3.41s**（留档 `pytest_run.txt`），12 例函数名与交付件清单一一对应。
- **断言审查（逐一核对，非空壳）**：test_01 等权归一化（断言权重值+和=1）、test_02 ICIR 归一化（断言具体权重公式值）、test_03 负 ICIR 回落（断言份额公式）、test_04 缺失 ICIR 回落、test_05 默认不配与 `_factor_weights` 全等、test_05b **真跑 `compute_scores` 对照 scores_before.json**（断言 weights/label/selected 全等）、test_06 配置非法回落、test_07/07b 零 SQL 写语句 regex 断言、test_08 R7 原函数保留、test_09 权重和守恒——均有实质断言。
- **覆盖缺口（必答）**：**`test_10_load_icir_from_validation` 未覆盖 as_of 参数**——仅调 `load_icir_from_validation(DB)`（无参），断言仅 `isinstance(icir, dict)` + `len>0` + 值为 float，**未验证 `ts<=as_of` 过滤行为**。**这是 C-1 缺口的重要佐证**：as_of 过滤逻辑无任何单测保护，调用层漏传参亦不会被测试捕获。
- test_05b 确认真验默认不配选股一致（实际执行 compute_scores 而非静态检查）；test_07/07b 零 SQL 写断言真实（代码通读确认 weight_adaptive.py 与路由段无写语句）。

### C-4 机械项 + 边界如实性——✅ 成立

- **生产库 md5 复算**：`4c3164482ca10697ed6edaf883afd650`，与锚点一致，**零写库坐实**。
- **mtime 正序**：派单 10:29:06 < 代码 10:38:02~10:42:47 < 取证 10:37:15~10:43:59 < 交付 10:44:44，正序成立。
- **取证 6 文件在位**：scores_before/after.json、before_after_compare.json、prod_db_md5.json、icir_source_slice.json（source_table=factor_validation_results/source_field=icir/is_latest=1/count=69 核验在位）、test_output.txt。
- **首屏署名**：交付件首屏「开发（真独立会话）」在位；本复核报告首屏署名测试/质量（真独立会话）。
- **R7 原函数保留**：`_factor_weights()` 存在且行为不变（test_08 + 代码通读确认），`compute_scores()` 签名/返回结构未变。
- **未越界声称**：交付件 §六「不判 gate/admission」、§八「ICIR 取数合规最终归架构/守门人裁定」——**如实标注待裁定项，未声称因子准入通过/gate 放行**，边界守住。
- **R4 indicators 未碰**：`src/indicators/` 目录 10:31:50~10:32:29 的改动（新增 factor_weight_engine.py、更新 __init__.py）经文件头自证系**策略线 SL-DEV-031（守门人会话）**产物（读 `config/factor_weight_config.json`，与本单 `config/factor_weight.json` 不同轨），改动时间早于本单代码（10:38 起），**非本单所为，R4 声明成立**。（两条线同日各自实现权重引擎、落点与配置不同，属并行事实，本复核不判对错，仅如实记录。）
- **R5 单源标注**：后台接口与配置的 `icir_source` 字段如实标「单源、非多源交叉验证」，PM-088 守住；禁语 grep 无违规命中。
- 未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表。

---

## 三、问题定性与处置建议

| # | 问题 | 定性 | 归属与处置建议 |
|---|---|---|---|
| 1 | 两调用点未传 as_of，交付件 §一 as-of 控制声称与实现不一致 | **潜在缺口（当前无害、启用后前视风险）**，须修复的死线隐患 | 开发：engine.py 传选股基准日、server.py 传当前日期或明确标注，补 as_of 单测（修 test_10 缺口），更正交付件 §一声称；或另单跟踪但须显著标注启用前须补 |
| 2 | test_10 未覆盖 as_of 过滤 | 覆盖缺口（C-1 佐证） | 随 C-1 修复一并补单测 |
| 3 | md5 数值 38cd7efa 不可复现 | 口径未说明（结论真实，非造假） | 开发补明该数值计算口径 |

## 四、边界声明

- 本复核只读：SQL 全部 mode=ro + query_only，生产库 md5 复算未变；as_of 取数核验仅查询，未写入任何库。
- 未改代码/单测/配置/取证/交付件/既有报告原文（R7）；未造数（R1）。
- **未越权判 ICIR 取数合规（归架构/守门人）**，仅如实定性风险与处置建议；未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表。
- **本复核不构成守门人 admitted 裁定；C-1 处置落地后建议复核确认（若选另单跟踪，须在台账登记跟踪项）。**

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-077（回合 QA-080）独立复核 DS-DEV-013 因子权重自适应引擎ICIR动态调权 · 总评 PASS_WITH_CAVEAT · 取证 data/dsqa077/*
