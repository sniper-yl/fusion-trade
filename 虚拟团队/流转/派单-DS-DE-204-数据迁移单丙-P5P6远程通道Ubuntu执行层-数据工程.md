# 派单：DS-DE-201 · 数据迁移单丙：P5-P6 远程通道 + Ubuntu 执行层重建 → 数据工程

> **单号**：DS-DE-204（原 DS-DE-201，因编号撞复权回补收尾单，2026-11-26 PM-580 改号）
> **索引**：#412
> **台账回合**：PM-565（DE 段当前最大 200→201，PM 段当前最大 564→565）
> **派发角色**：项目经理（PM）　**承接角色**：数据工程（真独立会话，非 PM/架构/开发/测试自兼、非子代理）
> **任务性质**：新派数据工程单（P5-P6：SSHFS 远程挂载通道 + Ubuntu 执行层重建）
> **立单时间**：2026-11-25 14:15
> **优先级**：P1

---

## §零 前置状态核实确认

- [ ] 白名单检查通过
- [ ] 索引实行已读，状态确认：主表新增行 #412，依赖单甲结案
- [ ] 台账最新回合已读，关键记录：PM-563（单甲结案）
- [ ] 三源一致性确认：☑ 一致
- [ ] **派单人确认**：我已完成上述所有核查，确认三源一致，同意派单。
- [ ] **派单人/时间**：PM / 2026-11-25 14:15

---

## §一 任务目标

**一句话**：建立 Windows → Ubuntu 的 SSHFS 远程编辑通道（Z:），在 Ubuntu 落地所有执行层（systemd timer、cron、post-commit 钩子），确立 Ubuntu 为唯一主运行机的执行层。

**依赖**：依赖单甲 DS-DE-199 结案（数据已迁移并校验），与单乙 DS-DE-200 无依赖、可并行。

---

## §一 任务项

### P5 · 远程访问通道（WorkBuddy 编辑层）

#### 9.1 安装组件（Windows）

按顺序安装，两个都要：
1. **WinFsp** — https://winfsp.dev/rel/（选最新 `.msi`，默认选项）
2. **SSHFS-Win** — https://github.com/winfsp/sshfs-win/releases（选 `sshfs-win-x.x.x-x64.msi`）

装完重启一次资源管理器（或重启机器）。

#### 9.2 挂载（方式一推荐，最不容易出错）

资源管理器 → 右键"此电脑" → **映射网络驱动器** → 驱动器选 `Z:` → 文件夹填：
```
\\sshfs\kelvin@172.18.56.80\workbuddy\fusion-trade
```
勾选"登录时重新连接"，点完成。首次会提示输入 Ubuntu 密码。

> 路径含义：`\\sshfs\<用户>@<主机>\<相对 home 的路径>`。这里 `/home/kelvin/workbuddy/fusion-trade` 相对 home 即 `workbuddy\fusion-trade`。

#### 9.3 使用边界（必须写进会话规矩）

| 允许 | 禁止 |
|---|---|
| 编辑 `Z:/` 下的 `.py` `.md` `.yaml` `.json` 文本文件 | 在 `Z:/` 路径下执行 `python` / `git` / `sqlite3` |
| 用 WorkBuddy 读文件、写文档 | 从 Windows 打开 `Z:/data/*.db` |
| 通过 `ssh` 在 Ubuntu 执行命令 | 在挂载盘上跑 `git status`/`commit`（`.git` 小文件多，慢且易锁死） |

**标准做法**：文件编辑走 `Z:/`，所有执行走：
```bash
ssh kelvin@172.18.56.80 "cd ~/workbuddy/fusion-trade && <命令>"
```

> **违反后果**：SQLite 跨网络文件锁不可靠，可能报 `database is locked` 或**损坏库文件**。这是本手册中风险最高的一条。

---

### P6 · Ubuntu 执行层重建

Windows 侧永久停用后，这些必须在 Ubuntu 落地。**全部用 systemd timer / cron，不用 WorkBuddy 自动化**（后者绑图形会话，无人值守时不可靠）。

#### 10.1 post-commit 钩子（自动推送）

```bash
ssh kelvin@172.18.56.80 'bash -s' <<'REMOTE'
cd ~/workbuddy/fusion-trade
mkdir -p .git/hooks
cat > .git/hooks/post-commit <<'EOF'
#!/bin/sh
git push origin HEAD:master 2>/dev/null || echo "[post-commit] 推送失败，请检查网络或凭据"
EOF
chmod +x .git/hooks/post-commit
ls -l .git/hooks/post-commit
REMOTE
```

**验收**：`git commit --allow-empty -m "test: 验证钩子自动 push"` → 应看到 `[post-commit] 自动 push 成功`。

---

#### 10.2 每日数据入库（cron）

待 P2 完成后，链路为：Windows 通达信下载 → 推 Ubuntu → Ubuntu 定时入库。
cron 条目由数据工程单定义，**本手册只规定约束**：入库必须在数据传输完成后触发，不得用固定时间猜测。

