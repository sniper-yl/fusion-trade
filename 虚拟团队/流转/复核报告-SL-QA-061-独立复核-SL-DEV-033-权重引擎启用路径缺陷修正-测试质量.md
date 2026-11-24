# 复核报告 · SL-QA-061 · 独立复核 SL-DEV-033（权重引擎启用路径缺陷修正）· 测试/质量

**产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）**

- 单号：SL-QA-061（策略线·测试/质量段）
- 复核对象：`src/indicators/factor_weight_engine.py` L148-L157（门逻辑修正）+ `tests/test_factor_weight_engine.py`（test_11/test_12 新增）+ `交付-SL-DEV-033-权重引擎启用路径缺陷修正-开发.md`
- 对应复核单：`复核单-SL-QA-061-独立复核-SL-DEV-033-权重引擎启用路径缺陷修正-测试质量.md`
- 本报告 mtime：2026-11-23 17:2x CST
- 取证目录：`data/slqa061/`（`qa_verify.py` + `qa_evidence.json` + `qa_verify_stdout.txt`）
- **独立重算原则**：以 `复核报告-SL-QA-057` 记录的 C-1 原文与**旧门逻辑**为基准独立复算与反例构造，**不采信**交付件「已闭环」自述与守门人粗评结论。

---

## 总评：**PASS_WITH_CAVEAT**

**一句话结论（人话版）**：这个缺陷**真的修好了，而且修到位了**——我把"改一个开关就该生效"的场景独立跑了一遍，确实按新算法算权重了；原来 12 例单测一个都没坏，现在 14 例全过。**三处要如实登记**：①新增的两条单测里，只有一条真正"能抓出这个 bug"，另一条是旧代码也能过的（不造假、但别当它是新防线）；②文档说"开了开关就走新算法"，但如果你**同时手动指定了另一种算法**，开关会被你的手动选择盖掉——文档没提这个例外；③生产库指纹和本轮之前不同，是**另一个并行任务**入库造成的，与本复核无关（本会话全程只读、没连库）。

---

## §一 执行摘要

| 项 | 结果 | 关键证据 |
|---|---|---|
| V1 L149 门逻辑修正落地 | ✅ PASS | 6 场景逻辑门穷举；S2（C-1 核心场景）实测 `{a:0.25, b:0.75}` 走 ICIR |
| V2 14 例单测独立复跑 | ✅ PASS | `14 passed in 0.99s`，0 failed / 0 error |
| V3 test_11 独立复跑 | ✅ PASS | `test_11_enabled_true_default_mode_equal_walks_icir PASSED` |
| V4 test_12 独立复跑 | ✅ PASS | `test_12_enabled_true_default_mode_icir_walks_icir PASSED` |
| V5 零越权 | ✅ PASS | 引擎零 factors 引用/零 SQL；`src/factors/` 零 11-23 改动；派单后 `src/` 改动面**仅 1 文件** |
| V6 三必答 + 可复跑 | ✅ PASS | 三必答实质在位；§八 偏差表 5 行齐全；交付件 §二 命令独立复跑 `asserted_ok=true` |
| A-1 enabled=T×dm=equal 真走 ICIR | ✅ 裁定通过 | S2 实测 0.25/0.75（非采信自述） |
| A-2 14 例独立复跑全过 | ✅ 裁定通过 | 16 测试函数构成 14 例 |
| A-3 src/factors/ 真未改 | ✅ 裁定通过 | mtime ≥2026-11-23 的 `.py` 文件 = 0 |
| A-4 §八 偏差声明诚实 | ✅ 裁定通过 | 第 5 项 C-1 原文/来源/「已闭环」三格齐全，与实测一致 |
| R11 三机械校验 | ✅ 全过 | 时序严格正序；首屏真独立署名；证据脚本任何人可重跑 |

**C-1 修复有效性双重自证**：
1. **旧逻辑反例**：旧门逻辑 `eff_mode=='icir' and (mode=='icir' or enabled)` 在 S2 下返回 `equal`（缺陷成立）→ 修正后返回 `icir`（缺陷已修）。`c1_defect_was_real = true`。
2. **核心保障未被破坏**：真实配置文件 `config/factor_weight_config.json` 实测 `enabled=false`、传 ICIR 仍得等权 `{a:0.5, b:0.5}` —— 「默认不配 = 等权」这一 A-2 核心保障**未被本次修正破坏**（`core_safeguard_intact = true`）。

---

## §二 V1–V6 逐项（独立核对，不复用交付方数字）

### V1 · L149 门逻辑修正落地 —— ✅ PASS

新门逻辑（L148-L157）实测 6 场景穷举（配置层 patch，**零文件改动**）：

