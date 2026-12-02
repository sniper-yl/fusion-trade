# 复核报告：DS-QA-171 · 独立复核 DS-DE-249（任务链失败可见 + postclose 不就绪不跑）

> **复核单号**：DS-QA-171 · **台账回合**：QA-171 · **索引**：#527
> **复核对象**：交付-DS-DE-249-任务链失败可见与postclose不就绪不跑-数据工程.md（DE-253，2026-12-02 09:55~10:03）
> **性质**：R11 独立复核（只读） · **复核时间**：2026-12-02 10:08~10:12
> **取号自证**：`grep -c '^## 回合 QA-171' 虚拟团队/05-台账.md` **落盘前=0**

---

## 结论先行

**PASS（通过，红线 0，E1~E7 全过，B1~B5 全过）**。无 CAVEAT。

---

## 判据与三层分层

### E1 · 监控识别真实 failed ✅ 事实层

```
$ .venv/bin/python scripts/monitor_tasks.py --once --task systemd_unit_heartbeat
[去重] [CRITICAL] systemd_unit_heartbeat: oneshot fusiontrader-dsde119-spotcheck.service 服务执行失败（Result=exit-code,
           ExecMainStatus=1，退出=2026-12-01 18:30:08，不早于 timer fusiontrader-dsde119-spotcheck.timer
           上次触发 2026-12-01 18:30:00）
[systemd_unit_heartbeat] 6/7 通过
```

- **事实**：对 12-01 留存的真实 failed service，代码独立读取 `Result/ExecMainStatus/ExecMainExitTimestamp` 并与 timer `LastTriggerUSec` 比较，正确输出 **CRITICAL**，detail 含 unit/status/退出时间/触发时间。
- **推断**：L374-389 的单属性分别查询设计成功绕过了 `systemctl show --value` 的输出顺序不保证问题。
- **未知**：无。

### E2 · 不误报三类 ✅ 事实层

（从 B1~B3 反例覆盖，fake systemctl + fake config 实跑）

| 场景 | 期望 | 实测 | 判定 |
|---|---|---|---|
| `Result=success` + gap 超阈值（415h） | 仅 gap 告警，不得误判 failed | `CRITICAL from gap path`（detail 无 service_failed） | ✅ 不误报 |
| 未安装（is-enabled=not-found） | warning 非 critical | `[WARNING] ft-missing.service 未安装` | ✅ |
| 首触点未到（LastTrigger 空 + NEXT 在未来） | info 非 critical | `[INFO] ft-first.service 首次触发待定` | ✅ |

- **事实**：三类不误报均独立验证通过。
- **推断**：L389 `continue` 后才走 gap 判定，两条路径清晰分离。
- **未知**：无。

### E3 · 就绪门拦截 ✅ 事实层

```
# 真实库（12-02 尚未入库）
$ .venv/bin/python scripts/dsde231_postclose_refresh.py --check-only 2>/tmp/e3_stderr.txt; rc=$?
2>/tmp/e3_stderr.txt 内容：[NOT_READY] 2026-12-02 adj 未就绪：stock_daily 总数=0，adj 非空=0 < 门槛 5000，exit 1，不调用流水线
rc=1（**pipefail 陷阱修正后实测**，管道 tee 的 $? 会取 tee 退出码 0，独立捕获 Python 进程退出码 = 1）
```

- **事实**：真实库 12-02 零数据 → `[NOT_READY]`，`return 1`，不调用流水线。
- **推断**：L121-138 的就绪门逻辑在交易日 gate 之后、`get_universe_codes()` 之前正确插入。
- **未知**：无。

### E4 · 就绪放行 ✅ 事实层

```
# B4-2 注入 filled=5000
main(check_only=True) → return=0
日志：[READY] 2026-12-02 adj 就绪：总数=5210，非空=5000 >= 5000
      [check-only] 就绪门通过，按参数不调用流水线，exit 0
```

- **事实**：`check_only=True` 时就绪门通过后直接 return 0，不进入流水线。
- **推断**：L107 `sys.exit(main(check_only="--check-only" in sys.argv))` 接线正确。
- **未知**：无。

### E5 · 边界 ✅ 事实层

```
# commit 0ad04ca（PM-870 粗评 PASS + 派 R11）实际改动清单
scripts/dsde231_postclose_refresh.py   ← 本单唯一改动
scripts/monitor_tasks.py               ← 本单唯一改动
# 其余为台账/派单/交付文档
```

当前 working tree 已 clean（PM-870 在 DE 交付后 commit），git diff 残留的 `config/monitor_tasks.yaml` + dsde122 相关文件为 12-01 既有改动，与本单无关。

代码改动范围：
- `scripts/monitor_tasks.py` L367-389：oneshot 分支新增失败判定
- `scripts/dsde231_postclose_refresh.py` L35 `ADJ_READY_MIN=5000` + L92-103 `adj_ready()` + L107/121-138 就绪门 + L179 `--check-only` 接线

**不含** dsde119 / dsde122 / 选股 / 因子 / 信号 / adjfactor。

- **事实**：两文件改动精确；边界清晰。
- **推断**：交付件"git diff 仅两文件"的描述为 commit 前快照，commit 后 working tree 干净，实质一致。
- **未知**：无。

### E6 · 三必答 ✅ 事实层