---

#### 10.3 每小时 git 自动提交

按 `FusionTrader_开发流程规范.md` §⑥ 的 prompt 口径，改写为 cron：

```
17 * * * * cd /home/kelvin/workbuddy/fusion-trade && ./scripts/auto_commit.sh >> /var/log/ft_commit.log 2>&1
```

> 注意：脚本 `auto_commit.sh` 需按铁规④实现（已跟踪用 `add -u`，未跟踪逐个点名），不得用 `add -A`。若脚本不存在，由协调线单独出单编写，本单不含此内容。

---

#### 10.4 定时任务重挂（替代 Windows 计划任务）

在 **UOS 终端** 逐条执行：

```bash
# 4.1 RealtimePoll 常驻进程（systemd 服务）
cd ~/workbuddy/fusion-trade
source .venv/bin/activate
nohup python scripts/realtime_poll.py > ~/realtime_poll.log 2>&1 &
echo $! > ~/realtime_poll.pid
# 如需开机自启，写 systemd 服务（见下）

# 4.2 monitor_tasks / DSDE118 调度器（cron + systemd timer）
cat ~/workbuddy/fusion-trade/config/monitor_tasks.yaml
# 假设里面是 cron 表达式，如 "0 * * * *" 每小时

# 4.2.1 写 crontab（替代 Windows 计划任务 + PS 脚本）
crontab -l > ~/crontab.bak 2>/dev/null; true
(crontab -l 2>/dev/null; echo "0 * * * * cd ~/workbuddy/fusion-trade && source .venv/bin/activate && python scripts/monitor_tasks.py >> ~/monitor_tasks.log 2>&1") | crontab -
crontab -l

# 4.3 DSDE118 调度器补跑（systemd timer 替代 StartWhenAvailable）
sudo tee /etc/systemd/system/fusion-scheduler.service > /dev/null <<'EOF'
[Unit]
Description=FusionTrader 定时调度补跑
After=network.target

[Service]
Type=oneshot
WorkingDirectory=/home/kelvin/workbuddy/fusion-trade
ExecStart=/home/kelvin/workbuddy/fusion-trade/.venv/bin/python scripts/dsde118_disclosure_scheduler.py
User=kelvin
EOF

sudo tee /etc/systemd/system/fusion-scheduler.timer > /dev/null <<'EOF'
[Unit]
Description=每小时触发一次调度（替代 Windows StartWhenAvailable）
Requires=fusion-scheduler.service

[Timer]
OnCalendar=hourly
Persistent=true

[Install]
WantedBy=timers.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now fusion-scheduler.timer
systemctl list-timers --all | grep fusion
```

#### 4.4 RealtimePoll 开机自启（systemd 服务）

```bash
sudo tee /etc/systemd/system/fusion-realtimepoll.service > /dev/null <<'EOF'
[Unit]
Description=FusionTrader RealtimePoll 常驻
After=network.target

[Service]
Type=simple
WorkingDirectory=/home/kelvin/workbuddy/fusion-trade
ExecStart=/home/kelvin/workbuddy/fusion-trade/.venv/bin/python scripts/realtime_poll.py
Restart=always
RestartSec=10
User=kelvin
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now fusion-realtimepoll.service
systemctl status fusion-realtimepoll
```

---

## §三 验收门槛

| 判据 | pass/fail |
|---|---|
| WinFsp + SSHFS-Win 安装完成、资源管理器重启 | ☐ |
| Z: 挂载成功，`ls Z:/` 能看到 src/scripts/config/data | ☐ |
| 禁止项验证：`Z:/` 下不能执行 python/git/sqlite，`ssh` 执行正常 | ☐ |
| post-commit 钩子生效：空 commit 能触发自动 push 到 Gitee | ☐ |
| cron 条目已写入、下个整点触发 | ☐ |
| systemd timer/service 全部 active、下个整点触发 | ☐ |
| RealtimePoll systemd 服务 active、日志持续写入 | ☐ |

**全部 ☑ 即「验收通过=结案」**。

---

## §四 Git 结案提交锁定

| 字段 | 内容 |
|---|---|
| **① 归属线** | 协调线（结案人=PM） |
| **② 预取编号** | PM-565 |
| **③ 结案判据** | 挂载可读写；cron/timer 连续 2 次按时触发；post-commit 推送成功 |
| **④ 交付物边界** | 仅 `data/DS-DE-201/` 下的配置记录、验收截图 |

---

## §五 执行约束

1. **Z:/ 禁止执行 python/git/sqlite**（铁律 5）：仅作文本编辑、WorkBuddy 读写
2. **所有执行走 ssh**：`ssh kelvin@172.18.56.80 "cd ~/workbuddy/fusion-trade && <命令>"`
3. **不得**在挂载盘上跑 `git status`/`commit`（`.git` 小文件多，慢且易锁死）
4. **不得**改动 `/home/kelvin/tdx_data/new_tdx`（16.3G 通达信数据已校验，本次不涉及）
5. **systemd timer / cron 替代** WorkBuddy 自动化（无人值守时不可靠）

