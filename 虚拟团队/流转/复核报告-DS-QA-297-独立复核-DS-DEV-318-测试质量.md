# 复核报告：DS-QA-297 · 独立复核 DS-DEV-318（自流转适配层 M5：zcode_cli 迁移 + zcode_app 适配器 + loader 接线）

- **产出会话：测试/质量（独立会话）**
- **复核对象**：DS-DEV-318 ｜ 交付件 `虚拟团队/流转/交付-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md` + `虚拟团队/流转/DS-DEV-318.patch`
- **对应复核单**：`虚拟团队/流转/复核单-DS-QA-297-独立复核-DS-DEV-318-测试质量.md`
- **上游派单**：`虚拟团队/流转/派单-DS-DEV-318-自流转适配层M5-zcode适配器-开发.md`（判据取源 §三-A/§三-B）
- **PM 粗评**：`虚拟团队/流转/粗评-DS-DEV-318-自流转适配层M5-zcode适配器-PM.md`（PASS_WITH_CAVEAT；C1–C4 本报告独立核）
- **本报告 mtime**：落盘时刻（`stat` 实测，晚于复核单 06:25:42 与交付件 01:42:36，满足 R11.1）
- **结论：PASS_WITH_CAVEAT** —— E1–E8 + R1–R5 全部独立通过；红线 0 触碰 / 约束 0 违反 / 零越权；C1–C4 独立核实为非阻断，另登记 O1–O6

**独立性声明（R11）**：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述。下列每个数字与结论均绑定本会话自己重跑的命令与输出；E5 的假 app-server、E1/E3/E4 的假 CLI 均为**本会话自建**（未复用开发夹具 `data/dsdev318/`），开发交付件与 PM 粗评只作线索，未作证据使用。

---

## 一、复核环境与基线（本会话自建，不复用他人 worktree）

| 项 | 值 |
|---|---|
| 复核 worktree | `/tmp/qa297-review`（`git worktree add --detach … c0b5b8d`） |
| 基线对照 worktree | `/tmp/qa297-base`（同 commit，**不落 patch**） |
| 集成兼容 worktree | `/tmp/qa297-head`（当前 PM HEAD `dcf2823`，含 DS-DEV-317 结案，用于预检套用冲突） |
| 基线 commit | `c0b5b8d`，与派单 §五.1 / 复核单一致 |
| patch | `虚拟团队/流转/DS-DEV-318.patch` · 48098 B · MD5 `49a9ea74a0721c8fa4c7d3769e62e716`（与提示词/交付件一致） |
| 落地 | `git apply --check` rc=0 → `git apply` rc=0 |
| 影响面（`git apply --numstat` 实测） | **6 files / +951 / −14**，与交付件声明逐文件一致（loader +30/−4、agents.yaml +10/−8、test_adapters +3/−2、zcode_app 298 新增、zcode_cli 155 新增、test_zcode_adapters 455 新增） |
| 集成预检 | 同一 patch 在 HEAD `dcf2823` 上 `git apply --check` **rc=0**（317 未触 318 六个文件，可无冲突合并） |
| 纲领版本 | `sha256sum 虚拟团队/纲领/0*.md` 逐行比对 VERSION.md「指纹清单」**9/9 一致**；`doc_maintenance_check.py` 第 5 项亦判 OK |

---

## 二、功能与测试（本会话亲跑）

| 项 | 命令 | 结果 |
|---|---|---|
| 本单新用例 | `python3 -m unittest -v tests.test_zcode_adapters` | **Ran 25 … OK（25/25）**，3.745s |
| DS-DEV-316 回归 | `python3 -m unittest tests.test_adapters` | **Ran 41 … OK（41/41）**，0.330s |
| DONE 代写守卫 | `python3 -m unittest test_done_guard` | **Ran 12 … OK（12/12）**，0.050s |
| 显式套件 ×3 | 15 模块（12 个 `tests/*` + 3 个顶层），连跑 3 次 | 每次 **Ran 210**，失败恒为 1 条 `test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`（基线既有，见 C4） |
| 无 patch 基线同套件 ×2 | `/tmp/qa297-base`，14 模块（无 `test_zcode_adapters`） | 每次 **Ran 185**，同一条基线失败 2/2 |
| root discover（patched） | `python3 -m unittest discover -s . -p "test*.py" -t .` | Ran 49，1 失败 = 同一条基线既有 |
| root discover（HEAD+318） | `/tmp/qa297-head`（`dcf2823` + patch） | Ran 49，同一条基线失败；`tests.test_zcode_adapters` 25/25 OK |

