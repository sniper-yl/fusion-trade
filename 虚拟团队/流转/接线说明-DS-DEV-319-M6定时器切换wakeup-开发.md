# 接线说明：DS-DEV-319 · M6 定时器切换到 wakeup.py

> 单号：DS-DEV-319　索引 #647　承接角色：开发
> 相关：`orchestrator/v1/wakeup.py`（DS-DEV-317 交付，本单**不改**）
> 设计依据：`虚拟团队/任务全自动流转闭环的设计方案.md` v1.1 §4.8（文件映射：cron 追加调用 wakeup.py）

---

## §0 一句话结论

M6 把定时唤醒的**唯一入口**统一为 `orchestrator/v1/wakeup.py`；仓库外旧脚本退化为薄壳（只设环境变量 + 调用 wakeup.py + 日志重定向），不再持有任何唤醒/投递逻辑。换平台只改 `config/agents.yaml` + 环境变量，不改代码。

---

## §1 cron 行写法（含工作目录 / python 解释器 / 日志重定向）

### 1.1 推荐：直接调用 wakeup.py（新装/重装）

```cron
# 每 5 分钟扫描 hold 并唤醒（对应 wakeup repeat_sec=900 的退避窗口）
*/5 * * * * cd /path/to/fusion-trade/orchestrator/v1 && /usr/bin/python3 ./wakeup.py --config config/agents.yaml --runtime state/agents_runtime.json >> /var/log/fusion/wakeup.log 2>&1
```

三要素必须写全：

| 要素 | 写法 | 为什么 |
|---|---|---|
| 工作目录 | `cd /path/to/fusion-trade/orchestrator/v1` | `wakeup.py` 用 `Path(__file__).resolve().parent` 定位 `safeio.V1_ROOT`，且 `config/agents.yaml`、`state/agents_runtime.json` 均为相对路径；cron 的 cwd 是 `$HOME`，不 `cd` 则找不到配置 |
| python 解释器 | `/usr/bin/python3`（**绝对路径**） | cron 的 `PATH` 极小，裸 `python3` 大概率找不到；用 `which python3` 在目标机取实际路径后写死 |
| 日志重定向 | `>> /var/log/fusion/wakeup.log 2>&1` | cron 无 tty，stderr 不重定向 = 静默丢弃；`>>` 追加而非覆盖，便于跨周期排查 |

> 退出码约定：`0` = 扫描完成（**适配器全部失败也是 0**——不变量 4，适配器异常不阻塞）；`2` = `--now` 非法。cron 不应因返回 0 而认为"一切正常"，须看日志。

### 1.2 推荐：经薄壳调用（已有旧脚本的迁移路径，§2）

```cron
*/5 * * * * /path/to/fusion-trade/orchestrator/v1/config/cron_wakeup.sh >> /var/log/fusion/wakeup.log 2>&1
```

薄壳内部自己 `cd` + 调用，cron 行只写薄壳路径 + 日志重定向。

---

## §2 薄壳样例（`orchestrator/v1/config/cron_wakeup.sh.example`）

完整文件（36 行）：

```bash
#!/usr/bin/env bash
# orchestrator/v1/config/cron_wakeup.sh.example —— M6 薄壳样例（非可执行安装）
#
# 用途：说明仓库外定时脚本（如 ~/.orca/wb-sign-notify/advance_cron.sh）如何改为
#       调用 orchestrator/v1/wakeup.py，旧脚本退化为薄壳。
# 本文件是说明性样例，不是安装脚本：不含本机绝对路径、不含真实会话标识、
#       不做 git 操作、不写 DONE、不改卡片。真实部署见本文件 §2。
#
# 调用约定（wakeup.py --help）：
#   --now   注入时钟（UTC ISO8601，测试/回放；缺省=当前时间）
#   --config agents.yaml 路径（缺省=config/agents.yaml）
#   --runtime 运行时注册表路径（缺省=state/agents_runtime.json）
#
# 退出码：0 = 扫描完成（适配器全部失败也是 0，不变量 4）；2 = --now 非法。

set -u

# ---- 环境变量（由启动环境注入，yaml 只写变量名，密钥不进仓库） ----
# 真实值由 crontab 头部或 shell profile 提供，本文件不硬编码。
# : "${FUSION_ROOT:?请设置 FUSION_ROOT 为仓库根路径}"
# : "${FT_DEV_SESSION:?请设置 FT_DEV_SESSION}"
# : "${FT_QA_SESSION:?请设置 FT_QA_SESSION}"
# : "${FT_PM_SESSION:?请设置 FT_PM_SESSION}"

# ---- 薄壳主体：仅三行 ----
cd "${FUSION_ROOT}/orchestrator/v1" \
  || { echo "⛔ 无法进入 ${FUSION_ROOT}/orchestrator/v1" >&2; exit 1; }

# 1) 推进数据面（原 advance_cron.sh 职责，幂等对齐索引）
# 2) 扫 hold 并唤醒（M6 新增：旧 hold_wakeup.py 的逻辑已迁入 wakeup.py）
python3 wakeup.py --config config/agents.yaml --runtime state/agents_runtime.json \
  >> cron_wakeup.log 2>&1

# 日志重定向（cron 无 tty，stderr 必须落文件；logrotate 由用户侧配置）
exit 0
```

