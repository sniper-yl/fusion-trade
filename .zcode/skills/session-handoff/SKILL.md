---
name: session-handoff
description: >
长会话 78~80 轮自动交接工具：当编程会话接近 78~80 轮或上下文接近 180K~200K tokens 时，
自动整理项目进度与下一步指令写入 HANDOFF.md，并提示用户开启新会话无缝续接，
避开 100 次调用上限与 250K 输入上下文上限。
---
# 78~80 轮自动交接 Skill
## 何时触发
在任意持续编程、调试或重构会话中，只要满足以下任意一条，即立刻进入交接流程：
1. 当前会话累计助手/工具调用已达到 **78~80 轮**；
2. 当前会话输入上下文已明显膨胀（自估接近 **180K~200K tokens**，或读入大量长日志/大文件）；
3. 用户主动要求「整理交接」「准备换新会话」。
## 执行步骤
1. **安全收尾**：先结束手头正在编辑的单个文件或当前验证命令，确保不留半截破坏语法的修改。
2. **写入 `HANDOFF.md`**：在项目根目录创建或覆盖 `HANDOFF.md`，内容必须简洁、具体、可直接接棒：
```markdown
# 任务交接单（HANDOFF）
## 1. 任务目标与验收口径
- 目标：...
- 验收标准：...
## 2. 已完成改动
- `path/to/fileA`：...
- `path/to/fileB`：...
## 3. 已验证状态
- 已运行命令：`...`
- 当前结果：通过 / 剩余失败点如下...
## 4. 下一步立刻执行
1. ...
2. ...
## 5. 关键约束与已排雷事项
- 不要修改 ...
- 已排除假设 ...
```
3. **零敏感信息复查**：确认 `HANDOFF.md` 不包含任何真实密钥、Token、密码或个人隐私。
4. **提示新开会话**：向用户发出明确提示，说明已落盘 `HANDOFF.md`，请新开会话并发送：
`请阅读项目根目录的 HANDOFF.md，核对当前代码与进度后继续未完成任务。`
## 新会话接棒步骤
1. 先读取 `HANDOFF.md`，了解目标、已完成文件与下一步指令；
2. 仅按需检查相关文件与 `git status`，不要重做已完成且已验证的工作；
3. 按第 4 节顺序继续执行，直到全部验收通过。

## 机制说明（项目落地补充）
- 本文件放在项目既有 skill 目录 `.zcode/skills/session-handoff/`（与 `ssflow-role` 同级），并由 `AGENTS.md` §〇「长会话交接（补充硬触发）」挂接。
- **轮次触发已机械落地**：`.zcode/config.json` 配置 ZCode `UserPromptSubmit` 钩子（`.zcode/skills/session-handoff/scripts/session_handoff_hook.py`），每次用户提交前读取会话 transcript 统计助手轮次，命中 78 轮 / 跨日 / 用户主动要求交接时通过 stdout `additionalContext` 注入本交接流程；transcript 不可用时退回按用户提交次数估算。
- **零敏感信息有机械闸门**：`PreToolUse`（`Write|Edit`）钩子（`.zcode/skills/session-handoff/scripts/handoff_secret_guard.py`）扫描 `HANDOFF.md` 写入内容，命中明文密码/Token/私钥/URL 内联凭据时直接拒绝工具调用。
- **token 量阈值仍非自动计数**：180K~200K tokens 没有对应 hook 事件，靠模型自估或用户提醒触发；工作区钩子须在 ZCode「设置 → 钩子」点一次「信任」，修改配置或脚本后需新开会话或 `/reload`。
- 零敏感信息要求尤其适用于本项目：不得从脚本、台账或日志复制密码、Token、私钥到 `HANDOFF.md`。