**功能缺陷：0 条。** 3 次显式套件未出现 DS-DEV-317 复核中登记过的 k5 偶发（210×3 稳定）。

---

## 三、复核单 §三.1–§三.9 逐项独立实证

### §三.1 干净 worktree 落地 + 三套用例
见 §一、§二。`git apply --check`/`apply` rc=0；25/41/12 全绿，与预期完全一致。

### §三.2 E5 独立实证（自建假 app-server，抓双向原文）
本会话自写 `/tmp/qa297-probe/fake_server.py`（stdlib，按交付件 §四 探明协议应答，双向报文逐行落 `C>S`/`S>C` 日志；若收到 `jsonrpc` 键则额外记 `VIOLATION`）。投递原文：

```
C>S {"id": 1, "method": "session/resume", "params": {"sessionId": "sess_qa297"}}
S>C {"id": "srv-1", "method": "session/requestRuntimePreferences", "params": {"sessionId": "sess_qa297", "scope": "runtime-materialization"}}
C>S {"id": "srv-1", "result": {"nativeSearchEnhancementsEnabled": false}}
S>C {"id": 1, "result": {"session": {"sessionId": "sess_qa297"}, "messages": []}}
C>S {"id": 2, "method": "session/send", "params": {"sessionId": "sess_qa297", "content": "【骨架投递】单号：DS-DEV-318｜阶段：dev\n任务单：/abs/派单-DS-DEV-318.md\n指令：请阅读任务单后执行。"}}
S>C {"id": 2, "result": {"accepted": true, "sessionId": "sess_qa297", "stateRevision": 7}}
```

- 结果：`ok=True channel=zcode_app detail=session/send accepted（stateRevision=7）`；
- **无 `jsonrpc` 键**（`VIOLATION` 零条）、**无握手**、序列 `resume → 反向请求应答 → send`；
- 反向请求应答内容正确（`nativeSearchEnhancementsEnabled: false`，空 `{}` 会触发 `ensureReady operationFailed`）；
- 指针消息四要素齐全、仅 2 个换行，无判据/提示词正文。 ✅

### §三.3 E7 独立实证（真实类实例化 + 降级）
`loader.load_chain()` 用**真实 `config/agents.yaml`** 跑：

- 注入 7 角色 `FT_<ROLE>_SESSION` → 每角色均为 `[ZcodeAppAdapter, FsQueueAdapter]`，`warns=[]`（不再是 `unimplemented:*`）；
- 不注入 env → `['fs_queue']` + 告警「环境变量 FT_DEV_SESSION 未定义，跳过该适配器（不把字面量当会话标识）」；
- 运行时注册表优先：`{"dev":{"zcode_app":"sess_from_registry"}}` → 会话值被注册表覆盖；
- 未知类型 `orca_cli` → `unimplemented:orca_cli` 占位 + `fs_queue` 收尾。 ✅

### §三.4 C1 loader.py 行数超约束 → **属实但非阻断；PM 引用的 +34/−8 有误**
本会话 `git apply --numstat` 实测 **loader.py = +30/−4（34 行变动）**，不是交付件/粗评写的 +34/−8（42 行）。`inspect.getsource` 实测：**`_make` 本体 9 行（≤15 满足）**，新增辅助函数 `_adapter_class()` 17 行。

派单内部存在口径冲突：§1.4 要求「`_make` 中把 `zcode_cli`/`zcode_app` 从占位改为真实类，改动 ≤15 行」，而 E8 又要求「平台专名仅允许出现在 `adapters/zcode_*.py`」。二者同时满足只能靠「按类型名动态导入同名模块」——开发抽 `_adapter_class()` 是对该冲突的合理消解；loader 的 yaml 解析 / env 展开 / 注册表优先级 / 非法配置告警 / fallback **一字未改**（diff 逐 hunk 核对）。

