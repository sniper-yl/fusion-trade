# FusionTrader · 入口

> 本文件只做指路，不放内容。**唯一权威清单见 `AGENTS.md`**。

| 想知道什么 | 读哪里 |
|---|---|
| 路径约定 / 硬规矩 / 禁止事项 | `AGENTS.md` |
| 文档地图（哪份文档管什么） | `虚拟团队/文档地图.md` |
| 现在在办什么、卡在哪 | `虚拟团队/流转/00-任务闭环索引.md` 的 `## 主体任务表`（看「状态」列） |
| 裁决依据、历史结论 | `虚拟团队/05-台账.md`（约 7.2 万行，**必须 tail 或用任务号 grep，禁止整读**） |
| 现行数据口径结论 | `虚拟团队/决策与口径台账.md` |
| 数据底座实现细节 | `虚拟团队/流转/说明书-数据底座基线-架构.md` |
| 角色定义（源） | `虚拟团队/agents/*.md`（改完必须跑 `scripts/sync_agents.sh`） |

## 三个容易踩的坑

1. 根目录 `05-台账.md.陈旧副本-禁读` 是 11-24 的停更副本，**不要读、不要引用**。真台账在 `虚拟团队/05-台账.md`。
2. 索引文件**没有 §一 / §二 章节**，实际结构是 `## 主体任务表` + 若干 `## 变更记录` 追加块。
3. 通达信行情只有 Windows 能下载，Ubuntu 上是同步进来的副本；同步没做时 dsde155 会 skipped，不是故障。

## 常用命令

```bash
.venv/bin/python scripts/dsde155/dsde155_main.py --once   # 日线增量入库（等价 timer）
.venv/bin/python scripts/dsde155/gen_code_set.py          # 重建代码集缓存（迁移/新环境必跑）
./scripts/sync_agents.sh                                  # 角色定义改完后同步
systemctl list-timers fusiontrader-dsde155.timer          # 看定时任务
```