| # | default_mode | enabled | 显式 mode | 实测权重 | 走 ICIR？ |
|---|---|---|---|---|---|
| S1 | equal | false | 无 | `{a:0.5, b:0.5}` | ❌（默认不配，正确） |
| **S2** | **equal** | **true** | 无 | **`{a:0.25, b:0.75}`** | **✅（C-1 核心判别场景）** |
| S3 | icir | true | 无 | `{a:0.25, b:0.75}` | ✅ |
| S4 | equal | true | icir | `{a:0.25, b:0.75}` | ✅ |
| S5 | icir | true | **equal** | `{a:0.25, b:0.75}` | ✅（**显式参数优先**，见 C-2） |
| S6 | icir | false | 无 | `{a:0.25, b:0.75}` | ✅（default_mode 权威） |

**S1 是负向对照**：若修正误把 `enabled` 全局短路（即不管 enabled 一律等权），S2 会变回等权、S1 会坏；若误把开关变成无条件生效，S1 会走 ICIR 破坏默认保障。两者同时成立，证明优先级链 `显式 mode > enabled > default_mode` **精确落地**。

### V2 · 14 例单测独立复跑 —— ✅ PASS

```
14 passed in 0.99s
returncode=0, passed=14, failed=0, errored=0
FT_TEST_DB=data/fusiontrader_slim.db（不碰生产库）
```

16 个测试函数构成 14 例（`test_09`/`test_09b`、`test_10`/`test_10b` 等成对，与交付件「原 12 + 补 2」口径一致）。

### V3 · test_11 —— ✅ PASS
`test_11_enabled_true_default_mode_equal_walks_icir PASSED` —— **这是真正判别 C-1 的硬用例**。

### V4 · test_12 —— ✅ PASS（但对 C-1 无判别力，见 C-1）
`test_12_enabled_true_default_mode_icir_walks_icir PASSED`。

### V5 · 零越权 —— ✅ PASS

| 子项 | 实测 |
|---|---|
| R4 边界隔离（AST 扫描引擎 import） | 仅 `__future__ / json / pathlib / typing`；`imports_any_factors = false` |
| 引擎零 SQL 写 | `engine_has_sql_write = false`、`engine_mentions_sqlite = false` |
| `src/factors/` 未改（A-3） | mtime ≥ 2026-11-23 的 `.py` 文件数 = **0** |
| 派单后 `src/` 全量改动面 | **仅 `src\indicators\factor_weight_engine.py`（16:05:38）一个文件** |
| 生产库 | 本会话**未连库**，md5 以文件哈希核对；未写库、未改 registry |

### V6 · 三必答 + 可复跑 —— ✅ PASS

- 三必答实质在位：`不连库`/`ICIR 由调用方传入`、`equal=1/N`·`icir=ICIR/ΣICIR`、`无信号、无回测、无写库`。
- §八 偏差表 **5 行齐全**；第 5 项原文：`**C-1 启用路径缺陷（SL-QA-057 Caveat C-1）**：enabled=true 单开关在 default_mode=equal 下不生效…` 状态格 `✅ **已闭环**`。
- 交付件 §二 手工验证命令**独立复跑**：`enabled=true + default_mode=equal -> {'a': 0.25, 'b': 0.75}` + `ASSERT_OK`（不采信其预期输出段）。

---

## §三 关注点 A-1~A-4 独立裁定

**A-1 · enabled=true × default_mode=equal 是否真走 ICIR 加权** → **裁定通过**。
S2 实测 `{'a': 0.25, 'b': 0.75}`（ICIR 1.0:3.0 归一化 = 0.25/0.75），与等权 0.5/0.5 明确不同。同时旧逻辑在同一场景返回 `equal`，坐实「缺陷曾真实存在 → 现已修」的完整因果链，而非仅"当前行为正确"。

**A-2 · 14 例单测是否独立复跑全过** → **裁定通过**。
14 passed / 0 failed / 0 error，`returncode=0`；test_11、test_12 逐项抓名确认在集合内且 PASSED。

**A-3 · src/factors/ 是否真未改** → **裁定通过**。
mtime ≥ 2026-11-23 的 `src/factors/**/*.py` = 0 个；AST 另证引擎不 import 任何 factors 模块（双重坐实）。

**A-4 · §八 偏差声明是否诚实（C-1 已闭环标注）** → **裁定通过**。
第 5 项偏差如实登记：缺陷原文与 SL-QA-057 C-1 原文一致、来源指向「SL-QA-057 独立复核（PASS_WITH_CAVEAT）」、状态「已闭环」并给出闭环证据（L149 逻辑修正 + test_11/12 + 14 passed）。本次独立实测与该声称一致，未发现夸大或虚标。

---

## §四 R11 三机械校验

