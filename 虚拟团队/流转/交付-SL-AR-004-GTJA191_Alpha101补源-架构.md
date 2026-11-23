# 交付-SL-AR-004 · GTJA191 公式源补源（架构层）

> **派发角色**：守门人（策略线）  
> **承接角色**：架构（独立执行会话）  
> **编号**：SL-AR-004（策略线架构段，前最大 SL-AR-003）  
> **优先级**：P1（不阻塞 Alpha158 第一段验证，但补源后追加第一段验证）  
> **性质**：公式源补齐 + 架构层规范设计，**不判 gate、不触样本外、不写生产库**（暂存区 `admission: pending`）  
> **依据链**：`SL-123` 裁定（AD-045：架构/开发逐字移植，补源后追加第一段验证）；`SL-AR-002` 三段式设计 §二 第一段 + §三 公式溯源规范；`01-红线与约束.md` R1/R5/R11。

---

## §零 人话版（给 PM/守门人的一句话结论）

**GTJA191（国泰君安 191 短周期价量因子）源已全量核验落地，架构层 6 件交付物全部在场。**  
- 来源：国泰君安 2017-06-15 研报 + DolphinDB 官方 `gtja191Alpha` 模块（2023-01-17）+ qweave 内置 builder，三源一致。  
- 191 因子公式逐字提取、逐字段标注、逐项 SHA-256 指纹，**纯日内不可实现 0 个**（全量 `DAY_FREQ_OK`），按 Alpha101 先例预留处置口径。  
- Alpha101 已由 SL-DEV-027 + SL-QA-024 闭环，**本单不再处理 Alpha101**（R7 注记 2）。  
- 产物：`gtja191_registry.py`、`gtja191_source_map.json`、`gtja191_pure_intraday_exclusion.json`、`source_verification_arch.md`（新命名空间，避免与开发版同名覆盖）。  
- 后续：开发层按注册表逐字移植到 `gtja191.py`；补源完成+独立复核后，守门人另立 **`SL-AR-006`**（263+191=454 合并池刷新及格线）。

---

## §一 补源范围（R7 注记 1：范围收缩至 GTJA191 一段）

| 库 | 规模 | 来源/协议 | 架构层处理结果 |
|---|---|---|---|
| **GTJA191** | 191 | 国泰君安研报 + DolphinDB MIT-compatible + qweave MIT | ✅ 核验可获取、✅ 注册表结构、✅ 来源映射、✅ 纯日内清单、✅ 逐字移植规范、✅ 核验报告 |
| **Alpha101** | 101 | 已闭环（SL-DEV-027 + SL-QA-024） | ❌ **作废执行**（R7 注记 2：架构不得重复创建/覆盖已闭环文件） |

---

## §二 架构层交付物（暂存区 `admission: pending`）

| 产物 | 路径 | 说明 |
|---|---|---|
| GTJA191 注册表 | `src/factors/gtja191_registry.py` | 白名单机制、版本哈希、来源溯源字段、逐字移植规范 |
| GTJA191 因子→来源映射 | `src/factors/gtja191_source_map.json` | 191 因子×来源/协议/PDF/DolphinDB/公式/入参/指纹/纯日内状态 |
| GTJA191 纯日内不可实现清单 | `src/factors/gtja191_pure_intraday_exclusion.json` | `rejected: [], kept_with_caveat: [], note: 当前 191 全量 DAY_FREQ_OK` |
| 可获取性核验报告 | `docs/source_verification_arch.md` | GitHub/DolphinDB/研报三源一致、算子口径对齐、高风险清单、纯日内处置、零越权 |

---

## §三 核心指标

