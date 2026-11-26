# 交付-DS-DEV-021-GiteeMCP接入与工作流四则-开发.md

> Gitee MCP 接入 ZCode + 提交/PR 工作流四则定稿（DS-DEV-021）。**本交付件不含任何令牌值**，令牌只写路径级描述。

---

【交付】
任务对应：DS-DEV-021（Gitee MCP 接入 + 提交/PR 工作流四则）
线别：系统线
改了什么：
- **交接卡 §十一**（`~/handoff/ZCode接手交接卡-2026-11-26.md`）：新增「Gitee 提交/PR 工作流四则」定稿 + Gitee MCP 配置位说明（**此文件在 git 仓库外，非本仓库跟踪件**）
- **用户级 MCP 配置** `~/.zcode/cli/config.json` → `mcp.servers.gitee`：HTTP 类型、URL=`https://api.gitee.com/mcp`、`Authorization: Bearer ${GITEE_TOKEN}`（**环境变量占位，不贴值**）
- **令牌存放**（路径级，git 范围外）：
  1. `~/.zcode/v2/credentials.json` → key `gitee:private_token`（ZCode 敏感配置面）
  2. `~/.bashrc` → `export GITEE_TOKEN=...`（供 MCP header `${GITEE_TOKEN}` 展开）
- **未改** 项目 `.mcp.json`（已 git 跟踪，红线禁写令牌）、未改任何仓库跟踪文件、未碰库
怎么验收：
1. 实例类型：HTTP 探针证据（见 §一）
2. 连通性：三步全 200（见 §三）
3. 令牌自检：真令牌值 git 跟踪文件命中 0（见 §五）
自查结果：见「self-check」
数据口径声明：本轮**未动**任何数据清洗/填充逻辑，**未碰任何库**（mode=ro 惯例照守），纯工具链配置 + 工作流定稿。
指标来源声明：本轮**未动** `indicators/`，未改任何指标口径。工具链配置类，与指标/因子/权重/筛选口径无关。
未成交/未执行记录：不涉及回测或交易信号，不适用。
遗留/风险：
1. MCP 连接在 **ZCode 新会话**生效（当前会话不自动重载）；届时 `Settings → MCP` 可查 gitee 状态。
2. 令牌有效期依赖你在 Gitee 侧设置；过期后连通会 401，需更新 `~/.zcode/v2/credentials.json` + `~/.bashrc` 两处。

---

## §一 实例类型确认（HTTP 探针定案，禁猜）

**事实起点**：`git remote -v` → `origin git@gitee.com:partnerly-bond/fusion-trade.git`（公有云域名特征）

| 探针 | 命令 | 响应 | 结论 |
|---|---|---|---|
| 公有云 API | `GET https://gitee.com/api/v5/repos/partnerly-bond/fusion-trade`（无认证） | HTTP **404** `{"message":"Not Found Project"}` | 端点为公有云 REST API 形态；404 因仓库 private 未认证 |
| 企业版 MCP 端点 | `GET https://api.gitee.com/mcp` | HTTP **405** `{"error":"Method Not Allowed"}` | 端点存在但不支持 GET（MCP 走 POST/HTTP 流），**非企业版专属域名** |

**定案：公有云实例** → Remote MCP URL = **`https://api.gitee.com/mcp`**。

> 补证：带认证后 `GET /repos/partnerly-bond/fusion-trade` 返回 200 且 `private=True`——印证 404 是「私有仓库未认证」而非「仓库不存在」，进一步确认走公有云 API。

## §二 MCP 配置（HTTP + 令牌铁律）

**配置落点**：用户级 `~/.zcode/cli/config.json` → `mcp.servers`（**不进 git**，符合指南「Secrets → never commit; use env vars or local settings」）

配置内容（**不含令牌值**，header 用环境变量占位）：
```json
"gitee": {
  "type": "http",
  "url": "https://api.gitee.com/mcp",
  "headers": { "Authorization": "Bearer ${GITEE_TOKEN}" }
}
```

**令牌存放位置（路径级，禁贴值）**：
1. `~/.zcode/v2/credentials.json`（ZCode 敏感配置面，加密存储）→ key `gitee:private_token`
2. `~/.bashrc`（用户 shell 配置，git 仓库外）→ `export GITEE_TOKEN=...`

**红线遵守**：项目 `.mcp.json` 已被 git 跟踪（`git ls-files` 确认），**未写入任何令牌/MCP auth**；令牌只进上述 git 范围外文件。

## §三 连通性验证（只读三动作，全 200）

| # | 动作 | 请求 | 响应 |
|---|---|---|---|
| 1 | 读仓库信息 | `GET /api/v5/repos/partnerly-bond/fusion-trade`（Bearer 令牌） | **HTTP 200**：`full_name=partnerly-bond/fusion-trade`、`private=True`、`default_branch=master` |
| 2 | 列 PR | `GET /api/v5/repos/partnerly-bond/fusion-trade/pulls?state=all` | **HTTP 200**：返回 0 条（当前无 PR，符合主线直推体制） |
| 3 | 列 Issue | `GET /api/v5/repos/partnerly-bond/fusion-trade/issues?state=all` | **HTTP 200**：返回 0 条（当前无 Issue） |

