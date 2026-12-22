# 对账结论 · SL-DEV-056 · D-1 上游账务口径（040/144 gates 字符串冲突 / AR-093 落点）

> **单号**：SL-DEV-056（原误编 SL-DEV-034，见派单首屏 R7 更正）　**索引**：#5031（策略线回传登记）　**台账回合**：AR-100（派发）/ AR-103（单号更正）
> **承接角色**：PM　**任务性质**：只读对账（观察项处置）　**出具时间**：2026-12-22
> **基线**：HEAD `0382a74`（= gitea master）　**写库**：0 次　**R3**：未消耗　**gate**：未判

---

## §零 执行边界（先声明）

- 全程**只读**：仅 `sqlite3` `mode=ro` URI 查询 + `git`/`grep` 取证；**零写库、零改判据、零改代码、零消耗 R3**。
- 未判任何 gate、未改任何已发生记录；索引 #5031 状态列属策略线，**由守门人维护**，本单未改。
- 本文件属 SL-* 流转件 → **由守门人归线提交**（AGENTS §八：PM 不 `git add` SL-* 件）；PM 侧未 add / 未 commit。

---

## §一 对账对象与依据（三源）

| 源 | 文件/位置 | 在案口径 |
|---|---|---|
| S1（权威口径） | `交付-SL-AR-034-因子转正门槛口径裁定-架构.md` §5.1 + §六 D-5 | 040/144 h20 **仅初筛 passed；正式六门检验未跑，admission pending**；「不存在样本内否」，亦**从未准入** |
| S2（上游登记） | `复核报告-SL-QA-127-SL-DEV-036升格登记独立复核-测试质量.md` §四 D-1 | (a) id=1336/1337 `gates` 字符串与 S1 冲突；(b) AR-093「既有第 1 因子」registry 无落点 |
| S3（账务记录） | `台账` AR-093（配额核对）、AR-094（升格登记）、SL-333（gate 复裁）；`索引` #5025/#5026 | AR-093：正式准入 = 1（gtja191_171）…active = 1 < N=30 → PASS，**171 升 active 后 active=2**；SL-333/#5026：「有效因子 1→2」 |

---

## §二 D-1(a) 对账结论：`gates` 字符串**与裁定冲突，以 SL-AR-034 §5.1 为准**

### 2.1 库内实况（只读实测）

| id | factor | ts | passed | is_latest | `gates.note` |
|---|---|---|---|---|---|
| 1335 | gtja191_171 | 2026-11-24T11:21:38 | 1 | 1 | 「gate1 **h5** 六门全过 + Bonferroni m=454 显著 (SL-DEV-032/034, AR-009 裁决③绑 h5)」 |
| **1336** | **alpha101_040** | 2026-11-24T11:49:28 | 1 | 1 | 「gate1 **h20 六门全过** + Bonferroni 显著 (SL-DEV-034, AR-009 裁决②h20通道)」 |
| **1337** | **gtja191_144** | 2026-11-24T11:49:28 | 1 | 1 | 同上 |

- 全库 `gates LIKE '%六门全过%'` 命中 **仅 3 行**（1335/1336/1337），无第四处。
- 040/144 各 202 行；其**最新 ts 行**（2026-11-27T09:52:07）`gates` 为 **NULL** → 冲突字符串只存在于 11-24 这 2 行。

### 2.2 字符串来源已定位到具体代码行（关键）

`scripts/slde127_schema_backfill.py`：

- 第 36 行注释：`# gtja191_171 h5 六门全过；alpha101_040 / gtja191_144 h20 六门全过`
- 第 44 / 56 行：`"gates": {G1..G7 全 True}` —— **硬编码字面量**
- 第 48 / 60 行：`decay_note` 即上述 note 字符串 —— **硬编码字面量**
- `grep -rl '六门全过' --include=*.py scripts/ src/` → **唯一命中本文件**

**结论**：该表述**不是门禁计算产物，是补录脚本里的常量声明**。脚本自身注释为「C2 补录：仅 gate1 已过因子」，说明写库时把「gate1 初筛 passed」直接写成了「六门全过」——这正是 AR-064 裁决②「初筛≠六门全过」与 S1 §5.1 所纠正的口径混淆。

### 2.3 裁定

