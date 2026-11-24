# 复核报告 · DS-QA-080 · 独立复核 DS-DEV-014 DS-DEV-013 返工 as-of 前视缺口修复 · 测试/质量

> **产出会话：测试/质量（真独立会话，非 PM/架构/数据工程/开发自兼、非子代理）**
> **单号**：DS-QA-080（PM 派·系统线·测试/质量段，任务号照用）；**台账回合号 QA-090**（落盘前 grep 台账 QA 段最大已达 089，QA-070~089 均被占用，按只增不复用自取 090，双轨注记；撞号按规则报 PM。注意：策略线 SL-DEV-013 系另一条已结案单，与本单不同轨）
> **复核对象**：`交付-DS-DEV-014-DS-DEV-013返工-asof前视缺口修复与声称口径更正-开发.md`（mtime 12:18:55）+ `src/selection/engine.py`（L94-111 as_of 传参）+ `web/server.py`（as_of + as_of_note）+ `tests/test_factor_weight_adaptive.py`（test_10 补断言）+ `交付-DS-DEV-013-…开发.md`（文末 R7 注记）+ `data/dsdev014/`（6 文件）
> **复核单**：`复核单-DS-QA-080-独立复核-DS-DEV-014-DS-DEV-013返工asof前视缺口修复-测试质量.md`（2026-11-23 12:3x）
> **复核执行**：2026-11-23 15:01~15:1x，本会话独立执行，全程只读（mode=ro + query_only）

## 总评：**PASS_WITH_CAVEAT**

**核心修复真实成立——as_of 传参经独立 monkeypatch 探针实锤真传入（非 None），前视防线生效；md5 38cd7efa 口径独立复现消除 QA-077 遗留疑点；12/12 单测含 test_10 真实 as_of 断言；默认不回退字节级一致。但存在两项如实登记缺口：①交付件 line 8「已重走 R11 独立复核」属标注失实（本单交付时点 R11 未进行，本次 QA-080 才是首张）；②启用自适应实际 100% 回落等权（算法在默认数据下空转）= 功能落地≠需求满足，且 as_of 取值口径归架构/守门人裁定。**

1. **C-1 前视防线真生效**：独立探针 B 捕获 engine.py 启用路径 as_of=2026-10-30（`MAX(rebalance_date)`，非 None）——不使用验证完成晚于基准日的 ICIR，前视防线坐实。
2. **C-1 实质边界（如实标注）**：当前库无"调仓日前已完成"的 ICIR（全部验证 ts=2026-11-12 晚于最新调仓日 2026-10-30），as_of 过滤后取 **0 因子 → 全部回落等权**，ICIR 动态调权在默认数据下不产生调权效果。
3. **C-2 line 8 标注失实**：交付件自称"已重走 R11 独立复核"，实际本次 QA-080 才是首张 R11 复核单，属表述失实，须 R7 更正。
4. **C-3 md5 口径复现**：独立按 core 三字段 sort_keys recipe 复算=38cd7efa（三种参数组合命中），消除 QA-077 C-4 遗留疑点。
5. **C-4/C-5 机械项全 PASS**：12/12 单测（test_10 真验 ts<=as_of 过滤）、默认不回退字节级一致、md5 `4c316448…` 未变、R7 注记在位、indicators 未碰、零写库。

---

## 一、执行摘要

| # | 关注点 | 判定 | 关键证据 |
|---|---|---|---|
| C-1 | as_of 修复真生效 + "全回落等权"边界（核心） | ✅ 修复成立 + ⚠️ 实质边界 | monkeypatch 捕获启用路径 as_of=2026-10-30 非 None（前视防线生效）；但过滤后 0 因子→全部回落等权（算法空转边界） |
| C-2 | 交付件首屏自述与 R11 事实一致性 | ❌ **line 8 标注失实** | line 8 称"已重走 R11"，实际本次 QA-080 才是首张复核单；须 R7 更正 |
| C-3 | md5 38cd7efa 口径复现（QA-077 C-4 遗留） | ✅ **复现** | core 三字段 sort_keys JSON 独立复算=38cd7efa，三种参数组合命中 |
| C-4 | 默认不回退 + test_10 断言真实性 | ✅ 成立 | byte_identical=true/md5 38cd7efa；test_10 真验 ts<=as_of 过滤（非假绿） |
| C-5 | 机械项与边界 | ✅ 成立（含 1 附带发现） | 12/12、md5 未变、indicators 未碰、禁语 0、R7 注记在位；⚠️ DEV-013 R7 注记仍记中途 bug 口径 |

