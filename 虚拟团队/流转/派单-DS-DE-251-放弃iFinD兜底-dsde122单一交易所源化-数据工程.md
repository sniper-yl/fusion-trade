# 派单：DS-DE-251 · 放弃 iFinD 兜底：dsde122 单一交易所源化

> **单号**：DS-DE-251　**索引**：#526　**台账回合**：PM-869
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（依赖退役 · 去 iFinD 化 · 最小改动）**
> **立单时间**：2026-12-02 10:2x　**优先级**：P1

---

## §零 前置状态核实确认

- [x] 白名单不命中；`pre_dispatch_check.sh DS-DE-251` **EXIT=0**
- [x] `^## 回合 PM-869` = 0；`^## 回合 DE-255` = 0；`DS-DE-251` 台账/索引 0；#526 空闲
- [x] 实测：`config/ifind_connector.json` **不存在**（iFinD 从未实际可用）；`dsde122` 12-01 17:40 以 `exchange_official_gbjg` **实跑成功**
- [x] 用户裁定（2026-12-02）：**放弃 iFinD、不再使用；确需备用源时另行选型**

## §一 任务目标

把“交易所官方 + iFinD 兜底”的双源结构收口为**单一交易所官方源**：

1. 移除 `dsde122_monthly_spotcheck.py` 的 `--source ifind` 分支与 iFinD 配置/常量；
2. `--source ifind` 明确拒绝（非 0 退出），**不得静默回退**；
3. 删除已无用的 iFinD 凭证导出脚本；
4. 交易所源失败时**大声失败**，不切任何源；
5. 本单**不选新备用源**：仅当交易所源连续 2 次月度失败，由 PM 升级用户裁定备用源选型。

**依据**：用户 2026-12-02 裁定；AR-065 v2 的“iFinD 保留兜底”条款、AR-074 的“iFinD 阶段二抽样”条款**自此废止**（PM-869 已追加废止注记）。

## §二 范围（做什么 / 不做什么）

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | `scripts/dsde122_monthly_spotcheck.py`：删除 `CFG_IFIND`、`SOURCE_TAG_IFIND`、`IFIND_MARKET`、iFinD 取数函数与分支；`--source` 仅接受 `exchange`（默认）；传入 `ifind` → 明确报错 `iFinD 已废止（用户 2026-12-02 裁定）` 并 **exit≠0** |
| **R-2** | `config/dsde122/exchange_source.json`：`_note` 删除“iFinD 兜底配置保持不动”，改为“唯一源＝交易所官方；iFinD 已废止” |
| **R-3** | 删除 `scripts/dsde122_export_ifind_creds.py`（凭证导出器，已无用途）；全仓 `grep export_ifind` 除历史台账/交付件外应为 0 |
| **R-4** | 回归：默认源实跑（`--ignore-trading-day` 或交易日窗口）12/12 成功、`source_tag=exchange_official_gbjg`；阈值/样本/单元零改动 |
| **R-5** | 反例 C1~C4，附命令+输出 |

### ❌ 不做

- ❌ 不改交易所源实现、阈值 0.1%、样本规则、调度
- ❌ 不新增/不选型任何备用源（仅登记触发条件）
- ❌ 不改 `dsde119`（DS-DE-248 已交、R11 在办）、不改 unit/timer
- ❌ 不清理**策略线**历史脚本 `slde118_independent_verify.py` 与 `dsde120_annotate.py` 中的 iFinD 历史注释（归守门人；本单仅登记）
- ❌ 不改写历史台账/交付件/复核报告（R7 只增不改）
- ❌ 不写库、不 sudo、不安装、禁 `git add/commit/push`

## §三 验收（逐条附命令+输出）

