# 复核单 DS-QA-077 · 独立复核 DS-DEV-013（因子权重自适应引擎：按 ICIR 动态调权）

**任务性质**：系统线·测试/质量·独立复核（新派单）
**单号**：DS-QA-077（QA 段前最大 DS-QA-076 → 077）
**派单方**：PM
**承办方**：测试/质量（**真独立会话**——非 PM/架构/数据工程/开发自兼，非子代理。R11 铁律：复核报告只能由测试/质量会话产出）
**派单时间**：2026-11-23 10:5x
**前置核查**：`pre_dispatch_check.sh DS-QA-077` EXIT=0；单号前缀与文件名查重=0

---

## 一、复核对象

- 交付件：`虚拟团队/流转/交付-DS-DEV-013-因子权重自适应引擎ICIR动态调权-开发.md`（mtime 10:44:44）
- 派单：`虚拟团队/流转/派单-DS-DEV-013-因子权重自适应引擎ICIR动态调权-开发.md`（mtime 10:29:06）
- 代码：`src/selection/weight_adaptive.py`（新建 10:38:25）、`src/selection/engine.py`（增量，compute_scores L88-106）、`web/server.py`（增量，GET /api/factor/weights L472-503）、`config/factor_weight.json`（新建）
- 单测：`tests/test_factor_weight_adaptive.py`（12 例，mtime 10:42:47）
- 取证：`data/dsdev013/`（6 文件：scores_before/after.json、before_after_compare.json、prod_db_md5.json、icir_source_slice.json、test_output.txt）
- 需求出处：`FusionTrader_开发流程规范.md` §阶段1 checklist 第 83 行（因子权重按 ICIR 自适应，后台·可读可见·配置保留·默认不配）；产品规范 V2.1 §3.3.1 / 术语表 N-9

## 二、PM 粗评已独立复跑的项（正向，复核仍须独立再跑确认）

PM 未采信交付件自述，已独立复跑：
- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复算一致（零写库坐实）；mtime 正序（派单 10:29 < 代码 10:38~10:40 < 取证 10:37~10:43 < 交付 10:44:44）。
- 单测 `tests/test_factor_weight_adaptive.py` **独立跑 12/12 PASS**（3.29s），12 例函数名与交付件清单一一对应。
- 字节级对照：`before_after_compare.json` 的 `core_before`/`core_after` 内容逐字相同（weights/selected/label 全等）、`byte_identical=true`；PM 用规范 JSON 序列化复算两者 md5 相等（`d11b08db…`）。
- ICIR 来源切片 `icir_source_slice.json`：`source_table=factor_validation_results`、`source_field=icir`、`is_latest=1`、`count=69`、sample 含 ts 与 evaluation_method，在位。
- 代码静态核查：`compute_adaptive_weights` 默认不配（config=None 或 enabled=False）走强制等权 1/N、分支内不读 icir_map/收益列；`load_icir_from_validation` 用 `mode=ro + PRAGMA query_only=ON`；接口 `GET /api/factor/weights` 只读；`_factor_weights()` 原样保留（test_08）。

## 三、复核必答项

### C-1（核心卡点·死线）as-of 前视偏差防线——声称与实现的一致性
- **PM 独立发现的实质缺口**：交付件 §一"为何不含未来信息"声称"选股时只用「验证完成 ≤ 基准日」的 ICIR"（as-of 控制）；`load_icir_from_validation(db_path, as_of=None)` 函数本身**支持** `ts <= as_of` 过滤。
- **但两个实际调用点都没传 as_of**：
  - `src/selection/engine.py` L97：`weight_adaptive.load_icir_from_validation(db_path)`（注释写"as-of 历史验证值"但实参无 as_of）
  - `web/server.py` L496：`weight_adaptive.load_icir_from_validation(PROD_DB)`（同样无 as_of）
- 函数 docstring 自承："若 as_of 为 None 则取全部 is_latest=1，此时调用方须自行保证所取 ICIR 不含未来信息——最终合规裁定归架构/守门人"。**即：防线在函数层留了口、但调用层未落实**。
- **必答**：① 核实当前取数是否确为全部 69 行（无 ts 过滤）；② 默认不配（enabled=false）路径不读 ICIR、当前不触发——确认此事实；③ **一旦用户启用自适应（enabled=true），是否构成前视偏差风险**（用到验证完成时刻晚于选股基准日的 ICIR）？④ 这属于"当前无害的潜在缺口"还是"必须本单修复的死线违反"？给出明确结论。**注意边界**：ICIR 取数合规最终裁定归架构/守门人，本单不越权判因子准入；但复核须如实定性风险、指出是否需要补 as_of 传参 + 单测，或另单跟踪。禁止含糊带过。

