# 派单：DS-DE-247 · 定时任务两个 failed 修复：adjfactor 真实报错排查 + spotcheck 退出码

> **单号**：DS-DE-247　**索引**：#518　**台账回合**：PM-854
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（排查 + 最小修复）**
> **立单时间**：2026-12-02 01:1x　**优先级**：P2（告警噪音 + 日更缺口）

---

## §零 前置状态核实确认

- [x] 白名单不命中；`pre_dispatch_check.sh DS-DE-247` **EXIT=0**
- [x] `^## 回合 PM-854` = **0**；**`^## 回合 DE-251` = 0**（DE 段最大 250）
- [x] `DS-DE-247` 索引 0
- [x] 三源一致：索引 #518 ↔ 台账 PM-854 ↔ 本派单
- [x] 前置齐：PM 实测梳理（01:05）发现两个 failed，用户指令「派单修」

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-02 01:1x**

---

## §一 任务目标

梳理定时任务时发现 **2 个 service failed**，本单**先查真实原因，再做最小修复**：

| # | service | 现象（PM 实测） |
|---|---|---|
| **1** | `fusiontrader-dsde242-adjfactor.service`（复权因子回补日更） | 12-01 20:19:47 **exit status=1**，跑 **4min42s**；`journalctl` **只有 exit-code 无 stderr**；**无独立日志文件** → **真实报错未知** |
| **2** | `fusiontrader-dsde119-spotcheck.service`（月度抽查） | 12-01 18:30:08 **exit-code**，仅 **6.9s** → 疑为脚本 `--scheduled` **自判当日不执行却 exit 1**，造成**每次 18:30 必报 failed 噪音** |

**关联在办单**：#502（DS-DE-242 复权回补，源端封禁阻塞）——本单**只查报错、不推进回补本身**，两者边界见 §二。

---

## §二 范围（做什么 / 不做什么）

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | **adjfactor 真实报错排查**：①读 `scripts/dsde242_adjfactor_daily.py` 找 exit 1 的退出点 ②**手动重跑一次抓完整 stderr/stdout**（`python scripts/dsde242_adjfactor_daily.py 2>&1 \| tee data/dsde247/adjfactor_rerun.log`）③判定根因（**源端封禁 / 脚本 bug / 数据缺失 / 其他**）④若根因=源端封禁，**只登记不改逻辑**（与 #502/#505 同源，等 DS-AR-068 S1 解封） |
| **R-2** | **spotcheck 退出码修复**：脚本在「`--scheduled` 判定当日不执行」路径上 **`exit 0`**（或返回成功语义），使 systemd 不再记 failed；**若确有真实失败仍须 `exit 1`**（不得无脑 exit 0 掩盖故障） |
| **R-3** | **adjfactor 若需日志落盘**：加最小 stderr 重定向或 `StandardOutput=append:`（**改 unit 文件只出命令清单，sudo 归 PM**，同 DS-DE-244 R-4 模式） |
| **R-4** | **回归验证**：修复后手动触发两个 service 各一次，附 `systemctl status` 输出证明 **active/exited=0** |

### ❌ 不做

- ❌ **不推进 #502 复权回补本身**（等源端解封，本单只查报错）
- ❌ **不改监控判定逻辑**（`data/monitor/` 阈值、`alert_state`、抑制规则一律不动）
- ❌ **不改 `daily-chain` 及其他 4 个 timer**
- ❌ **不提前装 `fundflow-daily.timer`**（DS-DE-244 未交付）
- ❌ 不判 gate / admission / OOS / R3 / R6
- ❌ 不写库（排查用只读查询；如需重跑脚本会写库，**须先 `sqlite backup API` 快照**）
- ❌ **禁 `git add` / `commit` / `push`**；**不安装任何 systemd 单元**（命令清单归 PM）

---

## §三 验收（逐条附命令+输出）

