# P1-2 · hold_wakeup.py 删除操作手册

> DS-DEV-330 · P1 收尾子任务 2 · PM 程序包（不执行删除）
> 目的：为 PM 提供 hold_wakeup.py 安全删除的标准操作程序。

## 一、删除前提条件

以下条件全部满足后方可执行删除：

| # | 前提条件 | 验证方法 | 状态 |
|---|---|---|---|
| 1 | wakeup.py 全量测试通过（干净基线 207 passed + 6 subtests 零失败；基线 = patch 后） | `.venv/bin/python -m pytest orchestrator/v1/tests -q`（目录口径：`orchestrator/v1/tests`；仓库根 `tests/` 是另一套 578 条，不可混用） | ✅ |
| 2 | advance_cron.sh 已上线且连续 7 天无告警 | `tail -7 /tmp/advance_cron.log` | 🔄 P1-3 待完成 |
| 3 | PM 确认删除（本单不自行删除） | PM 在台账留行确认 | ⏳ 待 PM |

## 二、删除对象

```
~/.orca/wb-sign-notify/hold_wakeup.py   # 现役唤醒脚本（待删除）
```

**不删除**：
- `~/.orca/wb-sign-notify/` 目录（可能含其他文件）
- `orchestrator/v1/wakeup.py`（替代者，已启用）
- `orchestrator/v1/state/hold/` 目录（wakeup.py 的扫描目标）

## 三、删除步骤

### 步骤 1：备份
```bash
cp ~/.orca/wb-sign-notify/hold_wakeup.py \
   ~/.orca/wb-sign-notify/hold_wakeup.py.bak.$(date +%Y%m%d%H%M%S)
```

### 步骤 2：确认无活跃进程
```bash
ps aux | grep -v grep | grep hold_wakeup
# 应无输出
```

### 步骤 3：执行删除
```bash
rm ~/.orca/wb-sign-notify/hold_wakeup.py
```

### 步骤 4：验证替代者正常
```bash
# 等待下一次 cron 触发（或手动）
bash /home/super/workbuddy/fusion-trade/scripts/advance_cron.sh
# 应 exit 0，无报错
```

### 步骤 5：台账留痕
在 `虚拟团队/05-台账.md` 末尾追加一行：
```
- hold_wakeup.py 删除（DS-DEV-330 P1-2），替代者 wakeup.py + advance_cron.sh，备份在同目录 .bak 文件
```

## 四、回滚方案

如需回滚：
```bash
cp ~/.orca/wb-sign-notify/hold_wakeup.py.bak.<timestamp> \
   ~/.orca/wb-sign-notify/hold_wakeup.py
```

## 五、风险评估

| 风险 | 概率 | 影响 | 缓解措施 |
|---|---|---|---|
| 删除后 wakeup.py 异常 | 低 | 中 | 前提条件 1 确保测试通过；步骤 4 验证 |
| advance_cron.sh 未就绪 | 中 | 高 | 前提条件 2 确保 7 天无告警 |
| 其他脚本依赖 hold_wakeup.py | 低 | 中 | 代码检索确认：全仓库 0 引用 |

## 六、参考文档

- 等价性对照表：`虚拟团队/流转/P1-2-hold_wakeup↔wakeup-equivalence.md`
- wakeup.py 源码：`orchestrator/v1/wakeup.py`
- advance_cron.sh 源码：`scripts/advance_cron.sh`