**判定：非阻断。** 建议 PM 结案评审二选一：①按「`_make` 本体 ≤15 行」接受（本报告实测 9 行）；②在派单模板把行数约束改为「`_make` 本体 ≤15 行 + 辅助函数单独计」。同时更正交付件 §一 表中 loader.py 的 `+34/−8` 为 `+30/−4`（见 O1）。

### §三.5 C2 真实投递 E2E 缺证 → **离线证据充分，且本会话补到了真实协议侧证据**
- 离线面：本会话自建假 CLI/假 app-server 独立覆盖 argv 四项、`resume→反向应答→send` 序列、sessionNotFound/崩溃/EOF/超时收尸（见 §四 E1–E6、R1/R2/R4）——充分。
- 真实面（**本会话亲测，只读**）：`/home/super/.zcode/server/bin/zcode version` → `4.2.0`；用本单 `ZcodeAppAdapter.probe()` 对真实 app-server 发 `session/list`（伪造会话号）→ `status=dead detail='会话不在 session/list'`；`ZcodeCliAdapter.probe()` → `alive('4.2.0')`。即**适配器能对真实 `zcode app-server` 完成协议往返**（否则 probe 会是 `unknown`）。
- 开发 `data/dsdev318/protocol-probe.log` 原文显示：真实 `session/send` 对**临时工作区新会话**返回 `{"accepted": true, stateRevision: 1}` 并伴随 `turn-started → turn-completed`，说明发送路径在真实平台确已跑通；未向**角色活体会话**投递（会触发其读派单开工，副作用不可控），属正确规避。
- **判定：缺证范围已最小化且理由成立，非阻断。** 剩余唯一空白 = 「向真实角色会话投递」这一动作本身，任何复核都无法安全代跑，登记为 O2。

### §三.6 C3 审批信号实现 → **合理，非阻断**
实现 = ①服务端反向请求方法名关键词（`permission/approval/approve/needs_attention`）+ ②`session/list` 状态集合（`awaiting_approval` 等 6 种）+ ③`pendingPermissions` 非空。本会话自建假服务验证：`interaction/requestPermission` 反向请求 → `detail` 追加 `needs_attention: interaction/requestPermission` 且应答照发；`session/list` 返回 `awaiting_approval` → `probe().status="needs_attention"`。真实方法名未出现（交付件已标「未查证·待核」），关键词兜底可接受。**判定：非阻断。**

### §三.7 C4 基线既有失败 → **复证成立**
`test_state_map.TestSafeWriteGuard.test_authority_files_forbidden`：无 patch 基线显式套件 **2/2 同败**、root discover 同败；patched 显式套件 **3/3 同败**、discover 同败；HEAD+318 合并树同败。**基线既有、非本单引入。**

### §三.8 零越权核 → **通过**
- patch 仅 6 文件，全部位于 `orchestrator/v1/{adapters,config,tests}`；
- `git diff c0b5b8d` 对 核心六文件（state_map/v1bridge/three_read/heartbeat/sign_gate/safeio）+ `orchestrator.py` + `wakeup.py` + `adapters/{base,fs_queue,null}.py` + `orchestrator/proto/` = **0 字节**；
- 无纲领/台账/真实索引/真实流水/策略线表改动；本会话复核全程未 commit / 未 push（worktree 仍 `detach@c0b5b8d`）；
- 交付侧 `git add .`/`-A` 未见痕迹（patch 由 `git diff` 导出）。

### §三.9 C1–C4 是否非阻断 → **四条均判非阻断**（逐条见 §三.4–§三.7 与 §五）。

---

## 四、E1–E8 / R1–R5 逐条独立实证

