# 任务单：PM-598 · ZCode 扩展能力配置（运维/工具链）

> **性质**：ZCode 环境配置（非 DS/SL 业务线，沿 PM-570/571 工具链先例走 PM 段）
> **执行**：本会话（运维/工具链执行人授权）　**完成时间**：2026-11-26 10:5x
> **安全声明**：全程未写生产库（mode=ro + 白名单双保险实测）、未碰回滚基线库（`data/fusiontrader.db.污染版-20261126`、`data/dsde199/*.db` 零访问）

## 一、部署方式判定：**Ubuntu 本机安装**
- `com.zhipu.zcode.server.c8e479cd.service` = loaded/active/running（Linger=yes）
- 二进制 linux-x64（`~/.zcode/server/releases/4.0.0-linux-x64-*`），配置家 `~/.zcode/` 在本机
- **结论**：技能/MCP/插件一律配本机 `~/.zcode`，无跨机同步需求（此前"Windows 远程工作区"口径已由 ZCode 服务端接管取代，交接卡终版 §一同源）

## 二、插件/MCP 现状与动作
| 项 | 状态 | 动作 |
|---|---|---|
| 同花顺官方（hexin 5 个 HTTP MCP：A股/全球股/指数/基金/债券）| **已装**（11-25 09:38，v0.1.0）| 无需安装 ✓ |
| wind | 已装（v0.1.0）| — |
| **github** | **本单安装 v0.1.4** | zip 下载 sha256=`cf6b8993…dc8fe` 匹配→解压剥层对齐→清单原子更新（备份 `installed_plugins.json.bak-pm598`）；清单现载 wind+hexin+github 3 条 ✓ |
| SQLite MCP | **本单新建** | 零依赖 stdio 服务器（无 npx/uvx/mcp 包环境下的自研路线）|
| dataviz / horizon-dashboard | ⛔ **阻塞：全盘无源** | 市场 74 插件无此项、cache/home/仓库均无（含中文别名终搜）；需用户提供来源（zip/仓库路径）。近邻替代：市场有 `visualize`/`jupyter-notebook` 可候补，待拍板 |

## 三、SQLite 只读 MCP 配置与验证记录
- 落点：`scripts/zcode_sqlite_ro_mcp.py`（stdlib only）+ 项目 `.mcp.json`（`fusiontrader-sqlite-ro`，FT_MCP_DB=data/fusiontrader.db，MAX_ROWS=500）
- 安全三层：①sqlite URI `mode=ro` 物理拒写 ②动词白名单 SELECT/WITH/EXPLAIN/PRAGMA ③单语句禁分号 + 500 行帽 + 墙钟超时中断（progress handler 实测拦不住纯扫表 [1426万行 count 仅 1.9s]→改 `con.interrupt()` 看门狗）
- **协议级验证 8/8**：initialize ✓ tools/list ✓ SELECT/点查/PRAGMA/WITH 放行 ✓ UPDATE/INSERT/DDL/多语句注入 拒绝 ✓ 递归CTE 10s 中断 ✓
- 物理兜底独立复测：绕过白名单直发 UPDATE → `attempt to write a readonly database` ✓
- 测试前后主库 mtime 不变（02:38:30=dsde202 合法写入时刻，非本单产生）
- **生效条件**：新开会话加载（当前会话不热载，属客户端行为，已如实登记）

## 四、事故与修正留痕
1. 首轮验证对 1426 万行表跑 `count(*)+max(trade_date)` 触发长扫挂起（分钟库禁全扫教训在主库同样适用）→ 工具 description 已加大表提示 + 超时看门狗；后续所有面向该 MCP 的用法约定：**带索引点查/加 LIMIT**。
2. 本单曾被 DS-QA-115/AR-063 事务两次中断，github 清单更新悬空约 40 分钟（无害半态：zip 就位、清单未动）——本轮补完。

## 五、结论
四项任务：①部署判定 ✅ ②SQLite MCP ✅（8/8 验证）③github+同花顺 ✅（同花顺原已装）④dataviz/horizon ⛔ 无源阻塞（待用户提供来源或批准用 visualize 候补）。
