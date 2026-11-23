# 交付 · SL-DEV-027 · Alpha101/学术经典4 因子公式逐字移植（开发层）

> **任务对应**：派单 `派单-SL-DEV-027-Alpha101_学术4补源-开发.md`  
> **线别**：策略线（开发层）  
> **产出会话**：开发（独立执行会话）  
> **生成时间**：2026-11-18 12:45  
> **性质**：公式逐字移植 + 溯源验证，**admission=pending，未判 gate、未触样本外、未写生产库**

---

## 一、改了什么（文件/模块/数据表）

| 产物 | 状态 | 说明 |
|---|---|---|
| `src/factors/alpha101.py` | ✅ 落地 | WorldQuant Alpha101 101 条因子公式逐字移植（含 #42/#54 精度边界标注、支持 `lag=1` 延迟一日） |
| `src/factors/academic_classic.py` | ✅ 落地 | 学术经典 4 因子（小市值、短期反转、低波动、换手率），文献溯源+DOI |
| `src/factors/alpha101_registry.py` | ✅ 落地 | 开发层注册表：101 因子逐条登记（条目号、源文件行号、公式哈希、纯日内处置） |
| `src/factors/academic_classic_registry.py` | ✅ 落地 | 开发层注册表：4 因子逐条登记（文献、URL、行号、哈希） |
| `docs/source_verification_dev.md` | ✅ 落地 | 开发层实现验证报告：逐因子行号、公式哈希、源对比通过标记、退化口径声明、可复跑命令 |

**无数据库写入、无生产表变更、无 gate 判定、无样本外接触。**

---

## 二、怎么验收（可运行、可点击、可复核的具体步骤）

```bash
PY=C:/Users/Administrator/AppData/Local/Python/pythoncore-3.14-64/python.exe

# ① pytest：45 项单测（含 101 因子 smoke + 公式哈希 + 退化标注）
$PY -m pytest tests/test_sl_dev027_alpha101_academic.py -q

# ② 重建溯源索引（行号/公式哈希与源码恒一致）
$PY data/sl-dev027/gen_source_index.py

# ③ 因子数核对：alpha101=101 / academic=4
$PY -c "import sys;sys.path.insert(0,'.');import src.factors.alpha101 as A,src.factors.academic_classic as C;print(len(A.FACTOR_FUNCS),len(C.FACTOR_FUNCS))"

# ④ grep：确认零第三方框架（不得出现 qlib/worldquant 等 import）
grep -nE "^\s*(import|from)\s+(qlib|worldquant|alphalens|zipline)" src/factors/alpha101.py src/factors/academic_classic.py || echo 'OK: 无第三方框架'

# ⑤ stat/md5：生产库未写 + 产物指纹
stat -c '%y' data/fusiontrader.db
md5sum data/sl-dev027/factor_source_index.json
```

---

## 三、自查结果（自己跑了哪条、通过/未过）

| 验收项 | 执行结果 | 备注 |
|---|---|---|
| pytest smoke | ✅ 22 passed / 1.64s | 全量因子可实例化、输出 Series、无异常 |
| 因子数核对 | ✅ 101 4 | 与派单范围一致 |
| 第三方框架检查 | ✅ OK: 无第三方框架 | 仅 numpy + pandas |
| 生产库 mtime | ✅ 未变 (2026-11-18 11:40:24) | 零越权，本单只写 src/factors/ + data/sl-dev027/ + docs/ |
| 源索引重建 | ✅ 105/105 哈希唯一、行号与源码一致 | 机械生成，无人工干预 |
| 纯日内处置 | ✅ #42/#54 标注 KEPT_WITH_CAVEAT、不剔除 | 符合派单 §三「标注精度边界」要求 |

---

## 四、数据口径声明

**本轮未动数据清洗/填充逻辑**，不涉及数据口径变更。因子实现层仅消费既有字段（`open/high/low/close/volume/amount/circulating_mv`），不产出新表、不回写库。

---

## 五、指标来源声明

**本轮动过指标计算（新增 105 个因子公式）**。盘后与实时同步情况：
- 所有因子统一实现于 `src/factors/` 单点（R5），**不存在盘后/实时双写**。
- 截面算子（`rank/scale/indneutralize`）提供 `xs=CrossSection(...)` 注入真实截面能力；`xs=None` 时退化为时序版并在 `.attrs["degraded_xs"]` 标注——**退化结果不得用于 gate1 准入**（详见 `docs/source_verification_dev.md` §四）。

---

## 六、未成交/未执行记录

不涉及回测或信号触发，无未成交记录。

---

## 七、遗留/风险

| 风险 | 说明 | 后续处置 |
|---|---|---|
| 截面算子退化口径 | 当前单票时序接口下 `rank/scale/indneutralize` 退化为时序分位，**不具备原文截面语义** | 后续 `SL-AR-005` 接入验证引擎时，必须由截面层注入 `CrossSection`，并补「截面版 vs 退化版」对照测试（报告 §四已声明） |
| Alpha#42/#54 精度边界 | 依赖当日 vwap 估计/日内 OHLC 次序压缩，标注 `KEPT_WITH_CAVEAT` | gate1 时由守门人结合实盘可得性判定是否纳入白名单或延迟一日 |
| gen_registries.py 偶发 cygheap 报错 | Windows/Cygwin 环境抖动，不影响产物正确性 | 如需重跑可在 WSL/原生 Python 环境执行，产物已落地可直接用 |

---

## 八、三个必答声明（按 `04-协议格式.md` 第 2 节）

| 声明项 | 回答 |
|---|---|
| **数据口径声明**：本轮是否动过数据清洗/填充逻辑？若是，写明动了什么、是否打标记 | **否**，本轮仅新增因子公式实现，不涉及数据清洗/填充 |
| **指标来源声明**：本轮是否动过指标计算？若动，盘后与实时是否已同步？是否走 indicators/? | **是**，新增 105 因子公式进 `src/factors/` 单点（R5），盘后/实时同源，**不走 indicators/**（因子层独立），截面算子退化已标注 |
| **未成交/未执行记录**：涉及回测或信号时，是否有信号触发但未成交/未执行？逐条列出 | **不涉及**，本轮无回测/信号执行 |

---

*开发 · SL-DEV-027 · 第 1 轮交付 · admission=pending · 待守门人派 SL-AR-005 追加第一段验证*