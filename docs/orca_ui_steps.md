# Orca 界面配置步骤 · 任务单流转编排落地

> **日期**：2026-12-07｜**依据**：从 Orca UI 组件源码提取的真实字段名（`BotSettingsView` / `AutomationsPage` / `bot-automation-when` / `AutomationBotEventsField`）
> **说明**：字段名是组件源码里的英文 key，界面实际显示可能是中文（i18n）。步骤按「功能 → 界面字段」描述，以界面实际为准。

---

## 第 0 步：前提（已完成）

- 项目 `fusion-trade` 已加入 Orca（路径 `/home/super/workbuddy/fusion-trade`）；
- 三个执行体已接 magpie：OpenCode / Kimi / OpenClaw（实跑验证通过）；
- `orchestrator/v1/orchestrator.py` CLI 实测可跑（`selfcheck` / `board` 通过）。

---

## 第 1 步：建 7 个 bot（对应 7 角色）

入口：**主界面 → Bot 区域 → 「新建 / 添加 Bot」**（模板对话框 `BotTemplatesDialog`，可选 `Blank bot` 或 `Use template`）。

每个 bot 填：

| 字段 | 填什么 |
|---|---|
| **Bot name** | 角色名，如 `FusionTrader-PM` |
| **Agent**（绑定执行体） | 选已接 magpie 的：`OpenCode` / `Kimi` / `OpenClaw` |
| **Instructions**（系统提示词） | 会话启动模板（AGENTS.md 第〇节），替换 `<角色>`（见文末附录） |
| **Schedule** | 暂不填（advance 用独立 automation，见第 2 步） |
| **Skills / Tools** | 保持默认（执行体自带） |
| **Permissions** | 视需要，建议先默认 |

7 个 bot 对应：

| Bot 名 | 角色 | Instructions 里的 `<角色>` |
|---|---|---|
| `FusionTrader-PM` | 项目经理(兼产品) | `PM` |
| `FusionTrader-Arch` | 架构 | `架构` |
| `FusionTrader-GK` | 策略线守门人 | `守门人` |
| `FusionTrader-DE` | 数据工程 | `数据工程` |
| `FusionTrader-Dev` | 开发 | `开发` |
| `FusionTrader-QA` | 测试/质量 | `测试质量` |
| `FusionTrader-Sup` | 外部监督者(按需) | `监督者` |

> 每个 bot 的 Instructions 用会话启动模板，模板在 AGENTS.md 第〇节。粘贴时把 `<角色>` 换成上表对应值。

---

## 第 2 步：配 1 个「advance 触发器」automation

入口：**主界面 → Automations（自动化）→ 「Create automation / 新建自动化」**。

| 字段 | 填什么 |
|---|---|
| **Automation name** | `FusionTrader-Advance` |
| **Choose an automation agent** | 选一个能跑命令行的执行体（`OpenCode` 等） |
| **Select bot or project** | 选 `FusionTrader-PM`（或专门的 advance bot） |
| **Automation actions → Prompt** | `执行: python3 /home/super/workbuddy/fusion-trade/orchestrator/v1/orchestrator.py advance` |
| **Schedule** | 定时：`Every 5–15 minutes`（或 `Custom cron`：`*/10 * * * *`） |
| **Choose automation host** | 选 80（`super-VM`） |
| **Enabled** | 开 |

> **机制**：automation 到点触发 → 向选中的 bot 发 Prompt → bot 执行 `advance`。
> **为什么高频安全**：`advance` 幂等、空转不报错、签字闸门拒推、DONE 只校验、三源不一致自动 hold。

---

## 第 3 步：验证

1. **手动触发一次**：在 Automations 里点该 automation 的「运行一次」；
2. **看结果**：bot 会话里应出现 `advance` 输出（`✅ 对齐索引…` / `🖊 未签字…` / `📨 已投 PENDING…` / `⛔ 三源不一致…`）；
3. **看板核对**：跑 `orchestrator.py board`，确认状态变化符合预期；
4. **造 hold 单**：挑一个未签字的单，确认 advance 拒推（`🖊 await_sign`），验证闸门。

---

## 第 4 步：打通 bot 间派单（可选，进阶）

- PM bot 派单 → 用 Orca 的「向 bot 发消息」功能，发任务单给对应角色 bot；
- 角色 bot 收到 → 执行 → 落 DONE → advance 自动推进；
- 推进后结果 → 通知下一个角色 bot。

---

## 附录：会话启动模板（Instructions 内容）

```
你是 FusionTrader 的 <角色>。
工作区 = 仓库根 /home/super/workbuddy/fusion-trade，路径相对仓库根，禁止到仓库外读写。
开工第一件事，按顺序读完再答，这些是唯一权威、本提示词只是索引：
  1. AGENTS.md（正文末尾 R7 更正注记口径优先于正文）
  2. 虚拟团队/纲领/00-术语表.md
  3. 虚拟团队/纲领/01-状态与流程定义.md
  4. 虚拟团队/纲领/05-公共条款.md
  5. 虚拟团队/agents/<角色>.md（你的完整角色定义）
  6. 虚拟团队/流转/00-任务闭环索引.md 两块任务表
  7. 虚拟团队/05-台账.md 最近 3 回合（tail，禁止整读 4.4MB）
  8. 校验纲领版本：cd 虚拟团队/纲领 && sha256sum *.md，与 虚拟团队/纲领/VERSION.md 指纹清单比对。
```

---

## 已知边界（如实说明）

1. **界面文案**：我提取的是组件源码里的字段 key（英文），界面实际渲染可能是中文（i18n）。步骤按功能+字段描述，**以界面实际显示为准**；
2. **automation 的「执行命令」是通过 Prompt 让 bot 跑**，不是 Orca 直接调度命令——所以 bot 的执行体必须有命令行能力（OpenCode 有）；
3. **Schedule 也可在 bot 设置里配**（`bots.settingsView.schedule`），但推荐用独立 automation（更清晰、可控、可审计）。