| # | 验收项 | 判据 |
|---|---|---|
| **E1** | 代码去 iFinD | `grep -n 'ifind\|IFIND' scripts/dsde122_monthly_spotcheck.py` = **0**；`config/dsde122/exchange_source.json` `grep -i ifind` = 0 |
| **E2** | 明确拒绝 | `--source ifind` → **exit≠0**，输出含“iFinD 已废止”，无网络请求 |
| **E3** | 单一源正常 | 默认/`--source exchange` 实跑 12/12，`source_tag=exchange_official_gbjg` |
| **E4** | 口径零改动 | `git diff` 证明 `FLAG_THRESH=0.001`、样本规则、交易所端点/字段未变 |
| **E5** | 导出器退役 | `scripts/dsde122_export_ifind_creds.py` 已删除；`grep -rn export_ifind`（排除历史流转文档/台账）= 0 |
| **E6** | 三必答 | 数据口径 / 指标来源 / 未执行的处理 |
| **E7** | 边界 | diff 仅 R-1~R-3 文件 + 交付件/台账；零写库、零 sudo、零 timer 变更 |

**反例 ≥4 条**：

| # | 反例 | 期望 |
|---|---|---|
| **C1** | `--source ifind` | exit≠0、明确废止提示、**不发起任何请求** |
| **C2** | 临时移走 `exchange_source.json` | **exit≠0 大声失败**，不得静默成功、不得回退 |
| **C3** | monkeypatch 交易所端点返回错误 | exit≠0，逐票 reason 记录，**无备用源切换** |
| **C4** | `git grep -i ifind -- scripts/dsde122* config/dsde122` | 仅允许交付件/文档中的“已废止”说明，运行代码 0 命中 |

## §四 约束

- ✅ 口径变更仅“去掉兜底源”，**不改变**交易所源的取数、单位换算、比对阈值
- ✅ 失败语义：交易所源不可用＝本轮失败（有告警），**不允许静默降级**
- ✅ 取证落 `data/dsde251/`（不入 git）
- ❌ 不写复核报告、不判 gate

## §五 交付物 + 执行提示词

### 交付物

1. 交付件：`虚拟团队/流转/交付-DS-DE-251-放弃iFinD兜底-dsde122单一交易所源化-数据工程.md`
2. 取证：`data/dsde251/`（grep、diff、实跑、C1~C4；不入 git）
3. 台账：**DE 段自取号 `DE-255`**，落盘前 `grep -c '^## 回合 DE-255'` 自证 = 0

### 执行提示词

```
① 身份：FusionTrader 虚拟团队 · 数据工程
② 任务：执行 DS-DE-251 —— 放弃 iFinD 兜底，dsde122 单一交易所源化
③ 性质：新派单（依赖退役 · 最小改动）
④ 口径：执行范围以《派单-DS-DE-251-放弃iFinD兜底-dsde122单一交易所源化-数据工程.md》§一、§五 为限，超出即停手报 PM。用户 2026-12-02 裁定：iFinD 即日起废止、不再使用。仅改 scripts/dsde122_monthly_spotcheck.py（删 ifind 分支/常量/函数，--source ifind 明确拒绝 exit≠0）、config/dsde122/exchange_source.json（_note 去兜底表述），删除 scripts/dsde122_export_ifind_creds.py；交易所源/阈值/样本/调度零改动；不选新备用源；不碰策略线 slde118/dsde120 历史注释；不写库、不 sudo、不 git add。自造 C1~C4 反例并附命令+输出。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-251-放弃iFinD兜底-dsde122单一交易所源化-数据工程.md；取证 data/dsde251/（不入 git）；台账取 DE-255（落盘前 grep 自证 = 0）。
```

## §六 后续流程

交付 → PM 粗评（E1~E7 + C1~C4）→ **必派 R11**（R11 需验证 `--source ifind` 被拒、无静默回退）→ 结案（预取 **PM-870**）。

## §七 依据

- 用户裁定：2026-12-02「放弃 iFinD，不再使用；如确实需要，寻找备用源」
- `架构判定-DS-AR-065-…-架构.md`（iFinD 兜底条款，已追加废止注记）
- `裁定-DS-AR-069-iFinD阶段二换源可行性裁定-架构.md`（阶段二抽样，已追加废止注记）
- `config/ifind_connector.json` 实测不存在；`dsde122` 12-01 17:40 `exchange_official_gbjg` 实跑成功

## §八 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 本线当前最大号 | PM-868（本回合用 **PM-869**） |
| 预取结案编号 | **PM-870** |
| 结案判据 | E1~E7 全过 + C1~C4 不反向触发 + R11 PASS |
| 边界 | `data/` 不入 git；策略线历史脚本不动；不新增备用源 |

---