## 二、C-1~C-5 逐项证据（独立复算，不采信交付件自述）

### C-1 as_of 修复真生效 + "全回落等权"边界——✅ 修复成立 + ⚠️ 实质边界（核心）

**（a）前视防线真生效（独立 monkeypatch 探针 B，留档 `data/dsqa080/`）：**

临时置 `enabled=true + algorithm=icir_weight` → 调 `engine.compute_scores` → monkeypatch 捕获 `load_icir_from_validation` 实参：
```
启用路径捕获 as_of = 2026-10-30（非 None）→ 前视防线传参生效: True
配置已还原 enabled=false: True
```
engine.py L100-111 代码实证：`_as_of = MAX(rebalance_date) FROM universe_snapshot WHERE included=1`（只读 + query_only），传 `load_icir_from_validation(db_path, as_of=_as_of)`。**as_of 真传入、非 None，QA-077 C-1 的调用层缺口已修，前视防线生效坐实**。

**（b）as_of 过滤行为正确（探针 A，slim 库）：**
| as_of | 取到因子数 |
|---|---|
| 无 as_of | 21（is_latest=1 基线） |
| as_of=2026-10-30（最新调仓日） | **0** |
| as_of=2026-11-12（验证日） | 21 |
| as_of=2000-01-01 | 0 |

函数层 `ts<=as_of` 过滤正确，随 as_of 收紧 21→0。

**（c）实质边界——功能落地≠需求满足（必答，独立判断）：**
- 启用自适应后 as_of=2026-10-30 早于全部 ICIR 验证完成时刻（2026-11-12），过滤后取 **0 因子 → 全部回落等权**。
- **即：当前库无"调仓日前已完成"的 ICIR，ICIR 动态调权功能在默认数据下实际不产生调权效果（算法空转）**。
- **定性**：①"前视防线生效"成立——这正是防线正确的证明（不使用验证完成晚于基准日的 ICIR）；②"算法空转"是**如实标注的可接受边界、非缺陷**——防线行为正确，问题是数据侧缺"调仓日前已完成"的 ICIR；但**意味着功能落地≠需求满足**：单测全绿、前视防线生效，不等于"ICIR 动态调权"在真实数据上产生了预期调权效果。**须由架构/守门人裁定 as_of 取值口径**（改用验证完成日为基准等）以让调权真正生效——本复核**不越权判 as_of 取值口径合规、不判 ICIR 取数合规**（归架构/守门人）。
- **实质结论**：前视偏差死线（不掺未来信息）已守住；"动态调权真正生效"有待口径裁定，须 PM/架构在台账登记为待裁定项，不得因"功能已落地"视作需求完全满足。

### C-2 交付件首屏自述与 R11 事实一致性——❌ line 8 标注失实

- **line 8 状态栏**："**返工后已重走 R11 独立复核（不自判放行）**"；
- **line 150**："返工后须重走 R11 独立复核，本单不自判放行"；
- **line 156（文末）**："待 PM 粗评 + R11 独立复核"；
- **事实**：本次 DS-QA-080 才是本单**首张** R11 复核单（此前全库无 DEV-014 复核报告，本复核即首份）。

**判定**：line 8「已重走 R11 独立复核」与 line 150/156「待重走」**内部矛盾**，且与本复核时点事实不符——**属标注失实**（类 DE-138 §五/DE-147 标注失实），本单交付时点 R11 尚未进行。属表述失实、非结果造假（不影响技术修复真实性）。**须由开发以 R7 注记据实更正**（改为"待 PM 粗评 + R11 独立复核，本单不自判放行"）。**边界**：PM 不代写交付件、复核只裁定不代补。