### C-2（核心卡点）字节级一致——md5 口径与真实性
- 交付件 §四声称 `core_before_md5=core_after_md5=38cd7efa66c0c2b48945d6c4e39e8e62`、`BYTE_IDENTICAL=True`。
- PM 用规范 JSON 序列化（sort_keys+紧凑分隔）复算得 `d11b08db1425a913d1da06162ab9b353`，两边相等但**与交付件声称的具体 md5 数值不同**（差值应源于序列化口径/字段范围不同，内容本身逐字相同）。
- **必答**：复核独立复算并说明 md5 口径差异来源（是序列化方式、还是纳入字段不同）；确认"默认不配选股输出字节级一致"这一**结论**真实成立（weights/selected/label 全等）。若数值差异掩盖了内容不一致，即 FAIL。

### C-3 12 例单测实质性与覆盖缺口
- 独立跑确认 12/12；逐一核对每例断言真实性（非 pass 空壳）。
- **必答**：`test_10_load_icir_from_validation` 是否覆盖了 as_of 参数（按 ts<=as_of 过滤）？PM grep 未见 as_of 断言——若未覆盖，是 C-1 缺口的重要佐证，须指出。`test_05b_default_disabled_selection_identical` 是否真验默认不配选股一致。`test_07/07b` 零 SQL 写断言是否真实。

### C-4 机械项 + 边界如实性
- md5、mtime 正序、取证 6 文件、首屏署名、R7 原函数保留、不判 gate(0/23)/admission、不触 OOS、R4 未碰 indicators、R5 单源标注（接口 icir_source 如实标"单源非双源"）、N-5 配置错误只落后台不上用户页面、未起子代理、未创建复核报告。逐项 PASS/FAIL + 证据。
- **必答**：交付件是否越界声称"因子准入通过/gate 放行"？是否如实标注"ICIR 取数合规最终归架构/守门人裁定"这一待裁定项？

## 四、三档总评口径

- **PASS**：C-1 确认当前默认路径无害且风险已如实定性并给出处置（补 as_of 或另单）、C-2 字节级一致结论真实且口径差异澄清、C-3/C-4 全 PASS。
- **PASS_WITH_CAVEAT**：核心功能成立（默认字节级一致 + 12 单测 + 零写库），但 as-of 缺口作为如实标注的边界（当前默认不触发、启用后需补），且 C-1 给出可信结论与处置建议。
- **FAIL**：确认字节级一致结论造假（内容实际不一致）、as-of 缺口被证实为当前实际违规（默认路径已读未来 ICIR）、单测空壳、越界声称 gate/admission 放行、或 R1 造数。

## 五、交付物与落点

1. `虚拟团队/流转/复核报告-DS-QA-077-独立复核-DS-DEV-013-因子权重自适应引擎ICIR动态调权-测试质量.md`——首屏标注"产出会话：测试/质量（真独立会话）"，三档总评 + C-1~C-4 逐项证据。
2. 取证目录 `data/dsqa077/`：独立跑 12 单测输出、两调用点 as_of 实参核查证据、as_of 取数行数核验（全部 69 行 vs 过滤后）、字节级 md5 口径复算、C-3 单测断言审查、md5 复算、文件清单与 mtime。
3. 台账 QA 段自取回合号（以台账实际最大为准），只在文末追加变更记录，不整体重写台账、不改他人回合；索引主表状态行由 PM 改。

## 六、硬边界

- 只复核不代交付，不改代码/单测/配置/取证/交付件/既有报告原文（R7）；不造数（R1）。
- 零写生产库和实时库业务表（只读 `mode=ro`）；md5 须保持 `4c316448…`。
- 不判 gate(0/23)、不判 admission、不判 ICIR 取数合规（归架构/守门人，只如实定性风险与建议）、不触 OOS、不升 admission、不改 registry、不重判资产（DA-SYS-03/07 归守门人）、不起子代理、不改索引主表。
- **C-1 as-of 缺口、C-2 字节级一致为核心卡点必须给结论**；禁止"流程走完即 PASS"；确认默认路径已读未来 ICIR 或字节级结论造假即 FAIL。