## 续令①（PM-871）· 追加 R-6：清理 `dsde120_annotate.py` 的 iFinD 引用

> **背景更正**：PM-869 曾把 `dsde120_annotate.py` 与 `slde118_independent_verify.py` 一并归入守门人，**归口有误**。按台账 L63302，`DS-DE-120` 是**系统线**（数据工程），本单追加清理；`SL-DE-118` 才归守门人。

| # | 内容 |
|---|---|
| **R-6** | `scripts/dsde120_annotate.py`：清理 docstring/常量/注释中的 iFinD 参考（`dual_source` 说明、`DS_PROC` 文案等），明确“iFinD 已于 2026-12-02 废止，不再作为第二源”；**不得改动** `data/底座-数据资产台账.json` 等已落盘数据、不得重跑标注、不得改写历史台账；若脚本已无任何调用方，按“历史一次性脚本”处理（删除或在文件头标注 OBSOLETE），处置方式在交付件写明理由 |
| 反例 | C5：`grep -rn 'iFinD\|ifind' scripts/dsde120_annotate.py` = 0；C6：`git status data/` 无新增/修改；C7：不触碰 `slde118*`（策略线）与 `dsde122*` |
| 取证 | `data/dsde251/` 追加 d60 的 grep/diff；台账仍用 **DE-255**（同一回合追加） |

**执行提示词（追加段）**：在原 DS-DE-251 提示词基础上增加一条——“同时清理 scripts/dsde120_annotate.py 中 iFinD 引用（R-6），只改代码/注释，禁改已落盘台账 JSON、禁重跑标注、不碰 slde118 与 dsde122；反例 C5~C7”。

---

## 续令②（PM-878）· 补做：R-6 实际未执行 + 追加系统线残留

> **粗评结论：条件不通过（漏项）**。E1~E7、C1~C4 的代码部分成立；但 **R-6（dsde120_annotate.py）未执行**，交付 §五 还把它误写成“策略线”。
> **归口依据**：PM-871 已更正——`DS-DE-120` 属**系统线**（台账 L63302）；`slde118*` 才是守门人。

| # | 漏项/残留 | 补做要求 |
|---|---|---|
| **R-7** | `scripts/dsde120_annotate.py` 仍含 iFinD（L7/L11/L36/L40/L41 等） | 清理 docstring/常量/注释中的 iFinD 参考，明确“iFinD 已于 2026-12-02 废止，不再作为第二源”；**不得**改 `data/底座-数据资产台账.json` 等已落盘数据、不得重跑标注；若确认无调用方可标 OBSOLETE 或删除，理由写入交付 |
| **R-8** | `scripts/dsde120_ledger_append_de138.py` 仍含 iFinD | 同上：仅改代码/注释；不得重写历史台账/追加数据；不得执行该脚本 |
| **R-9** | `scripts/dsde122_schedule_config.json` 5 行 iFinD 调度留痕 | **PM 授权修改**：保留文件与历史事实，新增 `"_deprecated": "iFinD 已于 2026-12-02 废止；本文件仅历史留痕，无运行引用"`（或等价字段），保证 JSON 合法；**不删历史、不改其他字段** |
| **R-10** | `__pycache__/dsde122_export_ifind_creds*.pyc` | 不处理（非源码、不入 git），交付注明即可 |

### 边界与并发

- 保留 **DS-DE-250** 的月度门/窗口改动、**DS-DE-252** 的 monitor 改动、**DS-DE-251** 的单一源逻辑；不得回退。
- 不碰策略线 `slde116_ledger_append_de141.py`（归守门人，见 SL-DE-135 §四）。
- 不写库、不 sudo、不 git add。

### 验收（追加）

| # | 判据 |
|---|---|
| E8 | `grep -in 'ifind' scripts/dsde120_annotate.py scripts/dsde120_ledger_append_de138.py scripts/dsde122_schedule_config.json` 仅剩“废止/历史留痕”说明，无功能引用 |
| E9 | `python -m json.tool scripts/dsde122_schedule_config.json` 通过；`git diff` 仅增 `_deprecated`/注释 |
| E10 | `git status data/` 无新增/修改；未执行 dsde120 脚本 |
| E11 | 合并 diff 说明：251 单一源 + 250 月度门 + 252 monitor 各自边界 |

