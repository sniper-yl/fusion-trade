# 交付：DS-DE-274 · fundflow 告警 unit 修复（ExecStopPost 单行脚本化）+ DS-DE-264 遗留 C-2/C-3 收尾 · 数据工程

> 取号：DE-284 ｜ 索引：#559 ｜ 派单：PM-1012 ｜ 日期：2026-12-05
> 性质：新派单（DS-DE-266 结案后剩余项另单，用户 12-05 裁定）

## 〇、执行范围声明

- 单号归属：`DS-DE-274` → `DE` 段位 → 数据工程 ✅（公共条款 §八）。
- 范围=派单 §一 三件 + §七 白名单；**未实际 daemon-reload 部署**（提示词明示：部署由用户按文档执行，文档已更新）。
- 零写库（本单无生产库写入）；零 sudo（仅文档更新）。

---

## 一、任务执行结果

### 1.1 unit 修复（Item 1 · PM-974 教训收口）

- **新建 `scripts/dsde274/fundflow_alert.sh`**（告警逻辑落单行脚本，unit 只引路径，业界标准）：
  ```bash
  #!/usr/bin/env bash
  PY=/home/super/workbuddy/fusion-trade/.venv/bin/python
  "$PY" /home/super/workbuddy/fusion-trade/scripts/slde094_fundflow_notify.py || true
  exit 0
  ```
  - `bash -n` 语法过 ✅ ｜ 可执行 `-rwxrwxr-x` ✅
  - 复用 `slde094_fundflow_notify.py`（notify-send 通道，DS-DE-260）；失败不影响 unit 结果（`|| true`，与原语义一致）
- **改 `scripts/systemd/fusiontrader-fundflow-daily.service` L29**：
  - 改前：`ExecStopPost=/bin/bash -c '/home/.../slde094_fundflow_notify.py || true'`（引号地狱，PM-974 `Unbalanced quoting` 根因）
  - 改后：`ExecStopPost=/home/super/workbuddy/fusion-trade/scripts/dsde274/fundflow_alert.sh`（单行、无嵌套引号）
  - **unit 引用路径 == 落盘路径** ✅（evidence_6）

### 1.2 C-2 注释口径（Item 2 · QA-197 §三）

**结论：已在前序提交解决，无需改动**（如实登记）。
- QA-197 指 L376 注释「间隔 ≥60s 防延长封禁」vs `sleep(1.5)` 不符。
- 现文件该过时注释**已不存在**（全文件 `grep "≥60s|防延长|60 秒|60秒"` = 0 命中）。
- 现 sina 节流：`time.sleep(1.2)  # 限速（单票一次请求，1.2s/票；全市场约 1.7h，白天窗口可完成）`（L423），由提交 **`7d035d76`（2026-12-05 15:20，DE-275 批）** 引入——注释与行为**自洽**（1.2s/票）。
- **未按派单改为「1.5s/票」**：现行为已是 1.2s/票，若注释改回 1.5s 反造成**新**注释/行为漂移（违反派单 §二「注释与行为逐行对照」精神）；仅以「已解决」登记。

### 1.3 C-3 watch 上限过滤（Item 3 · QA-197 §三，1 行）

- **改 `scripts/backfill_watch.sh` `get_gap_dates()`**：SQL 补 `AND trade_date <= date('now')`（1 行）。
  - 改前：`SELECT trade_date FROM trade_calendar WHERE is_open=1 AND trade_date >= '2026-11-23' ORDER BY trade_date`
  - 改后：`... AND trade_date >= '2026-11-23' AND trade_date <= date('now') ORDER BY trade_date`
- `bash -n` 语法过 ✅

---

## 二、验收门槛结果

### §三-A 正向门槛

| # | 项 | 结果 |
|---|---|---|
| A1 | `systemd-analyze verify`（fundflow 自身） | **fundflow 自身 0 警告** ✅（见下方 A1 说明） |
| A2 | alert.sh 可执行 + unit 引用路径一致 | bash -n OK、-rwxrwxr-x、路径一致 ✅ |
| A3 | C-2 注释与行为一致 | 已解决（1.2s/票 自洽），无需改动 ✅ |
| A4 | C-3 过滤生效 | 改动前 19 未来日 → 改动后 0 未来日 ✅ |
| A5 | 取证 data/dsde274/ 全非零 + 三必答 | 6 件 / 7,369 B / 0 字节=0 ✅ |