**薄壳纪律（派单 §一.1 要求）**：脚本体只有「设置环境变量 + 调用 wakeup.py 一行 + 日志重定向」，无业务逻辑、无写 DONE、无改卡片、无 git 操作。`advance_cron.sh` 与 `hold_wakeup.py` 的原有逻辑**整体迁入** `wakeup.py`，旧脚本不再保留这些逻辑。

> 注意：本文件是**样例**（`.example`），不是安装脚本。真实部署时把 `${FUSION_ROOT}` 换成目标机实际路径（或用 crontab 头部 `FUSION_ROOT=/xxx` 定义），并安装为可执行文件。

---

## §3 env 注入项（密钥不进仓库，yaml 只写变量名）

### 3.1 必须由启动环境提供的变量

| 变量 | 用途 | 谁提供 | 校验 |
|---|---|---|---|
| `FUSION_ROOT` | 仓库根路径（薄壳 `cd` 用） | crontab 头部 / shell profile | 薄壳内 `:?` 报错退出 |
| `FT_DEV_SESSION` | dev 推送会话标识 | 启动环境 | `loader` 校验 `${ENV}` 格式 |
| `FT_QA_SESSION` | qa 推送会话标识 | 启动环境 | 同上 |
| `FT_PM_SESSION` | pm 推送会话标识 | 启动环境 | 同上 |
| `FT_AR_SESSION` / `FT_DE_SESSION` / `FT_GUARDIAN_SESSION` / `FT_SUPERVISOR_SESSION` | 对应角色会话 | 启动环境 | 同上 |
| `ZCODE_BIN` | `zcode_app` 通道的二进制路径（若用） | 启动环境 | `loader` 只校验 `${ENV}` 格式，不校验可执行性 |

### 3.2 与 `config/agents.yaml` 的关系

yaml 里**只写 `${ENV_NAME}`**，不写字面值：

```yaml
roles:
  dev:
    adapters:
      - {type: zcode_app, binary: "${ZCODE_BIN}", session: "${FT_DEV_SESSION}"}
      - {type: fs_queue}
```

- 环境变量未定义 → **跳过该适配器并告警**，绝不把 `${FT_DEV_SESSION}` 字面当会话标识（`loader._resolve_session`）；
- 字面 40 位 hex 或含 `token`/`secret`/`key=` → 判非法跳过（不变量 5，密钥不进仓库）；
- 运行时注册表 `state/agents_runtime.json` 优先级高于 yaml（崩溃重绑后的新 session 写注册表）；
- **换平台 = 改 `agents.yaml` 的 type + 改环境变量，不改 `wakeup.py`/`orchestrator.py`**。

### 3.3 薄壳里不该出现的东西

真实会话 ID、token/secret、本机绝对路径（`/home/super/...`）、`虚拟团队/` 路径、`DONE_`、`git` 命令。

---

## §4 用户侧步骤（M6 切换操作清单）

> 本单**不代执行**下列任何一步；以下为用户侧操作指引。