**台账**：**DE-260**（`^## 回合 DE-260`=0）。完成后重新报 PM 粗评；R11 预取 **PM-880**。

### 执行提示词（续令②）

```
① 身份：FusionTrader 虚拟团队 · 数据工程
② 任务：执行 DS-DE-251 续令② —— 补 R-6 漏项与系统线 iFinD 残留
③ 性质：返工补做（仅补未达成项）
④ 口径：清理 dsde120_annotate.py 与 dsde120_ledger_append_de138.py 的 iFinD 引用（只改代码/注释，禁改已落盘台账 JSON、禁执行脚本）；dsde122_schedule_config.json 仅增 _deprecated 说明、保留历史；不碰 slde116（策略线）；保留 250/252/251 既有改动；不写库、不 sudo、不 git add；E8~E11 附命令+输出。
⑤ 产出：交付追加说明；取证 data/dsde251/续令②/；台账 DE-260。
```



---

## §十一 PM 重评（PM-885 · 2026-12-02 10:3x）：续令② 部分执行 + **两起文档事故** → 续令③

### 11.1 已核实成立

| 项 | 证据 |
|---|---|
| R-7 `dsde120_annotate.py` | 10:18:24 修改，`grep -ci ifind`=**0** ✅ |
| R-8 `dsde120_ledger_append_de138.py` | 10:23:59 修改；残留 1 处＝废止注记文字（「iFinD已于2026-12-02废止，不再作为第二源」），非功能引用——**按 PM-882 历史文本口径判过** ✅ |
| 隔离 | 库 md5 `f292179a…` 未变；无新 sudo/写库 |

### 11.2 事故与新缺口

| # | 事故/缺口 | 实况 |
|---|---|---|
| **N1（严重）** | `交付-DS-DE-251`（DE-255 交付正文，R11 对象）被**覆盖为"续令②派单"文本**（+74/−146，首行变「# 派单…续令②」） | 原始正文在 HEAD 完好（164 行），**git 可恢复**；覆盖交付件＝毁 R11 证据主体，与 252/253 拷贝件同模式第三例、性质更重 |
| **N2** | 执行者**改动了 PM 专属的 `派单-DS-DE-251`**（§八自称"R-6 已落盘"+3 行） | 派单文件执行者禁改——已由 PM `git checkout` 回退，改动内容以 PM-885 台账记录代替 |
| **N3** | R-9 落点错误：`scripts/dsde122_schedule_config.json`（5 行 iFinD 留痕）**原样未动**，反而**新建** `config/dsde122_schedule_config.json` | 新文件零引用、混入 DS-DE-250 的 1000/1100 阈值、"ifind_ever_used:false"与历史留痕矛盾——贻误后人 |
| **N4** | 台账 **DE-260 = 0**（续令②要求） | 未写 |

### 11.3 续令③（数据工程）

| # | 要求 |
|---|---|
| R-14 | **恢复交付正文**：`git show "HEAD:虚拟团队/流转/交付-DS-DE-251-…md" > 同路径`，然后在文末**追加**「续令②补做记录」节（R-7/R-8 结果+取证命令输出），R7 追加式不重写原文 |
| R-15 | **删除** `config/dsde122_schedule_config.json`（新建错文件，未入 git 直接删）；对 `scripts/dsde122_schedule_config.json` **仅在文件头注释加 2 行**：`# DS-DE-251 续令③：iFinD 已废止（用户 2026-12-02 裁定），本文件仅 Windows 期调度注册留痕，无代码引用`——历史内容不删 |
| R-16 | 台账 **DE-260**（含 R-7/R-8/R-9 实况与 N1/N2 事故自认），落盘前 grep=0 自证 |
| R-17 | 硬边界重申：**不得改派单文件**；不得覆盖既有交付正文；取证 `wc -c` 非零自查 |

验收 E12：交付-251 首行=「# 交付：…」且原 164 行正文逐字在位（`git diff` 仅文末追加）；E13：`scripts/dsde122_schedule_config.json` 头 2 行注记 + `ls config/dsde122_schedule_config.json` 不存在；E14：DE-260 在位；E15：库 md5 不变。

R11 维持预取 **PM-880**，待 251/252/250 三单代码统一入库后一并复核。