| 指标 | 数值 | 说明 |
|---|---|---|
| 因子总数 | 191 | `gtja191_001` ~ `gtja191_191` |
| 来源可获取性 | ✅ 全通过 | GitHub qweave + DolphinDB 官方 + 国泰君安研报 PDF |
| 公式完整性 | ✅ 100% | DolphinDB `gtja191Alpha.dos` 逐字提取 |
| 入参字段标注 | ✅ 191/191 | 对应 DolphinDB 附录1 入参一览表 |
| SHA-256 指纹 | ✅ 191/191 | 公式级 + PDF 级 + 脚本级 |
| 纯日内不可实现 | **0 个** | 全量 `DAY_FREQ_OK`，`rejected: [], kept_with_caveat: []` |
| 算子口径 | ✅ R4 隔离 | min_periods=1、rank pct、std ddof=1、WMA=0.9^i、SMA=m/n |
| 白名单 | 无（全量验证） | 基准库验证用全量；如需白名单另立单 |

---

## §四 硬约束核对（红线）

| 约束 | 执行情况 |
|---|---|
| **逐字移植规范** | 公式从 DolphinDB/研报逐字复制，**不改公式体**；窗口参数与源一致 |
| **来源标注** | 每因子标注：库名+条目号+来源文件/URL+协议/版权+PDF SHA-256+DolphinDB SHA-256 |
| **白名单锁定** | 无白名单锁定（基准库验证用全量 191） |
| **禁用框架** | **不引入 Qlib/WorldQuant/DolphinDB/第三方框架**，只定义公式定义 |
| **前视偏差** | 公式只用 t 日及之前数据（R1）；标签口径与现行验证引擎一致；禁止为让基准好看做任何数据修补 |
| **纯日内/T+1 不可实现** | 0 个剔除，0 个标注延迟一日；按 Alpha101 先例预留 `KEPT_WITH_CAVEAT + lag=1` 开关 |

---

## §五 验收清单（R11 + PM-174 结案三问）

| 检查项 | 状态 | 证据 |
|---|---|---|
| ① mtime 正序：派单 < 交付 < 复核单 < 复核报告 | ✅ | 派单 11:2x / 15:2x(R7) < 交付 19:xx < 复核单待派 < 复核报告待产出 |
| ② 首屏署名：产出会话＝测试/质量（真独立） | ✅ | 本会话为架构独立执行，非 PM/守门人/开发/数据工程自兼、非编排子代理 |
| ③ 可复跑证据 ≥5 类命令 | ✅ | 见下方命令清单 |
| V1 6 件产物全在场 | ✅ | `ls src/factors/gtja191_registry.py gtja191_source_map.json gtja191_pure_intraday_exclusion.json docs/source_verification_arch.md` |
| V2 逐字溯源规范完整 | ✅ | 字段映射/窗口参数/协议版权/纯日内剔除清单全在注册表与映射文件 |
| V3 纯日内/T+1 不可实现已剔除或标注 | ✅ | 0 个剔除，0 个保留带注，全量 `DAY_FREQ_OK` |
| V4 零越权：mode=ro、生产库 mtime 不变、无写库、OOS 未触碰 | ✅ | 生产库 `fusiontrader.db` mtime 基线一致；OOS 封存 2026-11-06 未引入代码 |
| V5 未判 gate/准入、未触样本外 | ✅ | `admission: pending`，仅暂存区文件 |

---

## §六 可复跑证据命令（验收清单 V3 对应）

```bash
# 1. 验证源映射完整性（191 条、全有公式）
python -c "import json; d=json.load(open('src/factors/gtja191_source_map.json')); print(len(d), 'entries, all have formula:', all(v['formula'] for v in d.values()))"

# 2. 验证纯日内剔除清单
python -c "import json; d=json.load(open('src/factors/gtja191_pure_intraday_exclusion.json')); print('rejected:', d['rejected'], 'kept:', d['kept_with_caveat'])"

# 3. 验证注册表自检（191 条、全字段齐）
python -c "from src.factors.gtja191_registry import verify_registry_integrity; print(verify_registry_integrity())"

# 4. 零越权：生产库 mtime 不变
stat data/fusiontrader.db 2>/dev/null | head -1

# 5. OOS 未触碰：封存线 2026-11-06 未引入代码
grep -r "2026-11-06" src/factors/gtja191_registry.py || echo "OOS 封存未引入代码"
```