| 项 | 本会话实证（自建夹具） | 判定 |
|---|---|---|
| **E1** cli 投递 argv | `argv=['--prompt','【骨架投递】单号：DS-DEV-318｜阶段：dev\n任务单：/abs/派单-DS-DEV-318.md\n指令：请阅读任务单后执行。','--cwd',<tmp>,'--resume','sess_qa297']`；判据/验收/提示词正文命中 `[]`；`session=None` 时不加 `--resume`、detail 注明 new session | ✅ |
| **E2** 不代写 DONE | `grep -rn "DONE_\|done_path\|DONE" adapters/` rc=1 零命中；`test_done_guard` 12/12 | ✅ |
| **E3** sessionNotFound 降级 | cli：`ok=False retryable=False detail=会话不存在（sessionNotFound）→ 降级下一适配器`；链上 `fs_queue` 接手落指针 `state/dispatch/dev/DS-DEV-318.md` | ✅ |
| **E4** 永久不可用三态 | 二进制缺失→`retryable=False`（单测覆盖）；非零退出 3→`retryable=True`；超时 0.5s 预算实际 0.51s 终止，子进程 `/proc/<pid>` 已消失 | ✅ |
| **E5** app 协议投递 | 见 §三.2 原文（`stateRevision=7`、无 `jsonrpc`、反向请求应答） | ✅ |
| **E6** 降级 + 升级信号 | notfound→`retryable=False`；approval→`needs_attention: interaction/requestPermission`；probe `awaiting_approval`→`needs_attention`；crash/EOF→`retryable=True`；hang 超时 0.51s 收尸 | ✅ |
| **E7** loader 接线 | 见 §三.3（7 角色真实类、env 缺失降级、注册表优先、未知类型占位） | ✅ |
| **E8** 回归 + 零改动 + 静态面 | 25/41/12 全绿；显式 210×3；核心+proto+orchestrator+wakeup+既有适配器 diff 0 字节；平台专名 grep（除 `zcode_*.py`）rc=1；绝对路径 rc=1 | ✅ |
| **R1** 假 CLI 非零 | `ok=False retryable=True detail=非零退出 3`，无异常上抛 | ✅ |
| **R2** 启动即崩/EOF/超时 | crash、eof、hang 三模式均 `ok=False retryable=True`；hang 0.51s 收尸，无残留 | ✅ |
| **R3** 无 DONE/卡片写路径 | 代码零路径 + 守卫机械拒绝 + `test_done_guard` 复跑 | ✅ |
| **R4** 超时无残留 | 假 CLI sleep 20s，0.5s 预算 → 0.51s 返回、pid 已退出 | ✅ |
| **R5** 配置降级 | 坏 yaml→`fs_queue`+「解析失败」；env 未注入→跳过+告警；40 位 hex 字面→「疑似密钥字面量」判非法 | ✅ |

---

## 五、红线 / 约束 / 零越权

**红线逐条**：R1 不适用（不造数、不碰行情/因子）｜R2 不适用｜R3 不适用（非策略线）｜R4 不适用｜R5 不适用｜R6 不适用｜**R7 通过**（patch 已导出 PM 主仓 + 本报告全部结论有本会话实测证据）｜R8 不适用｜R9 不适用｜R10 不适用｜**R11 通过**（唯一产出者为测试/质量会话）｜**R11.1 通过**（首屏三要素齐全；mtime 晚于复核单与交付件）｜R12 通过（系统线，无 `DS-` 前缀误用于策略线）。

**约束逐条**：C1 符合（仅标准库 + 既有 `yaml`）｜C2 符合（写入仅仓库内 `state/*.jsonl` 与 `state/dispatch/` 指针，无新存储后端）｜C3 不适用｜C4 不适用｜C5 不适用｜C6 不适用｜C7 不适用｜C8 符合（零新依赖）。

**零越权**：见 §三.8。**数据面**：本单不读库、不算指标、不落行情，数据/指标/落库口径三项**不适用**；以 `grep`（`sqlite3|fusiontrader.db|store_str_minute_history.db|new_tdx`）零命中佐证（适配器源码 rc=1）。

---

## 六、证据矩阵抽样（不采信自述，逐值核对）

对 PM 主仓 `data/dsdev318/` 抽 6 件，本会话 `wc -c` + `md5sum` 实测，**size 与 MD5 全部与交付件 Evidence Matrix 一致**：

| 文件 | size | MD5 | 与交付件 |
|---|---|---|---|
| `protocol-probe.log` | 5237 | `ec956955cfd6b29d1b352ae8b1d31586` | size 一致（Matrix 未列 MD5） |
| `test_zcode_adapters.log` | 3053 | `752b2595db7bae8bfb672fcab18c551d` | 一致 |
| `git-diff.log` | 1145 | `c5e477cf08f665d221f26637100165b2` | 一致 |
| `fake-app-protocol-ok.jsonl` | 544 | `5c06f7f351db9b2fadebffab0f5aa65b` | 一致 |
| `static-grep.log` | 2696 | `a3b9a4e69e4108f8627c1e3cc675befe` | 一致 |
| `baseline-state_map.log` | 607 | `aabb102152686ec9a26fa972340645cb` | 一致 |