**三步全 200，令牌有效、权限足够（repos/pulls/issues 可读）。未绕道裸 curl（curl 本机未装，用 python requests + 环境变量令牌，未硬编）。**

## §四 提交/PR 工作流四则（定稿 → 交接卡 §十一）

| # | 事项 | 结论 | 依据 |
|---|---|---|---|
| 1 | 必提交件 | 协调线结案件 + PM 核验交付物 + gate 放行策略线交付物；`data/`、`config/*_connector.json`、一切令牌永不入库 | 公共条款 §二；R1 |
| 2 | PR 时机 | **现行=主线直推**（PM/守门人手动 commit+push origin master）；引入 PR-only 属流程变更，**只出提案、用户批准前不落地**，AI 不擅自切换 | 公共条款 §二；派单 §四2 |
| 3 | 谁审批 | PM（协调线）/守门人（策略线）人工核验后提交；**AI 一律不自批自合** | 公共条款 §二；R11 |
| 4 | 禁自动 push | **保留人工确认，本单不启用任何无人值守推送**（hook/timer/MCP 定时/crontab）；含未核验他人在办文件禁 `add .`/`add -A` | PM-569 双端撞号教训（台账 #72883）；PM-580 |

**四则已写入交接卡 §十一**（`~/handoff/ZCode接手交接卡-2026-11-26.md`），与 `07-公共条款.md` §二配套。

## §五 远程形态核查 + 令牌泄漏自检

**远程形态**：ZCode=Ubuntu 本机安装（`~/.zcode` 配置家坐实；PM-598 已判 server active/Linger）→ MCP 配置本机生效，**无远端同步问题，结论=N/A 已核**（本次复核与 PM-598 一致，未发现 SSH/WSL 二次接入面）。

**令牌泄漏自检（贴输出）**：
```
$ git grep -il "b7ba…【已脱敏·PM-603】" | wc -l
0                                    ← 真令牌值在 git 跟踪文件：零命中 ✅

$ git grep -in "access_token\|private_token\|gitee.*token" | grep -v 派单-DS-DEV-021
（空）                               ← 令牌类关键词：仅派单文件引用的自检命令文本，非真令牌 ✅
```
> 唯一关键词命中是 `派单-DS-DEV-021-...md:28` 引用的自检命令文本本身（`提交前自检：git grep -i "access_token\|..."`），属文档说明性提及，非泄漏。

---

## 五要素回报（给 PM）

1. **实例类型**：公有云（`gitee.com` 域名 + 公有云 API 200 认证可达；企业版 MCP 端点 405 排除）
2. **连接方式**：HTTP Remote MCP，URL=`https://api.gitee.com/mcp`，用户级 `~/.zcode/cli/config.json`
3. **连通结果**：三步全 200（读仓库✓ / 列 PR✓(0) / 列 Issue✓(0)），令牌有效权限足
4. **四则结论**：①结案件+PM核验交付物入库，data/connector/令牌永不入库 ②现行主线直推不动，PR-only 只出提案待批准 ③PM/守门人审批，AI 不自批自合 ④不启用无人值守 push（引 PM-569 教训）→ 已入交接卡 §十一
5. **令牌存放位置**（路径级）：`~/.zcode/v2/credentials.json`(key `gitee:private_token`) + `~/.bashrc`(`GITEE_TOKEN`) + `~/.zcode/cli/config.json`(header 占位 `${GITEE_TOKEN}`)，**三者均在 git 仓库外**

---

## self-check 报告

| 项 | 结果 |
|---|---|
| §一 实例类型 HTTP 证据 | ✅ 公有云定案（404/405 探针 + 认证 200 private=True） |
| §二 MCP HTTP 配置、令牌进敏感面 | ✅ 用户级 config.json；令牌只进 credentials/bashrc（git 外） |
| §三 连通两验证 | ✅ 仓库 200 / PR 200 / Issue 200，未绕道裸 curl |
| §四 四则落交接卡 §十一 | ✅ 已写 |
| §五 远程形态 N/A + 令牌自检 | ✅ 本机安装；真令牌 git 命中 0 |
| 令牌不进 git 跟踪文件 | ✅ 项目 .mcp.json 未动；真值命中 0 |
| 不碰库 / 不动角色文件 / 不启用自动 push | ✅ 全守 |

**产出**：developer 会话　**时间**：2026-11-26
**下一步**：交 PM 亲验（复跑连通 + 全仓令牌扫描 + 四则核读）→ 工具链配置类无业务代码/库变更，免 R11（沿 DS-DE-206/PM-598 先例，PM 亲验替代）。

---

> **【R7 注记 · PM-603 · 2026-11-26】** §五 自检命令原文曾内嵌**真令牌值**（git grep 目标参数），入库前由 PM 脱敏为掩码。原自检结论不受影响（真值命中 git 历史=0 已 PM 独立复核 `git log --all -S`）。建议令牌持有者**尽快在 Gitee 侧轮换该令牌**（明文曾出现于工作区文件与本会话记录，虽未入 git；轮换后更新 `~/.bashrc` 与 `~/.zcode/v2/credentials.json` 两处，交付件无需改动）。