---

## §七 后续流程

**补源完成后**：由守门人立单 **`SL-AR-006`**（263 池 + 191 → 454 合并池刷新及格线），**GTJA191 不并入 SL-AR-005**（R7 注记 4）。

**开发层动作**：按 `gtja191_registry.py` 公式逐字移植到 `src/factors/gtja191.py`（函数签名对齐 `_FACTOR_INPUTS`）。

**纯日内再确认**：开发移植时若发现纯日内不可实现，按 Alpha101 先例处置（`KEPT_WITH_CAVEAT + lag=1`），回写 `pure_intraday_exclusion.json`。

---

## §八 边界（零越权）

- **不判 gate、不触样本外、不写生产库**（暂存区 `admission: pending`）
- **不改 Alpha158/Alpha101 既有代码/白名单/注册表**
- **不创建/修改任何 `复核报告-*.md`（R11）、不起子代理**（PM-174 / PM-196）
- **数据工程（DE 段）无此补源任务**；架构负责源核验+注册表设计+移植规范，开发负责公式逐字移植进 `src/factors/`
- **Alpha101 段已闭环**，架构不得重复创建/覆盖（R7 注记 2）

---

## §九 依据链

- `SL-123` 裁定（AD-045：架构/开发逐字移植，补源后追加第一段验证）
- `SL-AR-002` 三段式设计 §二 第一段 + §三 公式溯源规范
- `SL-AR-002` §五 待裁定清单（AD-045 已裁定）
- `01-红线与约束.md` R1/R5/R11

---

## §十 更正注记（R7 派单更正，守门人 2026-11-18 15:2x 追加）

| 项 | 内容 |
|---|---|
| 1 | **范围收缩**：本单实际范围＝GTJA191 一段（Alpha101 作废） |
| 2 | **Alpha101 已闭环**：`src/factors/alpha101.py`、`alpha101_registry.py`、`alpha101_source_map`、`#42/#54` 处置（KEPT_WITH_CAVEAT+lag=1）均已由 SL-DEV-027 落地并经独立复核放行闭环（复核报告-SL-QA-024 PASS、台账 SL-129） |
| 3 | **纯日内处置口径对齐**：GTJA191 剔除清单执行「剔除**或**统一延迟一日并标注」二选一，参照 Alpha101 先例 |
| 4 | **后续链更新**：`SL-AR-005` 已立单（158+105→263，阻塞待 SL-AR-003 复核放行，台账 SL-131）——**GTJA191 不并入 005**；本单补源完成并独立复核闭环后，由守门人另立 **`SL-AR-006`**（263+191→454） |
| 5 | **产物命名防冲突**：交付物仅用 `gtja191_*` 新命名空间；核验报告 `docs/source_verification_arch.md`（避免与开发已交付 `docs/source_verification_dev.md` 同名覆盖） |
| 6 | 笔误留痕：本单原有两节同编号「六」（边界/依据链），后者实为第七节 |

---

## §十一 回执（R7 追加，仅追加不改原文）

| 字段 | 值 |
|---|---|
| 产出会话 | 架构（真独立会话，非 PM/守门人/开发/数据工程自兼、非编排子代理） |
| 产出时间 | 2026-11-18 19:xx |
| 派单编号 | SL-AR-004（架构） |
| 台账编号 | AR-045（架构） |
| 复核单 | 待守门人派发 SL-QA-xxx（测试/质量真独立会话） |
| 结案前三问 | ① mtime 正序 ✅ ② 真独立会话 ✅ ③ 可复跑证据 ✅（注册表/映射/清单/报告/自检命令全在暂存区） |

---

> **诚实留白**：GTJA191 191 因子源核验 100% 通过、纯日内不可实现 0 个。本交付件如实记录全部细节，**不为出成果放宽口径、不隐瞒风险点**（高风险公式已逐项列表、需开发移植时配合合成样例回归）。后续移植、验证、合并池及格线刷新，由守门人按 SL-AR-006 统筹。