---

## §六 交付物与取证

| 产出 | 路径 |
|---|---|
| 配置记录（systemd unit、crontab 内容） | `data/DS-DE-201/配置记录.md` |
| 验收截图/命令输出 | `data/DS-DE-201/验收记录.txt` |
| 台账回合 | `虚拟团队/05-台账.md` 追加 PM-565 |
| 索引主表 | `虚拟团队/流转/00-任务闭环索引.md` 新增 #412 行 |

---

## §七 依赖与后续

- **前置依赖**：依赖单甲 DS-DE-199 结案（数据已迁移校验），与单乙 DS-DE-200 无依赖、可并行
- **后续**：迁移全部闭环，Windows 侧永久停用写入，Ubuntu 确立为唯一主运行机

---

*PM 派单 · 2026-11-25 14:15 · DS-DE-201*
---

## §修订注记（2026-11-26 PM-587 派单生效时追加，R7 只增不改，以下述为准）

**背景**：本单写于 11-25 14:15。11-26 已完成 Ubuntu 切换，P6 大部分已被其他回合实际覆盖，P5 假设失效。派单时逐项核实：

### 一、P6 Ubuntu 执行层现状（PM 11-26 亲验，非空白重建）
| 原件项 | 现状 | 覆盖来源 |
|---|---|---|
| 7 个 Windows 计划任务 → systemd | ✅ 已建成：2 常驻 service + 5 timer + dsde155 + de152，7 timer 全 enabled、NEXT 已排 | `scripts/systemd/install_all_units.sh`（PM-573/584/586），交接卡 §一 实测 |
| de152 监控 timer | ✅ 02:23 触发配置修复（OnBootSec=2min）、每 5min 实测、心跳误报已返工清零（QA-114 PASS_WITH_CAVEAT）| PM-581~586 |
| cron | Ubuntu crontab=0（有意为之，全走 systemd）| PM-569 |
| post-commit 钩子自动 push | ❌ **未做**，本单唯一净新增项之一（评估后启用或明确不做）| — |
| Windows 计划任务清理 | 9 个全 Disabled 保留未删（PM-569 留回切）；**P6 验收后清理动作属单乙/后续**，本单只登记状态 | — |

→ **P6 部分改为「对账验收单」**：逐项对照原验收判据（Z: 可读写→已改道 / timer 连续触发 / post-commit）给"已覆盖（附回合号）/ 未覆盖（做）/ 不采纳（记理由）"三态结论。

### 二、P5 SSHFS Z: 通道——前提失效，改为必要性评估
原 P5 目标"WorkBuddy 经 Z: 远程编辑 Ubuntu 文件"。现状：**编辑层已由 Ubuntu 侧 ZCode 直接承担**（角色会话全部在 Ubuntu 仓库），Windows 降级为下载机，SSHFS 的核心需求已不存在。
- 本单 P5 收缩为：写一份**必要性评估 + 处置建议**（推荐：不建，关闭 P5 子项），列 2 条仍需 Z: 的场景（若有）供用户拍板；若用户拍板"不建"，PM 以 R7 注记关闭 P5。
- 不再要求安装 WinFsp/SSHFS-Win（原 9.1/9.2 步骤**暂停执行**，留档不删）。

### 三、净执行项（本单实际要做的，就 2 件）
1. **post-commit 自动 push 评估与（若采纳）落地**：Ubuntu 侧仓库加 post-commit → `git push origin master`；须先核 PM-569 遗留的"双端 push 撞号"风险已随 Windows 停用消除；落地则附连续 2 次 commit 自动推送成功证据。不采纳则记理由。
2. **迁移三单（甲/乙/丙）总验收对账**：对照迁移手册 P0-P6 全阶段判据出「迁移工程收口报告」，逐项标注：已结案（附回合/索引号）/ 移交单乙 / 不采纳（理由）。报告交 PM 汇总后，迁移线整体闭环。

### 四、验收门槛修订
- 原"Z: 可读写"判据**取消**（P5 转评估）。
- 新判据：① P5 评估结论明确（建/不建 + 理由）；② post-commit 二选一落地（启用+2 次实推证据 / 不启用+理由）；③ 迁移收口报告覆盖 P0-P6 全项无"待定"。
- 零越权不变：不碰生产库业务数据、不动 Windows 计划任务（清理归单乙）、不判 gate、不触 OOS。

### 五、依赖与节奏
与单乙（DS-DE-203）无依赖可并行（原文结论仍成立）；本单净工作量小（评估+钩子+对账报告），建议 11-26 内完成。

---
*PM 修订 · 2026-11-26 · PM-587*