`protocol-probe.log` 含真实会话 ID/版本 4.2.0/`turn-started→turn-completed` 原文，本会话 `zcode version` 独立复得 `4.2.0`，内容可信。

---

## 七、非阻断观察（登记，不阻断本单）

| # | 观察 | 说明 / 建议 |
|---|---|---|
| O1 | 交付件 §一 loader.py 声明 `+34/−8`，实测 `+30/−4` | 仅文档口径误差；PM 粗评 C1 引用了该错值（42 行→实为 34 行）。建议结案评审顺带更正 |
| O2 | 真实角色会话投递 E2E 未做 | 活体 agent 投递即开工，任何复核都不应代跑；已用真实 `session/list`/`version` 往返 + 临时会话 `send` 原文补足 |
| O3 | 成功结果 `DeliveryResult(ok=True, retryable=True)` | 继承 DS-DEV-316 既有约定（`fs_queue`/`null` 同样），链在 `ok=True` 即停，无行为影响 |
| O4 | 适配器 `needs_attention` 文本暂无消费者 | 可消费信号是 `probe().status`；detail 文本为前向预留，等升级链路接 |
| O5 | 既有套件会写真实 v1 `state/violations.jsonl` | 本会话跑测后该文件被追加，已在复核 worktree `git checkout --` 还原；建议后续做测试沙箱隔离（同 317 L4） |
| O6 | `data/dsdev318/` 无 `MANIFEST.txt`（317 有） | 取证件只能靠交付件 Evidence Matrix 定位，建议后续补清单 |

---

## 八、PM 可在主仓复现的验证命令

```bash
# 干净基线（不覆盖主仓工作区）
git worktree add --detach /tmp/pm297-check c0b5b8d
cd /tmp/pm297-check && git apply --check /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-318.patch \
  && git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-318.patch
cd orchestrator/v1
python3 -m unittest -v tests.test_zcode_adapters      # 期望 Ran 25 … OK
python3 -m unittest tests.test_adapters               # 期望 Ran 41 … OK
python3 -m unittest test_done_guard                   # 期望 Ran 12 … OK
python3 -m unittest discover -s . -p "test*.py" -t .  # 期望 Ran 49，仅 test_authority_files_forbidden 失败（基线既有）
git diff c0b5b8d --stat                               # 期望仅 6 文件
# 集成预检（317 已结案后的 HEAD）
git worktree add --detach /tmp/pm297-head dcf2823
cd /tmp/pm297-head && git apply --check /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-318.patch; echo rc=$?   # 期望 rc=0
```

---

## 九、结论

**PASS_WITH_CAVEAT。** E1–E8 + R1–R5 全部独立通过（25/25 + 41/41 + 12/12 + 显式套件 210×3；E5 自建假服务抓得完整协议原文；E7 真实类实例化与降级；核心六文件 + `orchestrator.py` + `wakeup.py` + 既有适配器 + `proto/` 零改动；平台专名/绝对路径/DONE 写路径静态零命中；patch 对当前 HEAD 预检可套用）。**红线 0 触碰 / 约束 0 违反 / 零越权。**

C1–C4 独立核实：C1 属实但为合理设计权衡（`_make` 本体 9 行 ≤15；且 PM 引用的 +34/−8 有误，实测 +30/−4）；C2 离线证据充分并已补真实协议侧只读证据；C3 审批信号实现合理；C4 基线既有失败复证成立。**四条均非阻断。**

`doc_maintenance_check.py` WARN 2 项（非本单引入，纳入状态回报）：①流转索引落后实际文件 +9；②备份/工作区 114 处未提交改动。

> 本报告不代行 PM 粗评与结案评审；DS-DEV-318 的定级与入库由 PM 统一执行。

---

*测试/质量（独立会话） · 2026-12-14 · DS-QA-297 · 独立复核 DS-DEV-318 · **PASS_WITH_CAVEAT · 红线 0 · 约束 0 · C1–C4 非阻断 · O1–O6 登记***