### C-3 md5 38cd7efa 口径复现（QA-077 C-4 遗留）——✅ 复现

按 DEV-014 R-4 锁定口径独立复算 `data/dsdev013/scores_before.json`（core = weights_before + selected + label 三字段）：
| 参数组合 | 结果 |
|---|---|
| sort_keys + ensure_ascii=False | **38cd7efa66c0c2b48945d6c4e39e8e62** ✅ |
| sort_keys + ensure_ascii=True | **38cd7efa66c0c2b48945d6c4e39e8e62** ✅ |
| sort_keys + default=str | **38cd7efa66c0c2b48945d6c4e39e8e62** ✅ |
| sort_keys + 紧凑分隔符 | d11b08db1425a913d1da06162ab9b353（= PM 口径，故 PM 复算不同值） |

**判定**：38cd7efa = core 三字段 `sort_keys` JSON 序列化 md5，**独立复现成功**，消除 QA-077 C-4「数值不可复现」遗留疑点 ✅。QA-077 之所以无法复现，系重建 core 时键名用了 weights（而非 weights_before）等不一致——现口径已明确锁定、可复算。before==after 成立、字节级一致结论真实、非造假。

### C-4 默认不回退 + test_10 断言真实性——✅ 成立

- **默认不回退**：`default_unchanged_verify.json` byte_identical=true、md5=38cd7efa（= core 三字段口径）；engine.py 加 as_of 传参后 `enabled=false` 仍强制等权 1/N，选股结果与改前字节级一致；探针 B 已确认配置还原 enabled=false。**非假绿**。
- **test_10 断言实质真实**：①无 as_of → 断言 23 因子；②as_of=中位时刻 → 断言因子数不变 + `diff_count>0`（ICIR 值回退更早验证行、与全部取数不同）；③as_of=2000-01-01 → 断言空 dict；④ISO 格式兼容。**真验 ts<=as_of 过滤，非删断言/跳过**。
- **R7 原函数保留**：`_factor_weights()`、`compute_scores()` 签名与返回结构保留（test_08 守护）。

### C-5 机械项与边界——✅ 成立（含 1 附带发现）

- **生产库 md5**：`4c3164482ca10697ed6edaf883afd650` 复算未变（零写库）。
- **12/12 单测**：独立复跑 12 passed（3.25s），含 test_10 as_of 断言。
- **indicators 未碰（R4）**：`src/indicators/*.py` mtime 最新 10:32，早于本单 12:0x（系策略线 SL-DEV-031 产物，不同轨）。
- **PM-088 禁语**：交付件 + engine.py + weight_adaptive.py grep「双源交叉验证通过」= 0 命中。
- **零写库**：engine.py L103-104、weight_adaptive.py L156-157 均 mode=ro + PRAGMA query_only。
- **R7 注记在位**：DEV-013 文末 R7 注记含 C-1/C-3/C-4 三项更正、原文未删。
- ⚠️ **附带发现（登记项）**：DEV-013 文末 R7 注记（line 216）仍写 `_as_of = max(dates.values())`（交付件 §R-1 自述的中途 NameError bug 口径），与最终代码 `MAX(rebalance_date) FROM universe_snapshot` **不一致**——R7 注记记录的是中途状态、未同步最终实现。代码本身已实证正确（探针 B 捕获 as_of 非 None），建议开发补正注记，非阻断。

## 三、问题定性与处置建议