| 项 | 结论 |
|---|---|
| **口径以谁为准** | **S1 = SL-AR-034 §5.1 + AR-064 裁决②**。理由：① S1 时间晚于写库（12-19 裁定 vs 11-24 补录）；② S1 依据 gate 单「初筛通过 2 个……admission 仍 pending」与 AR-064「正式检验：待跑」两项一手产物；③ 1336/1337 的表述无计算链路支撑（硬编码）。 |
| **是否需更正** | **是**（账务表述级更正）。范围：1336/1337 的 `gates.note`、`decay_note`；`scripts/slde127_schema_backfill.py` 第 36/48/60 行字面量。 |
| **是否影响已结案结论** | **不影响**。171（1335）的「h5 六门全过」与 S1 一致，SL-DEV-032 admitted 结论不动；040/144 从未被计入 active（见 §三）。 |
| **写库** | **须另单**，且**不得由 PM 执行**。更正方式（UPDATE 历史审计行 / 新增更正行 + 旧行保留 / 只读标注）属架构口径裁定 + 数据工程执行，**建议取「新增更正行、历史行保留并标 superseded」**（保审计链，符合 `factor_validation_results` 历史表性质），由架构先出裁定再派单。 |
| **040/144 `passed=1` 语义** | 保留原值（初筛 passed 为真），但需在更正单中**同批注明「初筛级，非 admitted」**，避免下游以 `passed=1` 当准入。 |

---

## §三 D-1(b) 对账结论：库内**不存在**「既有第 1 因子」，`active=2` 系同因子双重计数

### 3.1 registry 载体辨析（两套概念，只有一套有数据）

| 载体 | 位置 | 实测 |
|---|---|---|
| `FactorRegistry`（代码类，`factor_meta` 表） | `src/factors/registry.py:27` → `data/factor_registry/factor_registry.sqlite` | **库文件与目录均不存在**（`ls data/factor_registry` → 无此目录）→ 该代码路径未被实际使用，**不是策略线账务载体** |
| `custom_factor_registry`（策略线实际登记表） | `data/fusiontrader.db` | **1 行**：`gtja191_171 / expr / ts=2026-12-19T02:35:36 / holding_period=h5`（AR-094 六步留痕：写前 0 行 → 写后 1 行，diff `unexpected=[]`） |

→ QA D-1(b) 所述「registry 写前 0 行、写后仅 171」指 `custom_factor_registry`，**事实成立**。

### 3.2 「既有第 1 因子」是否存在于库

- `factor_validation_results` 全库 `passed=1` 的因子集合 = **{alpha101_040, gtja191_144, gtja191_171}**（各仅 1 行，无第四者）。
- 按 S1 排除 040/144（初筛未准入）后 → **admitted 仅 gtja191_171 一个**。
- `custom_factor_registry` 亦仅 171 一行；`factor_meta` 载体无库。
- **结论**：库内**不存在**可指认的第二个 admitted/active 因子 → AR-093「既有第 1 因子」**无数据落点**（QA 判断成立）。

### 3.3 `active=2` 的口径矛盾与解释

AR-093 同一段落内两句互斥：

1. 「正式准入（passed=1 且正式六门 admitted）因子 = **1**（gtja191_171）」；
2. 「**active = 1** < N=30 → PASS，**171 升 active 后 active=2**」。

若 ① 成立（准入集合只有 171），则 171 升 active 后 active 仍 = **1**；得到 2 的唯一途径是**把 171 计两次**：一次作为 gate1 admitted（11-24），一次作为 registry 登记行（12-19）。AR-094 已证明 registry 写前 0 行、写后 1 行且只含 171 → **无第二个因子被写入**。

**裁定**：`active=2` 与「有效因子 1→2」是**同因子双重计数**，非隐藏第二因子。

| 项 | 正确口径 |
|---|---|
| admitted 因子数 | **1**（gtja191_171@h5） |
| registry 行数 | 0 → **1**（登记动作，不改变因子数） |
| 「有效因子 1→2」/「active=2」 | 应更正为「**有效因子 = 1（不变）；171@h5 完成 registry 登记**」 |
| 是否需写库 | **不需要**。这是文档/回合表述更正：台账与索引已发生记录按 R7 **只追加更正回合**，不重写历史（守门人侧执行）。 |

### 3.4 第三处口径陈旧（对账附带发现）

`factor_pool_scale` 最新行 `id=56, ts=2026-11-12T12:26:42, builtin_count=23, custom_count=0, total_count=23` —— **未随 12-19 registry 登记更新**（custom_count 应为 1）。该表由 `src/factors/pipeline.py:75` 写入，最后一次写为 11-12。

→ 因子池规模表与 `custom_factor_registry` 不同步，属账务一致性缺口（建议随 §四 O-2 同批处置）。

---

## §四 新发现观察项（**非** D-1 原文，供另单裁定；本单不修）