| # | 验收项 | 判据 |
|---|---|---|
| **E1** | **adjfactor 根因明确** | 给出 **exit 1 的确切退出点 + 完整 stderr**；根因四选一（源端封禁/脚本 bug/数据缺失/其他），**附重跑日志** `data/dsde247/adjfactor_rerun.log` |
| **E2** | **根因≠「未知」** | 若重跑成功（exit 0），须解释 12-01 为何失败（时序差异/环境差异） |
| **E3** | **spotcheck 退出码** | 构造「当日不执行」场景 → **`echo $?` = 0**；构造「真实失败」场景 → **仍 = 1**（**两向都要验**） |
| **E4** | **修复后实测** | 两个 service 手动触发后 `systemctl status` 显示 **active (exited)** / **status=0** |
| **E5** | **未越界** | `git diff --stat` **不含** `data/monitor/`、不含 `daily-chain`、不含其他 timer 单元 |
| **E6** | 三必答 | 交付件含覆盖范围/执行结果/边界声明 |
| **E7** | 隔离 | `git status data/` 无入库；unit 改动**只出命令清单未执行** |

**反例 ≥4 条**（附命令+输出）：

| # | 反例 | 期望 |
|---|---|---|
| **C1** | spotcheck 构造真实失败（如依赖文件缺失） | **仍 `exit 1`**（不得无脑 0） |
| **C2** | spotcheck 构造「当日非抽查日」 | **`exit 0`**，systemd 不记 failed |
| **C3** | adjfactor 重跑时断网/改错源路径 | **报错且 `exit 1`**，不静默成功 |
| **C4** | `git diff --name-only` | **不含 `data/monitor/`、不含 `fusiontrader-daily-chain.*`、不含 `fundflow`** |

---

## §四 约束

- ❌ **不改监控判定逻辑**（阈值/抑制/`alert_state` 一律不动）
- ❌ **不推进 #502 回补**、不改其判定口径
- ❌ **不改其他 4 个 timer**、不提前装 fundflow timer
- ❌ 不判 gate / admission / OOS / R3 / R6
- ❌ 不写 `复核报告-*.md`
- ❌ **禁 `git add` / `commit` / `push`**；**不 sudo、不安装 systemd 单元**（只出命令清单）
- ✅ 改动限 `scripts/dsde119_spotcheck*.py`（或对应脚本）+ 可能的 unit **命令清单**
- ✅ 取证落 `data/dsde247/`（**不入 git**）
- ✅ adjfactor 若需重跑写库，**先 `sqlite backup API` 快照，禁整库复制进仓库**

---

## §五 交付物

1. **交付件**：`虚拟团队/流转/交付-DS-DE-247-定时任务failed修复-adjfactor报错与spotcheck退出码-数据工程.md`
   - §一 覆盖范围
   - §二 执行结果（R-1~R-4 + 反例 C1~C4 命令输出）
   - §三 **三必答**：数据口径 / 指标来源 / 未成交未执行的处理
   - §四 边界声明
   - §五 改动文件清单 + **unit 命令清单（未执行）**
2. **取证**：`data/dsde247/adjfactor_rerun.log` 等（**不入 git**）
3. **台账**：**DE 段自取号，从 `DE-251` 起**，落盘前 `grep -c '^## 回合 DE-251'` **自证 = 0**

---

## §六 后续流程

```
交付落盘 → PM 粗评（E1~E7 + 反例）
  ├─ 通过 → R11 视根因决定（若只改退出码=轻量，PM 粗评即可；若改脚本逻辑=派 R11）
  └─ 根因=源端封禁 → 登记并入 #502/#505 等待解封，本单按「查清并登记」结案
```

---

## §七 依据

- PM 实测梳理（01:05）：`systemctl status` 两 failed + `journalctl` 无 stderr
- `scripts/dsde242_adjfactor_daily.py`、`scripts/dsde119_spotcheck*.py`
- `纲领/05-公共条款.md` §三（写入纪律）
- `scripts/dispatch_template.md`

---

## §八 Git 结案提交锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 协调线（结案人=PM） |
| 本线当前最大号 | PM-853（本派单回合用 **PM-854**） |
| 预取结案编号 | **PM-855** |
| 结案判据 | E1~E7 全过 + 反例 ≥4 不触发 + 红线零触碰；状态：☐ 定案 / ☐ 需补证 |
| 交付物边界 | `交付-DS-DE-247-*.md`、`派单-DS-DE-247-*.md`、`data/dsde247/`（**不入 git**）、台账/索引/流水追加 |

> **边界声明**：`data/` **一律不入 git**；**监控逻辑与其余 timer 零改动**；unit 改动**只出命令清单由 PM 执行**。

---

*PM 派单 · 2026-12-02 01:1x · DS-DE-247 · adjfactor 查真实报错 + spotcheck 退出码 · 不改监控不推进回补 · unit 只出清单 · DE-251 起自取号*
