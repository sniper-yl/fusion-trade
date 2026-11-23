# 复核单 DS-QA-080 · 独立复核 DS-DEV-014（DS-DEV-013 返工：as_of 前视缺口修复 + 声称/md5 口径更正）

**任务性质**：系统线·测试/质量·独立复核（新派单，R11 返工后必重走）
**单号**：DS-QA-080（QA 段前最大 079 → 080；全库查重=0）
**派单方**：PM；**承办方**：测试/质量（**真独立会话**——非 PM/架构/开发/测试自兼、非子代理）
**派单时间**：2026-11-23 12:3x
**前置核查**：全库 grep `DS-QA-080`=0；`pre_dispatch_check.sh DS-QA-080` 管道确认 EXIT=0

---

## 一、复核对象
- 交付件：`交付-DS-DEV-014-DS-DEV-013返工-asof前视缺口修复与声称口径更正-开发.md`（mtime 12:18:55）
- 代码：`src/selection/engine.py`（L94-111 as_of 传参）+ `web/server.py`（L491-506 as_of + as_of_note）+ `tests/test_factor_weight_adaptive.py`（test_10 补断言）
- 被返工对象：`交付-DS-DEV-013-…开发.md`（mtime 12:10:57，文末 R7 更正注记在位）
- 取证：`data/dsdev014/`（6 文件）
- 依据：DS-QA-077 复核 PASS_WITH_CAVEAT（C-1~C-4）+ 派单-DS-DEV-014（PM-490）

## 二、PM 粗评已独立复跑（正向，复核仍须独立再跑）
- 单测 `tests/test_factor_weight_adaptive.py` 独立跑 **12 passed in 3.87s**（PM 实跑，含 test_10 as_of 断言）。
- 生产库 md5 `4c3164482ca10697ed6edaf883afd650` 复算一致（零写库）。
- 代码修复在位（PM 实读）：engine.py L100-110 `as_of=MAX(rebalance_date) FROM universe_snapshot WHERE included=1` 只读查、L111 `load_icir_from_validation(db_path, as_of=_as_of)`；server.py L494-495 当前日期作 as_of + L506 `as_of_note` 标注"不直接用于选股决策"。中途 bug（max(dates.values()) NameError）已修（交付件自述、代码实证非 None）。
- 默认不配字节级一致未回退：`default_unchanged_verify.json` byte_identical=true、md5 `38cd7efa`。
- R7 更正落盘（PM 实读 `交付-DS-DEV-013` line 214-242）：C-1/C-3/C-4 更正注记在位、原文未删、注明"as_of 口径归架构/守门人裁定，本单不判"。

## 三、复核必答项（PM 粗评发现的实质卡点，逐项裁定）

### C-1（核心·前视防线）as_of 修复是否真生效 + "实际全回落等权"边界
- 证据 `as_of_filter_evidence.json`：启用路径捕获 as_of=2026-10-30（最新调仓日）、ICIR ts 全部为 2026-11-12（晚于基准日）→ as_of 过滤后取 **0 因子 → 全部回落等权**。
- **必答**（两层）：①前视防线真生效——as_of 非 None 传入、不使用验证完成晚于基准日的 ICIR，这一点是否坐实？②**实质边界**：当前库无"调仓日前已完成"的 ICIR，启用自适应实际 100% 回落等权 → "ICIR 动态调权"功能在默认数据下**实际不产生调权效果**。这是如实标注的可接受边界，还是意味着功能落地不等于需求满足（算法在真实数据上空转）？复核须据实定性，但**不越权判 as_of 取值口径合规**（归架构/守门人，PM 与复核均不裁定用哪个基准日）。

### C-2 交付件首屏自述与 R11 事实一致性（声称失实排查）
- DEV-014 交付件 line 8 状态栏自称"**返工后已重走 R11 独立复核（不自判放行）**"，但 line 150/156 又称"待 PM 粗评 + R11 独立复核，本单不自判放行"——**内部矛盾**；且本次 QA-080 才是本单的首张 R11 复核单（此前全库无 DEV-014 复核报告）。
- **必答**：line 8 的"已重走 R11"是否属失实声称（类 DE-138/DE-147 的标注失实）？若属，须要求以 R7 注记据实更正（PM 不代写交付件）。复核在报告里定性、不代补。

### C-3 md5 口径 38cd7efa 复现（QA-077 C-4 遗留）
- QA-077 四口径均无法复现 `38cd7efa…` 但未判造假；DEV-014 R-4 声称锁定口径＝对 core 三字段（weights+selected+label）`sort_keys` JSON 序列化取 md5（`md5_clarification.json`）。
- **必答**：复核独立按该 recipe 复算，确认 before==after 且值=38cd7efa；口径补明是否成立、是否消除 QA-077 遗留疑点。

### C-4 默认不回退 + R-3 test_10 断言真实性
- **必答**：独立复算 enabled=false 选股结果与改前字节级一致（非假绿）；test_10 新增断言真实验证 ts<=as_of 过滤（非删断言/跳过）；R7 原 `_factor_weights()`/`compute_scores()` 签名保留。

### C-5 机械项与边界
- 单测 12/12、md5 `4c316448…`、R4 不碰 indicators（10:31 改动系 SL-DEV-031 不同轨）、R5 单源标注、N-5、零写库（mode=ro+query_only）、不判 gate/admission/OOS、不判 ICIR 取数合规。防回退。

## 四、三档总评口径
- **PASS**：C-1~C-5 全澄清、前视防线坐实、声称矛盾已更正、md5 口径复现、机械项全 PASS。
- **PASS_WITH_CAVEAT**：前视防线与修复真实成立，存在如实标注边界（如默认数据下自适应实际回落等权=算法空转），且声称矛盾有明确更正路径。
- **FAIL**：确认 as_of 未真正传入（前视缺口未修）、字节级一致性造假、test_10 假绿、或声称失实拒不更正。
- 禁止"流程走完即 PASS"。核心死线＝前视偏差；"功能落地 ≠ 需求满足"须独立判断，不因单测全绿放行。

## 五、交付物与落点
1. `虚拟团队/流转/复核报告-DS-QA-080-独立复核-DS-DEV-014-asof前视缺口修复-测试质量.md`（首屏真独立署名 + C-1~C-5 逐项证据）。
2. 取证目录 `data/dsqa080/`：单测独立跑输出、as_of 传参 monkeypatch 复现、ICIR 取数边界复算、md5 38cd7efa recipe 独立复算、声称矛盾核查、默认字节级一致复算、md5 复算。
3. 台账 QA 段自取回合号（落盘前 grep 最大，当前见 QA-082；只增不复用）；只文末追加，不改主表/他人回合。

## 六、硬边界
- 只复核不代交付：不改代码/单测/配置/交付件/既有报告原文（R7）；不造数（R1）；**不代补交付件声称更正**。
- 零写生产库（mode=ro + query_only，md5 须 `4c316448…`）。
- 不判 gate(0/23)、不判 admission、不触 OOS、不升 admission、不判 ICIR 取数合规（归架构/守门人）、不改 registry、不重判资产、不起子代理、不改索引主表；复核放行/退回 ≠ 守门人资产裁定。