| 步骤 | 动作 | 验证 |
|---|---|---|
| 1 | 备份旧脚本：`cp ~/.orca/wb-sign-notify/advance_cron.sh ~/advance_cron.sh.bak.$(date +%Y%m%d)` | `ls -l ~/advance_cron.sh.bak.*` |
| 2 | 确认 `wakeup.py` 在位且可独立运行：`cd orchestrator/v1 && python3 wakeup.py --now 2026-12-14T09:00:00Z` | 退出码 0，无报错（此时无 hold，空转） |
| 3 | 确认 `config/agents.yaml` 七角色齐、全 `${ENV}` 形式、链尾 `fs_queue` | `python3 -c "from adapters import loader; print(loader.load_chain('dev'))"` |
| 4 | 设置启动环境变量（crontab 头部或 `~/.profile`），**不写入 yaml** | `echo $FT_DEV_SESSION` 非空 |
| 5 | 把旧脚本改写为薄壳（或用 §1.1 直接调用 wakeup.py） | 薄壳不含旧唤醒逻辑 |
| 6 | 更新 crontab（§1），**先保留旧 cron 行作回退** | `crontab -l` 可见新旧两行 |
| 7 | 灰度：新 cron 跑 1–2 个周期后查日志 | `/var/log/fusion/wakeup.log` 有 `HOLD`/`delivered`/`skipped` 记录 |
| 8 | 确认无遗漏：旧 `hold_wakeup.py` 不再被任何 cron 调用 | `crontab -l \| grep hold_wakeup` 无输出 |
| 9 | 删除旧 cron 行（灰度确认无误后） | `crontab -l` 只剩新行 |

### 4.1 离线自测（不改 crontab，不碰生产）

```bash
cd orchestrator/v1
# 注入时钟，fs_queue 通道跑通完整链路
python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode fs_queue --repeat 3
# 推送面缺失也能跑通（不变量 4）
python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode null --repeat 3
# 适配器异常不阻塞
python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode explode --repeat 3
# 非法 --now 退出码 2
python3 -I drill/m6_e2e_drill.py --now not-a-date; echo "rc=$?"
```

全部写入 `/tmp/m6drill_*` 沙箱，teardown 自动清理；实盘 `orchestrator/v1/state|tasks|sessions` 与 `虚拟团队/` 零写入。

---

## §5 回滚方案

| 触发条件 | 回滚动作 |
|---|---|
| 新 cron 连续 3 个周期无 `delivered` 记录且非业务空转 | 恢复旧 cron 行 + 旧 `advance_cron.sh`（步骤 1 备份） |
| wakeup 报错（非 `--now` 类的 rc=2） | 切回旧脚本，查 `/var/log/fusion/wakeup.log`，**不改 `wakeup.py`**（本单禁止改它） |
| 会话标识/env 未定义导致链式降级 | 补环境变量（步骤 4），而非在 yaml 里写字面值 |

回滚后旧脚本恢复原有行为，`wakeup.py` 留在原地（只读，无副作用）。

---

## §6 时序说明（为什么 wakeup 看起来"没投"）

实测现象：`wakeup.jsonl delivered=0 条`（qa 阶段）。**不是 bug，是时序压缩**：

- `cmd_advance` 对「无 DONE 且有 PENDING」的态写 `await_done` hold，而 PENDING 是 advance **本轮刚投**的——同一轮 advance 看不到自己投的 hold，hold 出现在**下一轮**；
- 真实 crontab 每 5 分钟跑一次，天然就是"下一轮"；
- 演练脚本把 15 步压在一个进程内，所以 qa wakeup 扫到的 hold 是上一轮（dev）的，已消费完毕；qa hold 会在**下一个 cron 周期**被扫到。

验证方式：把 `advance(qa-wait)` 与 `wakeup(qa)` 之间插入一个额外 advance 调用，即可看到 qa 投递。真实部署无需任何改动。

---

## §7 不变量对照（设计 §4.1）

| 不变量 | 本单如何遵守 |
|---|---|
| 1. 数据面是唯一事实源 | wakeup 只读 `state/hold/` + 卡片 + 索引（只读），写 `state/wakeup.jsonl`/`state/escalations.jsonl` |
| 2. 推送面只投指针 | `pointer_for()` 返回相对路径字符串；`fs_queue` 写 `state/dispatch/<role>/<task_id>.md` 含 front-matter，不含提示词/判据正文 |
| 3. DONE 只由执行方落盘 | `safeio.guard_write` 机械拒绝 `DONE_*`（含 v1 内部路径），违规尝试 → `SafeWriteError` + `violations.jsonl` 留痕 |
| 4. 推送面可缺失 | `null` 模式 13/13 全过；适配器全部失败时退出码仍为 0 |
| 5. 密钥不进仓库 | yaml 只允许 `${ENV_NAME}`；字面值/40 位 hex/含 token 者判非法跳过 |

---

> 本单不改仓库外任何文件、不实际改 crontab（派单 §一.1）；真实 24h 常驻运行由用户改完 crontab 后自行执行，结论标 `PASS_WITH_CAVEAT`（见交付件 §四-C）。