| # | 观察项 | 实测证据 | 定级建议 |
|---|---|---|---|
| **O-1** | `is_latest=1` 语义失效：1941 行中 **676 行** `is_latest=1`；**26 个因子存在多行 `is_latest=1`**；040/144 各 202 行且多行标 `is_latest=1`（如 1336/1338/1344/1347–1350/1383/1386…） | `SELECT COUNT(*) ... WHERE is_latest=1`=676；`GROUP BY factor HAVING COUNT(*)>1` → 26 组 | P1（任何「取最新一行」的消费方都会取到多行） |
| **O-2** | `src/selection/engine.py::_factor_library_status` 的 admitted 判据 = `COUNT(*) WHERE is_latest=1 AND passed=1` = **3**（含 040/144），与 S1「仅 171 准入」冲突 | 代码 `engine.py:69-72`；实测计数 3、因子名 `[gtja191_171, alpha101_040, gtja191_144]` | P1（**当前未生效**：同函数先判 `factor_pool_scale` 最新行 caveat 含 `not calibrated` → 提前 return `pending`；一旦 universe 装齐、caveat 更新，即会把 040/144 误判 admitted） |
| **O-3** | 1335/1336/1337 的 `gates` JSON 含 `G5_turnover: true`，与术语表「实测截面路径只判 5 项，**G5 未实现**」冲突 | 术语表「因子准入六硬门槛」行；三行 gates JSON | P2·待核（未查实测路径代码，故标「未查证·待核」，不据此断言） |
| **O-4** | 1335/1336/1337 的 `gates`/`decay_note` 均为 backfill 脚本硬编码常量，**不构成「六门已跑」的审计证据** | §二.2 代码行 | P2（审计链提示：不得以该三行 gates 反推门禁已执行） |

---

## §五 处置建议（分单归属，均待用户/守门人点名）

| # | 事项 | 承接 | 是否写库 |
|---|---|---|---|
| 1 | 1336/1337 `gates.note`/`decay_note` + 脚本字面量更正：先由架构裁定「历史行 UPDATE vs 新增更正行」，再由数据工程执行 | 架构裁定 → 数据工程执行 | **是（另单，须快照 `scripts/db_snapshot.py`）** |
| 2 | 「active=2 / 有效因子 1→2」更正为「有效因子=1；registry 0→1 登记动作」 | 守门人（策略线回合 R7 追加更正） | 否 |
| 3 | O-1 `is_latest` 语义治理 + O-2 引擎 admitted 判据改按 `custom_factor_registry` | 开发（系统线另单，含回归） | 否（代码） |
| 4 | O-3 G5 是否实现核查 | 架构（口径） | 否 |
| 5 | `factor_pool_scale` custom_count 同步（0→1） | 随第 1 单或独立小单 | 是 |

> **PM 立场**：本单只出结论与分单建议，不代裁策略线账务、不代改判据、不执行写库。

---

## §六 可复跑证据块（复跑即复现，证据闸门 DS-DEV-303）

```bash
cd /home/super/workbuddy/fusion-trade

# E1 冲突字符串定位（唯一 3 行）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute(\"SELECT id,factor,is_latest FROM factor_validation_results WHERE gates LIKE '%六门全过%' ORDER BY id\").fetchall())"
# 期望: [(1335,'gtja191_171',1),(1336,'alpha101_040',1),(1337,'gtja191_144',1)]

# E2 字符串来源（唯一脚本）
grep -rl '六门全过' --include=*.py scripts/ src/
# 期望: scripts/slde127_schema_backfill.py

# E3 admitted 集合（仅 3 因子 passed=1）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT factor,COUNT(*) FROM factor_validation_results WHERE passed=1 GROUP BY factor').fetchall())"
# 期望: [('alpha101_040',1),('gtja191_144',1),('gtja191_171',1)]

# E4 registry 实际载体（仅 171 一行）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT * FROM custom_factor_registry').fetchall())"
# 期望: [('gtja191_171', <expr>, '2026-12-19T02:35:36', 'h5')]

# E5 FactorRegistry 载体不存在
ls data/factor_registry
# 期望: No such file or directory

# E6 is_latest 失效（676 / 26 组）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1').fetchone()[0],
      c.execute('SELECT COUNT(*) FROM (SELECT factor FROM factor_validation_results WHERE is_latest=1 GROUP BY factor HAVING COUNT(*)>1)').fetchone()[0])"
# 期望: (676, 26)

# E7 引擎 admitted 判据计数 = 3（含 040/144）
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT COUNT(*) FROM factor_validation_results WHERE is_latest=1 AND passed=1').fetchone()[0])"
# 期望: 3

# E8 factor_pool_scale 最新行陈旧
python3 -I -c "
import sqlite3;c=sqlite3.connect('file:data/fusiontrader.db?mode=ro',uri=True)
print(c.execute('SELECT id,ts,builtin_count,custom_count,total_count FROM factor_pool_scale ORDER BY id DESC LIMIT 1').fetchone())"
# 期望: (56,'2026-11-12T12:26:42.379992',23,0,23)
```

---

## §七 后续

1. 守门人按本回件**追记台账**（AR 段新回合，引用本文件）+ 按 §五 第 2 项追加 R7 更正；
2. 索引 #5031 状态由守门人改（策略线行 PM 不改）；
3. 本文件由**守门人归线提交**（SL-* 件）；
4. §五 第 1/3/4/5 项如需推进，由用户点名后另派单（写库单须走 `scripts/db_snapshot.py`）。

---

*PM · 2026-12-22 · SL-DEV-056 对账结论 · 只读零写库 · 基线 `0382a74`*