1. **数据口径声明**：未动清洗/填充/插值，mode=ro + `PRAGMA query_only=1`。**独立验证**：业务库 md5 零变化 + dsde231 代码 `file:{DB}?mode=ro`。
2. **指标来源声明**：失败判定来源 = systemd 原生属性 + timer LastTriggerUSec。**独立验证**：E1/B1-B3 独立实跑通过。
3. **未执行处理**：未启停 unit、未 sudo、未触发流水线、未写库。**独立验证**：E7 隔离 + B5 `data/dsde231/` 最新 pipeline 仍为 12-01 23:44。

### E7 · 隔离 ✅ 事实层

```
$ md5sum data/fusiontrader.db
f292179a8810407c29d39fad835f00f8  data/fusiontrader.db
$ stat -c 'size=%s mtime=%y' data/fusiontrader.db
size=4057227264 mtime=2026-12-01 23:36:45.509101178 +0800
```

- **事实**：业务库 md5 / size / mtime 全零变化（与 DS-QA-169 / QA-170 基线一致）。未 sudo、未 git add、未启停 unit/timer。
- **推断**：全流程隔离完整。
- **未知**：无。

---

## 自造反例 B1~B5

（fake systemctl + fake config + 模块级 monkeypatch，均在 /tmp 执行，仓库文件零变动）

### B1 · Result=exit-code + 退出≥LastTrigger → critical ✅

```
$ PATH=/tmp/dsqa171_fakebin:$PATH python monitor_tasks.py --once --config /tmp/...yaml
[去重] [CRITICAL] oneshot ft-fail.service 服务执行失败（Result=exit-code, ExecMainStatus=1,
         退出=2026-12-02 09:00:05，不早于 timer ft-fail.timer 上次触发 2026-12-02 09:00:00）
```

- **事实**：精确命中。退出时间 09:00:05 ≥ 触发时间 09:00:00 → critical。detail 含 `service_failed: true`。

### B2 · Result=success + gap 415h → gap critical，非 failed critical ✅

```
[CRITICAL] oneshot ft-success-gap.service 上次触发=2026-11-15 03:00（415.2h 前）
```

- **事实**：Result=success → 服务失败判定路径**不触发**；fall through 到 gap 阈值 → critical（415h > 30h crit_h）。detail 无 `service_failed: true`。
- **推断**：B2 证明 Result=success 不会被误判为服务失败——即使 gap 很大，也只从 gap 路径告警。

### B3 · Result=exit-code + 退出早于 LastTrigger（旧结果）→ INFO ✅

```
[INFO] oneshot ft-old-fail.service 上次触发=2026-12-02 09:00（1.2h 前）
```

- **事实**：Exit=11-30 17:00 但 LastTrigger=12-02 09:00 → 退出时间**早于**触发时间 → L380 `svc_exit_dt >= last_dt` 为 False → 服务失败路径不触发 → fall through 到 gap 判定（1.2h < 26h warn_h）→ INFO。
- **推断**：旧结果时序保护正确。派单明确点出"B3 旧结果时序不得误报"——本反例独立验证通过。

### B4 · filled=4999 / 5000 / 5210 边界 ✅

```
[B4-1 4999<5000] main() return=1  [NOT_READY]
[B4-2 5000=5000] main() return=0  [READY]    ← 精确边界，≥ 通过
[B4-3 5210>5000] main() return=0  [READY]
阈值常量未变: ADJ_READY_MIN=5000
仓库文件未变: ADJ_READY_MIN 仍为 5000
```

- **事实**：4999 → exit 1；5000 → exit 0（`filled >= ADJ_READY_MIN` 用 ≥ 正确）；5210 → exit 0。边界清晰。
- **推断**：门槛常量注释"不得调低/绕过"已在 L35 在位。

### B5 · --check-only 不跑流水线 ✅

```
# 跑完 E3/E4/B4 全部检查后
$ ls -t data/dsde231/pipeline_*.json | head -1
data/dsde231/pipeline_20261201_234452.json  ← 12-01 23:44，零 12-02 新 pipeline
$ ls -t data/dsde231/not_ready_*.json | head -1
data/dsde231/not_ready_20261202_101125.json ← 最新 not_ready 是我们的 B4 测试
```

- **事实**：全流程零 pipeline 新文件，只有 not_ready 拦截记录。
- **推断**：就绪门拦截逻辑（`return 1` 或 `return 0(check_only)`）正确阻断流水线调用。

---

## 红线触碰

改监控逻辑（本单目标即监控补齐，属允许范围）/ 写生产库 / sudo / 启停 unit/timer / git add —— 全未触碰。unit 命令清单（§5.2）**仅出清单、未执行**。

---

## 边界

只读复核；fake systemctl + fake config + 模块级 monkeypatch 均在 /tmp 执行，仓库文件零变动；取证 `data/dsqa171/` 不入 git。

报告：`虚拟团队/流转/复核报告-DS-QA-171-独立复核-DS-DE-249-任务链失败可见与postclose不就绪不跑-测试质量.md`。
取证：`data/dsqa171/`（6 件：e1_monitor_real / e3_ready_real / e5_diff / e5_git_log / b1_b3_monitor_fake / b4_boundary）。

*测试/质量（独立会话） · 2026-12-02 · QA-171 · DS-QA-171 · DS-DE-249 · **PASS · 红线 0 · E1~E7 全过 · B1~B5 全过 · oneshot 失败可见（真实 failed 单元 + 注入反例双证 critical）· 旧结果时序保护（Exit<LastTrigger 不报）· 就绪门边界 4999/5000/5210 精确成立 · check-only 零流水线 · 隔离完整 · 无 CAVEAT**
