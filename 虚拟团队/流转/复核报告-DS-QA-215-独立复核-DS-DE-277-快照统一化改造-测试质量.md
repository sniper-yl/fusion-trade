# 复核报告 DS-QA-215 · DS-DE-277 写库前快照统一化改造（独立复核）

【复核报告】
产出会话：测试/质量（独立会话，首次）   ← 必填
复核对象：DS-DE-277（索引 #568）｜ 对应复核单：`orchestrator/v1/state/todo/R11_DS-DE-277.md` ｜ 本报告 mtime：2026-12-06T12:14
复核依据：`粗评-DS-DE-277-快照统一化改造-PM.md`（PM-1059）+ `交付-DS-DE-277-快照统一化改造-数据工程.md`（DE-287）+ `派单-DS-DE-277-快照统一化改造-数据工程.md`

---

## 一、功能与测试

| 项 | 结果 |
|---|---|
| 用例通过率 | N/A（快照 helper 改造，无 web 功能测试用例） |
| 全量测试 | helper 单测 `--selftest` **exit=0 全部通过**（QA 独立复跑，贴 §二.1）✅ |
| 功能缺陷 | 无 |

---

## 二、复核范围五条（QA 独立实测）

### 1 · helper 单测复跑（贴输出）

`python3 scripts/db_snapshot.py --selftest` → **exit=0，「✅ DS-DE-277 selftest 全部通过」**：

```
[db_snapshot] 快照生成 selftest_...1104.db (20,480 B) quick_check=ok | 同族现存 1 份
[db_snapshot] 快照生成 selftest_...1104_01.db  quick_check=ok | 同族现存 2 份
[db_snapshot] 轮转删除 selftest_...1104.db（保留最新 2 份）
[db_snapshot] 快照生成 selftest_...1104_02.db  quick_check=ok | 同族现存 2 份
[db_snapshot] 轮转删除 selftest_...1104_01.db（保留最新 2 份）
[db_snapshot] 快照生成 selftest_...1104_03.db  quick_check=ok | 同族现存 2 份
  最终同族快照数=2（应 ≤2，R1 ✅ 轮转生效）
  quick_check 最新份: [('ok',)] → ok ✅
[db_snapshot] 恢复完成 ... → live.db（backup API 反向）
  restore 后活库行数=1000（应=1000）
  ✅ DS-DE-277 selftest 全部通过
```

三功能（backup API 快照 / keep=2 轮转 / PRAGMA quick_check）+ restore 全过 ✅；selftest 落 `tempfile`（/tmp），QA 复跑零污染生产库 ✅

### 2 · 连续生成反例（轮转实证）

- QA 复跑 selftest：连续生成 **keep+2=4 份** → `family_sizes = [1,2,2,2]`，最终 **=2 ≤ keep=2**，第 2/3/4 份触发轮转删除最旧 ✅
- 交付 `evidence_5_rotation_ls.txt` 4 轮干跑对照（AFTER#1=1 / #2=2 / #3=2 / #4=2，日志显式「轮转删除最旧」）与 QA 复跑一致 ✅

### 3 · 存量调用点

| 项 | QA 实测 | 结论 |
|---|---|---|
| `grep -rn 'shutil\.copy2' scripts/ \| grep '.db'` | **调用=0**（唯一命中系 `db_snapshot.py:25` docstring 禁令声明文字，非调用） | ✅ |
| DB 相关 copy2（fusiontrader/store_sys/minute 关键词） | helper 外 **0 命中** | ✅ |
| dsde155 调用点 | `daily_update.py` 3 处 + `dimension_update.py` 2 处全走 `db_snapshot.snapshot/replica`（import `from scripts import db_snapshot` 白名单形式） | ✅ |

### 4 · 干跑实证

- dsde155 输出目录 `data/dsde155/` 现存 `backup*.db` = **1 份 ≤ keep=2**（与粗评实测一致，轮转在真实目录生效）✅
- 取证 `data/dsde277/evidence_5_rotation_ls.txt` 4 轮入库前后 ls 对照 + 轮转删除日志在案 ✅

### 5 · 白名单外 diff 核验

