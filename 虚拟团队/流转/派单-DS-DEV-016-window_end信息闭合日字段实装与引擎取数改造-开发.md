# 派单 · DS-DEV-016 · window_end 信息闭合日字段实装与引擎取数改造 · 开发

**派单方**：项目经理（PM）
**承接方**：开发
**派单时间**：2026-11-24 18:0x
**性质**：架构放行后的实装单（AR-065 / DS-AR-062 裁定落地）
**单号**：DS-DEV-016（DEV 段前最大 015→016、全库前缀查重=0）
**台账回合**：PM 派单后登记（PM 段递增）

---

## §一 背景与依据（必读）

- **架构裁定**：`流转/裁定-DS-AR-062-调权生效新口径ICIR数据窗口截止日字段-架构.md`（AR-065，11-24 17:5x）——B 放行，确立 `window_end`（信息闭合日）字段口径，引擎前视过滤从 `ts ≤ ?` 改为 `window_end ≤ ?`。
- **裁定核心定义（§二.1，本单实装的唯一口径来源）**：
  ```
  window_end = T_last_closed + H 个交易日
  ```
  其中 T_last_closed ＝ 验证窗口内最后一个「其 T→T+H 未来收益行情已实际存在（完整回收）」的截面日；H ＝ 该因子绑定持有期（h5/h20）。**window_end 不是最后一个截面日、不是最后一个行情日。**
- **驳回的前置教训（勿重犯）**：PM 曾提请 window_end=截面末日（2026-10-30），被架构驳回——末截面 IC 用到 T+H 交易日价格（`cross_section.py` L39 HORIZON=5 / L107 future=T 后价格 / L115 IC=T+H 价格），标截面末日＝新字段名重犯前视红线。**本单推导 window_end 必须用 §二.1 公式，禁止取截面末日。**
- **关联**：AR-063（as_of 口径，验收标准已 R7 更正为 window_end≤as_of）、AR-064（ts 禁回填，本单 ts 一字不动）、SL-AR-009（双持有期口径，holding_period 列 SL-DE-127 已落）。

## §二 任务范围（R-1~R-4）

### R-1 schema 加列 window_end
- `factor_validation_results` 加列 `window_end`（类型建议 TEXT/DATE，存交易日；可空）。
- **语义由裁定 §二.1 锁定**：每行取值**由该次验证的截面清单 + 持有期确定推导**，**禁止手填**。
- schema 变更走 **DS-DE-008 六步**（备份→副本验证 wal_checkpoint→主库→前后指纹→fp_diff 仅目标表→新锚点）+ **AR-063 新判据**（本单自比对 fp_diff 仅 target_changed、unexpected=[]）。
- 可与 AR-064 裁决⑤ `holding_period` 列同批（SL-DE-127 已落 holding_period，本单只补 window_end 一列）。

### R-2 引擎取数改造
- `src/selection/weight_adaptive.py` `load_icir_from_validation`：过滤字段 `ts <= ?` → **`window_end <= ?`**。
- **R7 只增不改**：旧 `ts≤` 分支删除属行为变更，本单连同单测一并改（现状 `ts≤` 恒取 0 行，删之无损、反消歧义）；`ts` 降级为审计字段保留在 SELECT/返回（不删列）。
- 保持 `holding_period` 口径过滤（SL-AR-009 双口径禁混合加权）不变；保持只读 mode=ro。

### R-3 防回填断言
- 落库/改引擎时加机械断言：**`window_end ≤ ts`**（信息闭合不可能早于统计量被算出的时刻）。
- 加异常检测：`window_end` 不得为手填常量批量同值（防伪造早闭合记录）。
- 窗口截断重算的新行天然满足断言。

### R-4 单测
- **含「截面清单推导 window_end」的可复算测试**：给定截面清单 + H，断言推导出的 window_end 等于 §二.1 公式结果（**用例须覆盖末截面未来收益未回收的情形**——推导应回退到最后一个已闭合截面，而非取末截面）。
- 引擎过滤改造的单测：window_end ≤ as_of 取数正确、ts≤as_of 旧行为不再作为过滤、holding_period 过滤不回归。
- 单测隔离 slim 库（`FT_TEST_DB=data/fusiontrader_slim.db`），不写生产库。

## §三 硬边界

1. **不回填 ts**（AR-064 禁令维持，ts 一字不动）；
2. **不造数**（window_end 必须由截面清单+H 公式推导，禁止手填常量）；
3. **不改指标定义、不判 gate/admission/OOS/registry/资产**（归守门人/架构）；
4. **不改业务选股逻辑**（本单只改 ICIR 取数过滤 + 加列 + 断言，不动 engine 选股主流程）；
5. **配置不受影响**（`factor_weight.json` 维持 enabled=false，启用待用户最终拍板，非本单范围）；
6. **写库合规**（R-1 加列走六步+AR-063 新判据；单测隔离 slim）；
7. **不装包、不常驻、不起子代理**。

## §四 验收口径

1. `factor_validation_results` 有 `window_end` 列（六步留痕、fp_diff 仅目标表、unexpected=[]）；
2. `load_icir_from_validation` 过滤为 `window_end <= ?`、旧 `ts≤` 分支已删、`holding_period` 过滤不回归；
3. 断言 `window_end ≤ ts` 在位；window_end 手填常量批量同值异常检测在位；
4. 单测含截面清单推导 window_end 可复算用例（**覆盖末截面未闭合回退**）＋引擎过滤用例全过；
5. ts 列一字未动（AR-064 合规）。

## §五 提示词

📌 提示词不落本派单文件（PM-225 口径），由 PM 在会话正文以引用块给出。
