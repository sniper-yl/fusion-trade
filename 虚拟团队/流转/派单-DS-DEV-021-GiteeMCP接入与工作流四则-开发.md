# 派单：DS-DEV-021 · Gitee MCP 接入 ZCode + 提交/PR 工作流四则

> **单号**：DS-DEV-021　**索引**：#435　**台账回合**：PM-600
> **派发角色**：PM　**承接角色**：**开发（工程师）**
> **任务性质**：工具链配置 + 工作流定则（协调线 PM 结案）
> **立单时间**：2026-11-26　**优先级**：P1
>
> **背景**：PM-598 已判定 ZCode=Ubuntu 本机安装并装讫 github 插件——但本仓库 remote 是 **Gitee**（`git@gitee.com:partnerly-bond/fusion-trade.git`），github 插件不覆盖 Gitee 操作。用户派单指令：接入 Gitee MCP 并把提交/PR 纳入 PM 工作流。**执行角色=开发，PM 只派发登记，不动手配置。**

---

## §零 必读（按序）
1. `~/handoff/ZCode接手交接卡-2026-11-26.md`（注意 §十 PM-598 终态补录：本机安装判定/插件清单/MCP 约定）
2. `虚拟团队/文档地图.md`
3. 本派单正文

## §一 步骤一 · 实例类型确认（先确认再配置，禁止猜）

已有事实起点（PM 只读核得）：`git remote -v` → host=`gitee.com`（公有云域名特征）。**但须以 HTTP 证据定案**：
- 公有云探针：`https://gitee.com/api/v5/repos/partnerly-bond/fusion-trade`（返回仓库 JSON=公有云坐实）
- 企业版探针：`https://api.gitee.com/mcp` 与 `https://enterprise.gitee.com` 类域名行为对照
- 结论二选一：**公有云 → Remote MCP `https://api.gitee.com/mcp`**；**企业版实例 → `mcp-gitee-ent`**
- 留证：探针命令 + 响应摘要（脱敏）写任务单

## §二 步骤二 · ZCode 添加 Gitee MCP
- 类型：**HTTP**；URL=§一 确认所得；Authorization=**Gitee 私人令牌**
- **令牌铁律（事故级红线）**：只允许存 ZCode 敏感配置项（credentials/密文配置面）或环境变量；**严禁写入仓库任何被 git 跟踪的文件**——特别注意：项目 `.mcp.json` **已在 git 内**（PM-598 建），Gitee MCP 及其 auth **不得进该文件**；若 ZCode 支持项目级不跟踪配置（如 `.zcode/settings.local.json` 或用户级 `~/.zcode` 面），用之，并在任务单写明存放位置路径
- 提交前自检：`git grep -i "access_token\|private_token\|gitee.*token"` 零命中（在任务单贴输出）

## §三 步骤三 · 连通性验证（只读两动作）
1. 读一次仓库信息（repo detail）
2. 列一次 PR + 一次 Issue
两次工具调用的请求与响应摘要入任务单；任一失败 → 停手报 PM，不得绕道（如改用裸 curl+令牌硬编）。

## §四 步骤四 · 提交/PR 工作流四则（结论落文档）
定清并写入**交接卡 §十一**（或 `虚拟团队/流转/工作流-Gitee提交PR四则.md`，二选一，任务单注明）：
1. **什么改动必须提交**：与既有铁律对齐——协调线结案件（派单/交付/台账/索引）+ 经 PM 核验的角色交付物；`data/`、`config/*_connector.json`、**一切令牌** 永不入库
2. **什么时机开 PR**：**现行工作流是主线直推（公共条款 §二：协调线 PM 手动 commit+push origin master）**——如需引入 PR，属流程变更，给出提案与迁移步骤，**先报用户批准再改**，不得擅自把仓库切到 PR-only
3. **谁审批**：现状=PM（协调线）/守门人（策略线）人工核验后提交；若走 PR，审批人=同主体，**AI 会话一律不自批自合**
4. **什么情况下禁止自动 push**：常驻原则——**保留人工确认，本单不启用任何无人值守自动推送**（含 git hook、timer、MCP 定时动作）；此外工作区含未核验他人在办文件时禁整目录提交（禁 `add .`/`add -A` 铁律照守）
- 附注：PM-569 曾记 Windows post-commit 双端 push 撞号教训——写进"禁止自动 push"条目作依据。

## §五 步骤五 · 远程接入形态核查（大概率 N/A 但须验）
PM-598 已判定 ZCode=Ubuntu 本机安装（server active/Linger）——若确认如此，MCP 配置即本机生效，**无远端同步问题**；若开发实测发现存在 SSH/WSL 接入面（配置不同步），手动同步并**在目标面重新跑 §三 验证**。结论（"N/A 已核"或"已同步+复验记录"）写任务单。

## §六 交付物与回报
| # | 落点 | 内容 |
|---|---|---|
| 1 | `虚拟团队/流转/交付-DS-DEV-021-GiteeMCP接入与工作流四则-开发.md` | 实例类型证据、MCP 配置位（不含令牌值）、连通性两次调用记录、四则结论、§五 核查结论、令牌泄漏自检输出 |
| 2 | 交接卡 §十一 或工作流文件 | 四则定稿（PM-598 已开 §十，本单续 §十一） |

完成后回报 PM：**Gitee 实例类型 / MCP 连接方式 / 连通性验证结果 / 工作流四点结论 / 令牌存放位置（路径级描述，禁贴值）**。

## §七 硬边界
- ❌ 令牌任何形式进 git/仓库文件/台账/日志（自检命令必须贴输出）
- ❌ 不改生产库、不碰回滚基线库（mode=ro 惯例照守）
- ❌ 不启用无人值守 push/hook/timer；不 `add .`/`add -A`
- ❌ 不动角色定义（改者须 sync_agents，本单不涉及）；不判 gate、不触 OOS、不起子代理
- ❌ 流程变更（PR-only）只出提案，用户批准前不落地

## §八 后续流程
开发交付 → PM 亲验（连通性复跑一次 + 全仓令牌泄漏扫描 + 四则文档核读）→ 工具链配置类无业务代码/库变更，**免 R11**（沿 DS-DE-206/PM-598 先例，PM 亲验替代，向用户说明）。

---

*PM 派单 · 2026-11-26 · DS-DEV-021*
---

## §尾活修订注记（2026-11-26 PM-606 用户征询、PM 决定；R7 只增不改，覆盖 §八? 无——本追加为准）

原尾活"二选一（environment.d / systemd override）由开发择安全者"已定案，修订为明确路线：

1. **令牌轮换先行**：用户在 Gitee 网页重新生成私人令牌（最小 scope：repo 读写即可），旧值作废。
2. **注入链定为 systemd user override**：`systemctl --user edit com.zhipu.zcode.server.<id>.service` 加 `Environment=GITEE_TOKEN=<新值>`，drop-in 文件 `chmod 600`；**不用 environment.d**（广播面大）。
3. **副本收敛**：删除 `~/.bashrc` L127 的明文 export（早退块后本就无效，留之只有风险）；`~/.zcode/v2/credentials.json` 的 `gitee:private_token` 更新为新值（若 ZCode 原生引用该键则保留，纯冗余则报告说明后移除）。最终令牌明文仅存 drop-in（+credentials 视机制）。
4. **新会话实测**：重启 server（`systemctl --user restart` 或等自愈）→ 新会话经 gitee MCP 实读一次仓库信息贴结果（脱敏）→ 结案。回报仍禁贴任何令牌值。

其余原派单条款（连通/四则/红线）不变。