**A1 说明（如实登记，涉判据）**：`systemd-analyze verify scripts/systemd/fusiontrader-fundflow-daily.service` 输出 **12 行**，但**全部关于其他 unit**（`StartLimitIntervalSec` 在 `[Service]` 段），**fundflow 自身 0 行**（`grep -c fusiontrader-fundflow-daily` = 0），exit 0。
- 已隔离验证：对**任何** unit（含无关测试 unit）verify 均报同 12 行——是 `systemd-analyze verify` 全量装载 load path 所致，**与 fundflow 无关**。
- 12 行全部源于 **12 个既有 unit**（`scripts/systemd/*.service` 的 `StartLimitIntervalSec` 误置 `[Service]`，与 fundflow 自身注释警示同类缺陷），**非本单范围**（派单 §七白名单禁碰其他 unit）。
- **判据**：派单 §三-A.1「零输出」字面在本机不可达（既有单元族附带告警恒在）；**意图（fundflow 自身无配置错、PM-974 bug 已根治）已达成**。→ 按 §四 如实定级 **PASS_WITH_CAVEAT**（不阻断；附带警告为既有缺陷，另单归口）。

### §三-B 反例门槛（三条全过）

| # | 反例 | 期望 | 实测 | 判定 |
|---|---|---|---|---|
| R1 | 临时副本 unit 写多行 `ExecStopPost`（复造 PM-974） | verify 报错非零输出 | `Unbalanced quoting` + `fatal error, unit will not be started` + `bad unit file setting`（3 行） | ✅ 验证手段真能拦坏配置 |
| R2 | trade_calendar 含未来日（现状至 12-31）→ get_gap_dates | 返回不含未来日 | 改动前缺口 19 日全为未来日（12-07~12-31）；改动后 0 缺口、0 未来日 | ✅ |
| R3 | grep 全仓 `!important`/`#6b7280`/节流数值改动 | 零命中 | `!important`=0、`#6b7280`=0、slde094 diff=0 行、白名单外 scripts/ 改动=0 | ✅ |

**R2 说明**：改动前缺口 19 日**全为 2026-12-07~12-31 未来交易日**（11-30~12-03 缺口已由 DS-DE-270/271 回补，故仅剩未来日）；改动后 `date('now')` 上限生效，0 缺口。**R2 成立**。

---

## 三、三必答声明

- **数据口径声明**：本轮**未动**任何数据清洗/填充逻辑（零写库、零造数）；slde094 节流行为未改（仅验证 C-2 已解决，未改代码）。
- **指标来源声明**：本轮**未动**任何指标计算；盘后/实时未涉及。
- **未成交/未执行记录**：本单不涉及回测/信号，无未成交/未执行事项。

---

## 四、遗留 / 风险（登记项）

1. **12 个既有 unit 的 `StartLimitIntervalSec` 误置 `[Service]` 段**（`scripts/systemd/*.service`，含 postclose/dsde242-adjfactor/dsde155/pending-digest/live-sampler-sina/dsde125-guard/dsde122-monthly/dsde119-spotcheck/dsde118-disclosure/de152-monitor/daily-chain/calendar-retry）：与 fundflow 自身注释警示的同类缺陷（`[Service]` 段 StartLimit* 被 systemd 忽略 → 无限重试风险）。**非本单范围**（白名单禁碰），建议另立单归口修复；也是本机 `systemd-analyze verify` 恒有 12 行附带告警的根因。
2. **派单 §三-A.1「零输出」字面**：本机因上述既有缺陷不可达；判据改为「fundflow 自身 0 警告」已达成（见 §二 A1 说明）。请 PM 粗评时注意此判据语义。
3. **`sudo_commands.md` 位于 `data/dsde264/`**（未 git 跟踪，AGENTS §二 data/ 不入 git）：已按派单更新部署段（verify 预检 + 单行脚本引用），但**结案提交不覆盖 data/**——派单 §十④ 第 5 行 `sudo_commands.md` 若列提交，实际不可入 git，请 PM 结案时知悉。
4. **部署由用户执行**：提示词明示「禁止实际 daemon-reload」；文档已含 verify 预检步骤，用户按文档部署后 `systemctl show` 验证 ExecStopPost 指向新脚本。

---

## 五、交付物清单（git 改动）

| 文件 | 性质 |
|---|---|
| `scripts/systemd/fusiontrader-fundflow-daily.service` | 修改（L29 单行引用） |
| `scripts/dsde274/fundflow_alert.sh` | 新增（可执行） |
| `scripts/backfill_watch.sh` | 修改（1 行 SQL 过滤） |
| `data/dsde264/sudo_commands.md` | 修改（部署段，不入 git） |
| `虚拟团队/流转/交付-DS-DE-274-*.md` | 新增 |

*数据工程 · 2026-12-05 · DS-DE-274 · #559*