| 校验项 | 结果 | 实测值 |
|---|---|---|
| ① mtime 正序 | ✅ | 派单 `15:28:41` < 引擎 `16:05:38` < 单测 `16:06:00` < 交付件 `16:06:52` < 粗评 `16:11:34` < 复核单 `16:52:41` < 本报告 `17:2x`（严格正序） |
| ② 首屏真独立署名 | ✅ | 第 3 行「产出会话：测试/质量（真独立会话，非 PM/守门人/架构/开发/数据工程自兼、非编排子代理）」 |
| ③ 证据可复跑 | ✅ | `data/slqa061/qa_verify.py` 一键复跑全部 V1~V6 + A-1~A-4，命令见 §五 |

**编号注记（双轨）**：派单给的基线「QA 段最大=QA-091」**两次过期**——落盘前 grep 实测最大=QA-092（SL-QA-059），追加前复测又见 QA-093 已被 DS-QA-083 会话占用。本回合自取 **QA-094**，未复用任何既有号。

---

## §五 可复跑命令（任何人可重跑）

```bash
cd D:/文档/WorkBuddy/FusionTrader

# 1. 一键复跑本复核全部证据（V1~V6 + A-1~A-4，证据写 data/slqa061/qa_evidence.json）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" data/slqa061/qa_verify.py

# 2. 全量单测独立复跑（14 passed）
FT_TEST_DB=data/fusiontrader_slim.db pytest tests/test_factor_weight_engine.py -v

# 3. 生产库指纹核对（只读文件哈希，不连库）
md5sum data/fusiontrader.db        # 本轮基线 = 2a51e350ca90e34c198a0be032080ad5
```

---

## §六 结论：**PASS_WITH_CAVEAT**

**V1~V6 全部 PASS、A-1~A-4 全部裁定通过**。L149 门逻辑修正真实落地（S2 核心场景实测走 ICIR、旧逻辑反例证明缺陷曾真实存在）；14 例单测独立复跑全过；`src/factors/` 与 registry 零改动、派单后 `src/` 改动面仅引擎一个文件；「默认不配 = 等权」核心保障经真实配置实测未被破坏；§八 偏差声明诚实。R11 三机械校验全过。

**三项 caveat（如实登记，均非红线触碰、均不阻断放行）**：

| # | caveat | 性质 | 处置建议 |
|---|---|---|---|
| **C-1** | `test_12`（enabled=T × dm=icir）**在旧逻辑下同样走 icir** → 对 C-1 **无判别力**；真正判别缺陷已修的只有 `test_11`（S2）。C-1 修复未被虚假覆盖，但 test_12 现值仅为对称性/防回归 | 测试判别力不足（非造假），派单 C1 要求的两条用例中一条"形式合规、实质冗余" | 建议后续补 `enabled=T × dm=icir × 显式 mode='equal'` 反例，锁死「显式参数优先」的优先级链；或注明 test_12 的定位是防回归 |
| **C-2** | §五 声称「enabled=true 时即便 default_mode=equal 也走 ICIR 加权」，但 `enabled=T × 显式 mode='equal'` 实测**仍走等权**（显式参数优先级高于开关）。默认路径（不传 mode）文档与实现一致、C-1 闭环成立 | 文档表述边界不完整，非实现错误 | 建议在 §五/§十 补一句「显式传 mode 时覆盖配置文件开关」 |
| **C-3** | 生产库 md5 本轮基线 `2a51e350…`（mtime `15:49:48`），与更早的 `4c316448…` 不同 | **非本会话**：归因并行会话 SL-DE-094 六步入库（`fingerprint_after_slde094.json` 落盘 `15:49:38` < 库文件 mtime `15:49:48`，建表 `stock_l4_fund_flow_eastmoney`）；本会话全程未连库 | 无需本单处置；PM 侧记一条「生产库锚点已由 SL-DE-094 重新基线化」即可 |

### 边界声明（本复核会话未做）

- 未写生产库、未连库（md5 以文件哈希核对）；未改 `src/`、未改 `config/`、未改 registry；
- 未判 gate/admitted、未代守门人裁定、未触 OOS；未起子代理；
- **未采信任何自述**——所有结论经独立复跑（含交付件 §二 命令、旧逻辑反例、真实配置负向对照）；
- 未创建/修改任何 `交付-*.md`、`派单-*.md`、`gate单-*.md`；未改索引主表与既有台账回合；未代写他人产出。

**复核放行 ≠ 守门人资产裁定 ≠ 启用 ICIR 加权的生产启用**（后者仍归守门人，D-1 受控）。

---

**依据**：复核单-SL-QA-061、`01-红线与约束.md` R1/R4/R7/R11、`复核报告-SL-QA-057`（C-1 原文 + 旧门逻辑 S1~S4 实测）、`派单-SL-DEV-033`、`交付-SL-DEV-033`、测试质量启动提示词。