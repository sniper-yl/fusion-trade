# T12 PASS（D-4 默认 claimant 修复 + 真跑事故复盘）

## 事故

2026-12-26 15:09–15:16，本机自流转 cron（crontab 第 12 行，`* * * * * queue_monitor.py`）
每 1 分钟唤醒一个 dev 会话。真实表现：同一时刻堆积 **6 个** `timeout 3600 zcode --prompt【待办盘】`
dev 会话；`claimed/dev/DS-DEV-713.2.md` 的 claimant 在 15:12 / 15:15 连续被换（`pid-226707`
→ `pid-228637` → `pid-229327`），每次 monitor 一轮都把票退回 inbox 又被下一个会话领走。

## 根因（两处叠加）

1. `queue_ticket.py cmd_claim` 默认 claimant 取 `os.getpid()` —— 即**一次性跑完即退出**的
   `queue_ticket.py claim` 子进程 pid，不是会话进程。
2. D-4 `reclaim_dead_round` 每轮探 `/proc/<claimant>/cmdline`：该 pid 已退出 → 判死 → 退回
   inbox（attempt 不变）。D-1 冷却穿透判据是「inbox 有票且无活 claimed」→ 退回后立即满足 →
   下一分钟 cron 再投一个新会话。**D-4 + D-1 形成每分钟退回/重投风暴**。

## 修复

`_session_claimant()`：沿父链向上找**最外层** cmdline 含 `zcode` 的进程（通常是
`zcode --prompt ...` 会话宿主），随会话存活；找不到才退回 claim 进程 pid（旧行为）。
`--claimant` / `FT_SESSION_ID` 显式值优先不变。

## 验证（真跑，非沙箱）

```
$ .venv/bin/python -c "import sys;sys.path.insert(0,'scripts');import queue_ticket as qt;print(qt._session_claimant())"
pid-226487                      # 最外层 zcode 会话宿主（timeout ... zcode --prompt）

$ .venv/bin/python -c "... import queue_monitor as qm; print(qm.probe_claimant('pid-226487'), qm.probe_claimant('pid-229327'))"
True False                      # 活会话 True；已死的旧 claim 进程 False

# 真跑一轮 monitor（--no-spawn，不投唤醒）：把上一任死 claimant 退回 inbox
$ .venv/bin/python scripts/queue_monitor.py --repo-root ... --no-spawn --json
reclaimed=[{"tid":"DS-DEV-713","attempt":"2","claimant":"pid-229327","to":"inbox/DS-DEV-713.2.md"}]

# 重新 claim 后 claimant=pid-226487（会话宿主），再跑一轮：
reclaimed=[]                    # 不再误收
```

## 单测

`scripts/test_dev361_unit.py` 新增 `T11SessionClaimantTest`（2 passed，假 `/proc` 链）：
- `test_default_claimant_is_topmost_zcode_ancestor`：100(self,无zcode)→200(bash,.zcode)→
  300(zcode-cli)→400(timeout zcode --prompt) ⇒ `pid-400`
- `test_fallback_to_self_when_no_zcode_ancestor`：无 zcode 祖先 ⇒ 退回 `pid-500`

## 现场处置（已执行）

- 持有 `/tmp/fusion-trade-queue-monitor.lock`（`flock -x ... sleep 7200`），cron 每轮
  `flock -n` 失败即跳过，止住新会话继续生成。
- 终止 5 个重复 dev 会话（保留本会话），票重新 claim 为 `pid-226487`，probe=True。
- 会话结束前释放锁；释放后以「本轮 reclaimed=[]」确认不再复发。