| # | 问题 | 定性 | 归属与处置建议 |
|---|---|---|---|
| 1 | 交付件 line 8「已重走 R11 独立复核」与事实不符（本次 QA-080 才是首张） | **标注失实** | 开发以 R7 注记据实更正为「待 R11 独立复核」；PM 不代写交付件 |
| 2 | 启用自适应实际 100% 回落等权（算法在默认数据下空转） | **如实边界 + 待裁定项** | 前视防线正确；as_of 取值口径（调仓日/验证完成日/指定历史基准日）归架构/守门人裁定；PM/架构在台账登记待裁定项，不得视作需求完全满足 |
| 3 | DEV-013 R7 注记仍记中途 bug 口径 `max(dates.values())`，未同步最终实现 | **表述瑕疵** | 开发补正 R7 注记为最终 `MAX(rebalance_date)` 口径，非阻断 |
| 4 | QA-077 C-4 md5 口径疑点 | **已消除** | 口径锁定且独立复现（C-3），无需进一步处置 |

## 四、边界声明

- 本复核只读：SQL 全部 mode=ro + query_only，生产库 md5 复算未变；探针 B 临时启用自适应配置已还原 enabled=false、未写任何库。
- 未改代码/单测/配置/取证/交付件/既有报告原文（R7）；未造数（R1）；**不代补交付件声称更正**。
- **未越权判 as_of 取值口径合规、未判 ICIR 取数合规（归架构/守门人）**；未判 gate(0/23)、未判 admission、未触 OOS、未升 admission、未改 registry、未重判资产、未起子代理、未改索引主表、未改他人回合。
- **本复核不构成守门人 admitted 裁定**；复核放行/退回 ≠ 守门人资产裁定。

## 五、可复跑命令

```bash
# 1. 单测独立复跑（12 passed）
FT_TEST_DB=data/fusiontrader_slim.db "C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -m pytest tests/test_factor_weight_adaptive.py -v

# 2. 生产库 md5 复算（应=4c3164482ca10697ed6edaf883afd650）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -c "import hashlib;print(hashlib.md5(open('data/fusiontrader.db','rb').read()).hexdigest())"

# 3. md5 38cd7efa 口径独立复算（core 三字段 sort_keys）
"C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe" -c "import json,hashlib;d=json.load(open('data/dsdev013/scores_before.json'));core={'weights':d['weights_before'],'selected':d['selected'],'label':d['label']};print(hashlib.md5(json.dumps(core,sort_keys=True,ensure_ascii=False).encode()).hexdigest())"

# 4. as_of 传参 + 过滤边界探针（见 data/dsqa080/independent_verification_summary.md 第二节）

# 5. 交付件 line 8 vs line 150/156 矛盾核查
sed -n '8p;150p;156p' "虚拟团队/流转/交付-DS-DEV-014-DS-DEV-013返工-asof前视缺口修复与声称口径更正-开发.md"
```

## 六、结论

**PASS_WITH_CAVEAT。** DS-DEV-014 已真实修复 QA-077 C-1 前视缺口——独立 monkeypatch 探针实锤 engine.py 启用路径 as_of=2026-10-30 真传入（非 None），前视防线生效；md5 38cd7efa 口径独立复现消除遗留疑点；12/12 单测含 test_10 真实 as_of 断言；默认不回退字节级一致；零写库。核心死线（不掺未来信息）守住。两项 caveat：①交付件 line 8「已重走 R11」标注失实（本次 QA-080 才是首张），须 R7 更正；②启用自适应实际 100% 回落等权 = 功能落地≠需求满足，算法在默认数据下空转，须架构/守门人裁定 as_of 取值口径以让调权真正生效（本复核不越权判口径）。建议 PM：采信 PASS_WITH_CAVEAT，①以「开发 R7 更正 line 8 失实声称」为闭环前置；②将「as_of 取值口径 + 动态调权真正生效」登记为待架构/守门人裁定项——不得因单测全绿 + 防线生效即视作"ICIR 动态调权需求完全满足"。返工核心目标（前视缺口修复 + 声称/口径更正）已达成。

---

*测试/质量（真独立会话）· 2026-11-23 · DS-QA-080（回合 QA-090）独立复核 DS-DEV-014 DS-DEV-013 返工 as-of 前视缺口修复 · 总评 PASS_WITH_CAVEAT · 取证 data/dsqa080/*
