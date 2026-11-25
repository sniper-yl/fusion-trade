# 派单：DS-DEV-019 · 清理 monitor_tasks_selftest.py 遗留（DS-DEV-018 结案尾巴）

> **单号**：DS-DEV-019　**索引**：#424　**台账回合**：PM-578
> **派发角色**：PM　**承接角色**：**开发**
> **任务性质**：遗留清理（协调线 PM 结案）
> **立单时间**：2026-11-26　**优先级**：P1 · DS-DEV-018 结案前落地
>
> **触发**：DS-QA-113 复核 C-2 判 PARTIAL——`scripts/monitor_tasks_selftest.py` 仍引用旧类名。PM 亲验坐实：该文件**现在 import 直接 ImportError**，是 DS-DEV-018 结案前必须落地的遗留尾巴（用户准则：遗留问题落地解决不留尾巴）。

---

## §一 任务目标

修复 DS-DEV-018 心跳迁移后失效的遗留自测文件 `scripts/monitor_tasks_selftest.py`，使其与新 `SystemdUnitHeartbeatChecker` 对齐、可正常跑通。

---

## §二 PM 亲验事实（现状）

```bash
$ .venv/bin/python -I scripts/monitor_tasks_selftest.py
ImportError: cannot import name 'ScheduledTaskHeartbeatChecker' from 'scripts.monitor_tasks'
# at line 197 in test_heartbeat_uses_taskinfo()
```

- **根因**：DS-DEV-018 把 `ScheduledTaskHeartbeatChecker`（PowerShell）重写为 `SystemdUnitHeartbeatChecker`（systemd），selftest 仍测旧 PowerShell 逻辑（`test_heartbeat_uses_taskinfo`）
- **残留位置**（5 处）：L197（import）、L202（type）、L228、L246、L261
- **无其他文件引用 selftest**（`grep monitor_tasks_selftest` 仅自身命中）→ 可安全修改

---

## §三 任务范围

**只改**：`scripts/monitor_tasks_selftest.py`

**改造**：把失效的 PowerShell 心跳自测（`test_heartbeat_uses_taskinfo`）替换为对齐新 `SystemdUnitHeartbeatChecker` 的自测，覆盖三类分流：
1. `service_resident`（常驻按 ActiveState/SubState 判）
2. `enable_only`（de065 只看 is-enabled，inactive 不算故障）
3. `oneshot`（按 timer LastTriggerUSec 判延迟）
4. 过渡期 `not-found` → warning（非 critical）

**方式**：mock `systemctl` 调用（不依赖真实已装单元），保证自测在本机过渡期即可跑通。

---

## §四 验收门槛

- [ ] `.venv/bin/python -I scripts/monitor_tasks_selftest.py` **EXIT=0、全测试通过**
- [ ] 覆盖三类分流 + 过渡期 not-found 共 ≥4 个测试用例
- [ ] 无旧类名残留：`grep -rn "ScheduledTaskHeartbeatChecker\|scheduled_task_heartbeat" scripts/ config/` **零命中**
- [ ] 零越权：只改 selftest、不碰生产代码 `monitor_tasks.py`、不碰库、不判 gate、不起子代理

---

## §五 硬边界

- ❌ 只改 `scripts/monitor_tasks_selftest.py`，不改 `monitor_tasks.py`（已交付复核）
- ❌ 不碰 `data/fusiontrader.db`、不判 gate、不触 OOS、不起子代理
- ❌ 不装包、不常驻

---

## §六 交付物

| # | 文件/路径 | 性质 |
|---|-----------|------|
| 1 | `scripts/monitor_tasks_selftest.py` | 修改（旧 PowerShell 自测→新 systemd 自测） |
| 2 | `虚拟团队/流转/交付-DS-DEV-019-清理selftest遗留-开发.md` | 新增（交付报告，含跑通输出） |

---

*PM 派单 · 2026-11-26 · DS-DEV-019*