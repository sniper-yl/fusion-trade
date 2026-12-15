# 派单：DS-QA-305 · 独立复核 DS-DEV-330（全自动流转架构 P1~P3 收尾）

**派单方**：项目经理（PM）　**执行方**：测试/质量（QA）
**单号**：DS-QA-305（系统线测试/质量；R11 独立复核）
**R11 类型**：R11 独立复核（调度链 + 推送平面 + 历史清理，涉及 wakeup.py / advance_cron.sh / zcode_bridge.py 多文件改动；不写实盘数据）
**上游**：DS-DEV-330（#655，PM-1378 派单；交付 PASS 2026-12-15 10:38）
**PM 受理检查结论**：三 check PASS（交付件 mtime 12-15 10:38 / 索引 #655 / 台账 PM-1381）；三必答齐全；P1~P3 全✅；偏差登记 D-1/D-2 已落。状态 已派发→待复核。
**派单时点**：2026-12-15

---

## 一、任务说明

- **复核对象**：`流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（mtime 12-15 10:38）+ `流转/DS-DEV-330.patch`（31K / mtime 12-15 09:38）+ 取证件 `data/dsdev330/`（E1-E5 输出 + done_inbox_snapshot）
- **本单任务**：R11 独立复核，**不得采信开发/PM 自述**；自行在独立 worktree（基线 `125f7e3`）apply patch，独立复跑 E1–E5 + 逐项核查 P1-1/P1-2/P1-3/P2/P3。
- **R11.1 独立性**：报告首屏三要素（复核单号 / 被复核单号 / 复核人角色）齐全；复核报告 mtime 晚于交付件 mtime；PM 受理检查仅作线索，不采信其结论。
- **白名单任务**：本单涉及调度链 / 推送平面 / DONE 路径清理，属白名单；QA 复核前须三读一核（索引 #655 / 台账 PM-1378 + PM-1381 / 交付件 mtime）。

---

## 二、改动实质（供复核定位，非采信依据）

DS-DEV-330 落实 `虚拟团队/任务全自动流转闭环的设计方案.md`（v1.1，PM-1349）§4.8 迁移行的 5 项收尾：

**P1-1 · orca_cli adapter 迁入**（新建 `orchestrator/v1/adapters/orca_cli.py` + `agents.yaml` 注册）：
```diff
+class OrcaCliAdapter:
+    def send(...):  # Orca CLI `agent send` 投递
+    def probe(...):  # 三态 success/retryable/non-retryable
+    # 二进制解析：yaml→ORCA_BIN→which
```
预期改动文件：`adapters/orca_cli.py`（新建）、`agents.yaml`。

**P1-2 · hold_wakeup↔wakeup 等价迁移**（删外部脚本 `~/.orca/wb-sign-notify/hold_wakeup.py`，逻辑进 `wakeup.py`）：
- 等价性对照见交付件 §五
- 验证 wakeup.py 含原 hold_wakeup 全部行为

**P1-3 · advance_cron.sh 改调 wakeup.py --once**：
```diff
-*/15 * * * * /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh >> /tmp/advance_cron.log 2>&1
+*/15 * * * * /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh >> /tmp/advance_cron.log 2>&1
+# 内部 advance 保留，rc=0/3 追加调 wakeup.py --once，rc=2 不跑
```

**P2 · zcode_bridge DONE 代写清理**：
```diff
-        collect_done(...)   # 移除调用
-def deliver(...):
-    ...  # 删除 DONE_* 写盘路径
+    # DEPRECATED 标注（4 处 docstring）
```
预期改动文件：`proto/zcode_bridge.py`。

**P3 · done_inbox 快照→核实→git rm**：
- 29 个 done_inbox JSON 文件快照至 `data/dsdev330/done_inbox_snapshot/`
- sha256 清单生成 + 验证（29/29）
- git rm 暂存 29 文件删除（git diff --cached --stat 29 files changed, 352 deletions）
- SL-DE-900 已按 PM-1058 清理，不在删除清单

---

## 三、PM 受理检查已识别的两项偏差（QA 须独立复核，不得默认）

### 偏差 1：派单 §五 P1-1 预期 `probe` 三态，交付件未明示

PM 受理检查认为"P1-1 已交付"，但 QA 须独立确认：
- `adapters/orca_cli.py` 是否实际实现 probe success/retryable/non-retryable 三态？
- 投递失败时 `retryable=False` 是否正确降级（会话不存在 vs 网络错误 vs 二进制缺失）？

### 偏差 2：派单 §五 P3 清理 31 个，交付件实清 29 个

交付件 §P3 列"29 个 done_inbox JSON 文件"，与派单"31 个"差 2 个。QA 须独立确认：
- SL-DE-900（PM-1058 已清理，不在删除清单）是否解释其中 1 个差异？
- 另 1 个差异（31 - 29 - 1 = 1）的根因是什么？是否影响结案判据？

---

## 四、R11 复核判据（QA 独立复跑）

### E1 · 全量测试套件

```bash
python -m pytest tests/ -q
```

**预期**：198 tests，基线 4 failures（与交付件 E1 一致）；194 pass。**独立复跑，不得采信交付件结论**。

### E2 · Loader 自检

```bash
python3 /tmp/dsdev330_loader_selfcheck.py
```

**预期**：LOADER_SELFCHECK_OK；stdout 输出。

### E3 · orca_cli 假 CLI 矩阵

```bash
python3 /tmp/dsdev330_orca_cli_matrix.py
```

**预期**：13/13 pass, ORCA_CLI_MATRIX_OK。

### E4 · wakeup.py --once

```bash
python3 orchestrator/v1/wakeup.py --once --config <yaml> --runtime <dir>
```

**预期**：EXIT=0，无 DONE_* 写入。

### E5 · done_inbox sha256 验证

```bash
sha256sum -c data/dsdev330/done_inbox_manifest.sha256
```

**预期**：29/29 通过。

### P1-1 · orca_cli adapter 独立核查

| 项 | 验证方法 | 预期 |
|---|---|---|
| 新建文件 | `ls orchestrator/v1/adapters/orca_cli.py` | 存在 |
| agents.yaml 注册 | `grep orca_cli orchestrator/v1/agents.yaml` | 命中 |
| probe 三态 | `grep -A5 "def probe" orchestrator/v1/adapters/orca_cli.py` | success/retryable/non-retryable 分支在位 |

### P1-2 · hold_wakeup↔wakeup 等价对照

| 项 | 验证方法 | 预期 |
|---|---|---|
| 外部脚本删除 | `ls ~/.orca/wb-sign-notify/hold_wakeup.py` | 不存在 |
| wakeup.py 含 hold 逻辑 | `grep "hold" orchestrator/v1/wakeup.py` | 命中 |
| crontab 行 | `crontab -l \| grep hold_wakeup` | 0 命中 |

### P1-3 · advance_cron.sh 改调 wakeup.py --once

| 项 | 验证方法 | 预期 |
|---|---|---|
| advance 保留 | `grep advance scripts/advance_cron.sh` | 命中 |
| wakeup 调用 | `grep "wakeup.py" scripts/advance_cron.sh` | 命中 |
| rc=0/3 跑 / rc=2 不跑 | `grep -A10 "if.*rc\|case" scripts/advance_cron.sh` | 分支逻辑在位 |

### P2 · zcode_bridge DEPRECATED

| 项 | 验证方法 | 预期 |
|---|---|---|
| collect_done 调用移除 | `grep "collect_done" orchestrator/v1/proto/zcode_bridge.py` | 0 命中或仅注释 |
| DONE_* 写盘删除 | `grep "DONE_" orchestrator/v1/proto/zcode_bridge.py` | 0 命中或仅注释 |
| DEPRECATED 标注 | `grep "DEPRECATED" orchestrator/v1/proto/zcode_bridge.py` | ≥4 处 |

### P3 · done_inbox 清理

| 项 | 验证方法 | 预期 |
|---|---|---|
| git rm 暂存 | `git status \| grep "done_inbox"` | 29 deleted 或 staged 状态 |
| 快照落盘 | `ls data/dsdev330/done_inbox_snapshot/ \| wc -l` | 29 |
| 31 vs 29 差异 | 核对派单 §五 P3 vs 交付件 §P3 + SL-DE-900 处置 | 差异根因明确 |

---

## 五、§十 Git 结案四字段（PM-1378 锁定，QA 须独立核验）

| 字段 | 值 |
|---|---|
| ① 归属线 | 系统线（DS-\*） |
| ② 预取编号 | PM-1382（结案评审） |
| ③ 结案判据 | P1-1 七项验收全☑ + P1-2 等价性签字 + P1-3 advance 保留 + P2 tick.py 仍跑通 + P3 收据零丢失 |
| ④ 交付物文件边界 | `adapters/orca_cli.py`（逐点名气 add）+ `agents.yaml` + `advance_cron.sh` + `proto/zcode_bridge.py`；外部脚本删除走 `crontab -l` 留底；`data/` 永不入库；`add→commit→push` 单条命令 |

---

## 六、R11 复核结论填写区（测试/质量角色独立填写，不得代写）

| 项 | 结论 | 证据 |
|---|---|---|
| 三必答齐全 | ☐ | |
| E1–E5 全独立复跑 | ☐ | |
| P1-1 七项验收 | ☐ | |
| P1-2 等价性 | ☐ | |
| P1-3 advance 保留 | ☐ | |
| P2 DEPRECATED | ☐ | |
| P3 清理核实 | ☐ | |
| 偏差 1（probe 三态） | ☐ | |
| 偏差 2（31 vs 29） | ☐ | |
| 红线触碰（R1–R12） | ☐ | |
| 文件边界一致 | ☐ | |

**R11 复核结论**：☐ PASS / ☐ PASS_WITH_CAVEAT / ☐ FAIL

**复核人（测试/质量会话）**：________ · **时间**：________

---

## 七、附件清单

1. `虚拟团队/流转/交付-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（6.2K，12-15 10:38）
2. `虚拟团队/流转/DS-DEV-330.patch`（31K，12-15 09:38）
3. `data/dsdev330/E1_full_suite.txt` / `E2_loader_selfcheck.txt` / `E3_orca_cli_matrix.txt` / `E4_wakeup_once.txt` / `done_inbox_manifest.sha256` / `done_inbox_snapshot/`（29 files）
4. 上游派单：`虚拟团队/流转/派单-DS-DEV-330-全自动流转架构-P1P3收尾-开发.md`（PM-1378）
5. 索引 #655 / 台账 PM-1378 + PM-1381

---

**PM（本会话） · 2026-12-15 · PM-1381 · DS-DEV-330 受理检查 PASS，三必答齐全，P1~P3 全✅；索引 #655 已派发→待复核；R11 派单 DS-QA-305 生成中**