| 项 | QA 实测 | 结论 |
|---|---|---|
| scripts/ 改动 | `44 files changed, 142 insertions(+), 132 deletions(-)`——**与交付件声明逐字一致** | ✅ |
| 白名单外 tracked 改动 | `web/server.py` + `api.ts` + `BacktestView.tsx` + `StockDetailDrawer.tsx`——**系 DS-DEV-067/068 在途开发改动，非 277**（277 白名单=scripts/，交付 §九 声明 web/ 零碰，git 实证 277 无 web 改动） | ✅ |
| src/ data/ 改动 | `src/` 零改动；`data/` 仅新增 `data/dsde277/` 取证（未跟踪） | ✅ |
| 数据内容/口径 | 零改动（交付 §七 四库 md5 与 DS-DE-275 基线 SAME 自证；R3 反例 index_benchmark 行数/日期/level_tag 全等） | ✅ |

---

## 三、红线与约束（独立复核）

### 红线逐条

| 红线 | 判定 | 依据 |
|---|---|---|
| R1（禁造数） | ✅ 通过 | 零写库（四库 md5 SAME 自证）；R3 快照签名与源库全等 `identical=true`；无填充/插值 |
| R2（滑点显式） | N/A | 不涉及回测配置 |
| R3（策略线跳步） | N/A | 系统线数据工程单 |
| R4（指标单管线） | ✅ 通过 | `src/` 零改动，indicators/ 未触碰 |
| R5（口径对齐） | N/A | 单管线盘后阶段 |
| R6（预注册/试验次数） | N/A | 非因子/策略检验 |
| R7（未提交=未交付） | ✅ 通过 | 44 文件改动在工作区（结案批提交，PM 按 §九 未自行 commit 已声明） |
| R8（计划字段） | N/A | 不涉及交易日志 |
| R9（IS 分解） | N/A | 不涉及 IS 分析 |
| R10（模拟盘） | N/A | 不涉及模拟盘 |
| R11（复核报告独立产出） | ✅ 通过 | 本报告由测试/质量独立会话产出 |
| R11.1（索引批量更新） | N/A | 结案时 PM 执行 |
| R12（策略线编号） | ✅ 通过 | 系统线 DS-DE-277，编号正确 |

**红线触碰：0 条**

### 约束逐条

| 约束 | 判定 | 依据 |
|---|---|---|
| C1（技术栈固定） | ✅ 符合 | Python + sqlite3 标准库 backup API，无新中间件 |
| C2（存储口径统一） | ✅ 符合 | 仍 SQLite 单库，快照方式统一为官方 backup API |
| C3（指标层独立） | N/A | 不涉及 indicators/ |
| C4（可见性分层） | N/A | 后台数据层 |
| C5（IS 早于实盘） | N/A | 不涉及 |
| C6（策略演进上限） | N/A | 不涉及 |
| C7（批次/口径标签） | ✅ 符合 | 调用点注释标 `[DS-DE-277]` |
| C8（规范外依赖） | ✅ 符合 | 无新依赖（sqlite3 标准库） |

**约束违反：0 条**

### 数据抽查 / 指标抽查 / 口径校验抽查

- 数据抽查：R3 快照签名 [行数, MAX 日期, level_tag] 与源全等，`level_tag` 单一 validation 无第三套口径 ✅
- 指标抽查：N/A（本单不涉 indicators/）
- 口径校验抽查：N/A（本单为快照机制改造，无盘后重算对拍）

---

## 四、QA 自行取证

`data/dsqa215/evidence_277.json`（非零字节，不入 git）：
- selftest exit=0 + 全部通过 / 最终同族=2 / copy2 db 调用=0 / dsde155 调用点 5 处 / 轮转取证摘录 / dsde155 目录快照 1 份 / scripts 44 文件统计 / 白名单外 tracked（067/068 在途，非 277）

---

## 五、结论

**放行（PASS）**

- helper 单测复跑 exit=0 全过（backup API / keep=2 轮转 / quick_check / restore 四功能）✅
- 连续生成 keep+2=4 份 → 始终 ≤ keep=2，轮转删除最旧 ✅
- 存量调用点：`.db` copy2 调用=0（唯一命中为 helper 禁令 docstring）；dsde155 全走白名单 helper ✅
- 干跑实证：dsde155 目录快照 1 份 ≤ keep=2 + 4 轮 ls 对照取证在案 ✅
- 白名单：scripts/ 44 文件与交付逐字一致；web/src/data 零 277 改动 ✅
- **红线 0 触碰，约束 0 违反**

**CAVEAT（0 条）**：无

---

*测试/质量（独立会话） · 2026-12-06 · QA-215 · DS-QA-215 · DS-DE-277 · **PASS · 红线 0 · 约束 0 · CAVEAT 0***
