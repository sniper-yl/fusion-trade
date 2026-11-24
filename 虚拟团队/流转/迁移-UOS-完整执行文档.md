# 迁移-UOS-完整执行文档（方案②：代码克隆 + data 全量同步）

> **版本**：2026-11-24 定版  
> **策略**：① 远端克隆代码 ② rsync 全量同步 data ③ 定时任务重挂 ④ WorkBuddy 自动化重建 ⑤ 通达信路径映射  
> **前置条件**：UOS 桌面版已装好、能 SSH 进去、Gitee 认证已配、磁盘 ≥ 80G 预留

---

## 0. 关键参数（先填，下文命令里直接引用）

| 参数               | 你的值                              | 说明                                 |
| ---------------- | -------------------------------- | ---------------------------------- |
| `UOS_IP`         | 172.18.56.80                     | 如 `192.168.1.100` 或公网 IP           |
| `UOS_USER`       | **super**                        | 如 `uos` / `kevin`                  |
| `UOS_PORT`       | **22**                           | SSH 端口，默认 22，改过填改后的                |
| `UOS_SSH_KEY`    | **~/.ssh/id_ed25519**            | 本机私钥路径（已在 Gitee 贴过公钥）              |
| `UOS_GITEE_AUTH` | **SSH / Token**                  | UOS 上用 SSH 免密还是 Access Token 克隆私有仓 |
| `REMOTE_WORKDIR` | `/home/super/FusionTrader`       | UOS 上的工作目录                         |
| `LOCAL_PROJECT`  | **D:/文档/WorkBuddy/FusionTrader** | 本机项目根目录                            |

你是 FusionTrader 的**数据工程**。

**任务文件**：`D:/文档/WorkBuddy/FusionTrader/虚拟团队/流转/诊断指令-SL-DE-094-R-DIAG-东财资金流续跑停止与失败根因诊断-数据工程.md`

**任务性质**：东财历史资金流续跑（SL-DE-094-R）**​停止空转 + 失败根因诊断**。当前续跑进程在空转——0 成功、688 行失败重试全为 curl 56/空响应（连续深市 `secid=0.` 票）。

**三步做**：①**立即停止**本采集进程，停止前把 `data/slde094/` 的 run_r_full.log / rate_limit_log.txt / checkpoint.json 复制到 `data/slde094/diag/` 留现场 ②**根因诊断**（三假设：A 域名被拦 / B secid 参数错 / C 频率限流），**只读探测、不批量重试、不重新起跑**，用对照实验取证（东财域名 vs baostock/腾讯对照组；sh.6 主板票 vs `0.` 前缀票）③给根因结论 + 后续选项建议，**不自行重启续跑**，等 PM/用户拍板。

**红线**：诊断只读、不写生产库、不造数；**只停本采集进程，不动其它在途任务**（DS-DE-155 同步、DS-DE-154 监控、SL-QA-063/064 复核一律不碰）；不起子代理；不为补齐开新管道（守门人已裁资金流只做展示、跑完即停）。

交付：`data/slde094/diag/` 取证 + 诊断结论报告 + 权威台账回合（写 `虚拟团队/05-台账.md`）。

> **填完后**，把下文所有 `${UOS_IP}` 等占位替换成你的值即可直接跑。

---

## 1. 本机预检（出发前 5 分钟）

```bash
# 1.1 确认本机 git 干净、已推最新
cd "${LOCAL_PROJECT}"
git status -s                     # 应无未提交改动，或已知改动已确认
git push origin master            # 确保远端最新

# 1.2 确认 rsync 可用（Git Bash 自带 / WSL / 单独装）
rsync --version                   # 看到版本号即可

# 1.3 确认能 SSH 免密到 UOS
ssh -p ${UOS_PORT} ${UOS_USER}@${UOS_IP} "echo OK"
# 输出 "OK" 即免密通；不通 → 先配 ssh-copy-id 或检查防火墙/端口映射

# 1.3 确认 UOS 上有 rsync（没有先装）
ssh -p ${UOS_PORT} ${UOS_USER}@${UOS_IP} "rsync --version || sudo apt update && sudo apt install -y rsync"
```

---

## 2. 远端 UOS：克隆代码（不含 data）

在 **UOS 终端** 执行（或本机 SSH 过去跑）：

```bash
# 2.1 建工作目录
mkdir -p ~/workbuddy && cd ~/workbuddy

# 2.2 克隆私有仓（需 UOS 上已配 Gitee SSH key，或用 Token）
# 方式 A：SSH 免密（推荐，UOS 上已 ssh-keygen + 公钥贴 Gitee）
git clone git@gitee.com:partnerly-bond/fusion-trade.git

# 方式 B：Access Token（若没配 SSH）
# git clone https://<你的Token>@gitee.com/partnerly-bond/fusion-trade.git

cd fusion-trade

# 2.3 装 Python 依赖（按你 requirements.txt 或现有环境）
# 建议用虚拟环境隔离
python3 -m venv .venv && source .venv/bin/activate
pip install --upgrade pip
# 如有 requirements.txt
[ -f requirements.txt ] && pip install -r requirements.txt
# 核心依赖（按台账/脚本实际 import 补）
pip install pytdx pandas numpy sqlite3  # sqlite3 标准库通常自带

# 2.4 web 端依赖（如有前端）
if [ -d web ]; then
  cd web && npm install && cd ..
fi

# 2.5 确认 .git/hooks/post-commit 存在（随仓库克隆下来）
ls -l .git/hooks/post-commit
# 应看到可执行脚本，含 "git push origin HEAD:master"
```

---

## 3. 本机 → UOS：data 全量同步（60G+，走 rsync 断点续传）

在 **本机 Git Bash / WSL** 执行（占位符已在 0 节填好）：

```bash
# 3.1 先做一次试运行，只列前 5 个大目录，确认路径对
rsync -avhnP --partial \
  "${LOCAL_PROJECT}/data/" \
  "${UOS_USER}@${UOS_IP}:${REMOTE_WORKDIR}/data/" \
  2>&1 | head -30

# 3.2 正式同步（-P 断点续传、--partial 保留未完成分片、-h 可读大小）
#     60G+ 建议分批或后台跑；中断可再跑同一条续传
rsync -avhP --partial \
  --exclude='*.tmp' --exclude='*.log' \
  "${LOCAL_PROJECT}/data/" \
  "${UOS_USER}@${UOS_IP}:${REMOTE_WORKDIR}/data/" \
  2>&1 | tee ~/rsync_data_$(date +%F_%H%M).log

# 3.3 同步完成后，远端核对总量
ssh -p ${UOS_PORT} ${UOS_USER}@${UOS_IP} \
  "du -sh ${REMOTE_WORKDIR}/data/ && du -sh ${REMOTE_WORKDIR}/data/*/ | sort -rh | head -10"
# 预期：总量 ~60G+，dsde118 ~42G、slde241/dsde117 各 ~19G 等
```

> **中断续传**：网络断了、杀进程了，**原命令再跑一次**即可续传（`-P` 作用）。

---

## 4. 远端：定时任务重挂（原 Windows 机制 → UOS/Linux 等价）

在 **UOS 终端** 逐条执行：

### 4.1 RealtimePoll 常驻进程（原 PID 22800 那个）

```bash
cd ${REMOTE_WORKDIR}
source .venv/bin/activate
# 找到启动脚本（按实际文件名）
nohup python scripts/realtime_poll.py > ~/realtime_poll.log 2>&1 &
echo $! > ~/realtime_poll.pid
# 如需开机自启，写 systemd 服务（见 4.4）
```

### 4.2 monitor_tasks / DSDE118 调度器（原 `register_monitor_task.ps1` → cron）

```bash
# 4.2.1 先看 monitor_tasks.yaml 里的定时表达式
cat ${REMOTE_WORKDIR}/config/monitor_tasks.yaml
# 假设里面是 cron 表达式，如 "0 * * * *" 每小时

# 4.2.2 写 crontab（替代 Windows 计划任务 + PS 脚本）
crontab -l > ~/crontab.bak 2>/dev/null; true
# 追加（按 yaml 里的表达式，示例每小时跑一次）
(crontab -l 2>/dev/null; echo "0 * * * * cd ${REMOTE_WORKDIR} && source .venv/bin/activate && python scripts/monitor_tasks.py >> ~/monitor_tasks.log 2>&1") | crontab -
# 验证
crontab -l
```

### 4.3 Windows 计划任务补跑（StartWhenAvailable / Kernel-Power 唤醒）→ systemd timer

```bash
# 建 systemd timer 替代“睡眠唤醒补跑”
sudo tee /etc/systemd/system/fusion-scheduler.service > /dev/null <<'EOF'
[Unit]
Description=FusionTrader 定时调度补跑
After=network.target

[Service]
Type=oneshot
WorkingDirectory=/home/${UOS_USER}/workbuddy/fusion-trade
ExecStart=/home/${UOS_USER}/workbuddy/fusion-trade/.venv/bin/python scripts/dsde118_disclosure_scheduler.py
User=${UOS_USER}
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

### 4.4 如需 RealtimePoll 开机自启，写 systemd 服务

```bash
sudo tee /etc/systemd/system/fusion-realtimepoll.service > /dev/null <<'EOF'
[Unit]
Description=FusionTrader RealtimePoll 常驻
After=network.target

[Service]
Type=simple
WorkingDirectory=/home/${UOS_USER}/workbuddy/fusion-trade
ExecStart=/home/${UOS_USER}/workbuddy/fusion-trade/.venv/bin/python scripts/realtime_poll.py
Restart=always
RestartSec=10
User=${UOS_USER}

[Install]
WantedBy=multi-user.target
EOF

sudo systemctl daemon-reload
sudo systemctl enable --now fusion-realtimepoll.service
systemctl status fusion-realtimepoll
```

> **原 `scripts/register_monitor_task.ps1`（PowerShell）已废弃**——它是 Windows 专用的，UOS 上用上述 cron + systemd 替代。

---

## 5. 通达信本地数据路径映射（关键：D:\new_tdx → UOS 路径）

原项目台账/脚本里写死 `D:\new_tdx`（Windows 路径），UOS 上**不存在**，必须做以下二选一：

### 方案 A（推荐）：远端也建通达信同构数据目录

```bash
# 5.1 UOS 上建同名目录结构（按原 D:\new_tdx 结构）
mkdir -p /home/${UOS_USER}/tdx_data/new_tdx

# 5.2 把本机 D:\new_tdx 下的 .day / .lc1 / .lc5 / .cw / gbbq 等文件 rsync 过来
rsync -avhP --partial \
  "/mnt/d/new_tdx/" \
  "${UOS_USER}@${UOS_IP}:/home/${UOS_USER}/tdx_data/new_tdx/"

# 5.3 改脚本里的硬编码路径（批量替换）
cd ${REMOTE_WORKDIR}
# 找所有写死 D:\new_tdx 或 D:/new_tdx 的 .py / .yaml
grep -r "D[:/\\\\]new_tdx" --include="*.py" --include="*.yaml" .
# 逐个改成 /home/${UOS_USER}/tdx_data/new_tdx
# 如：sed -i 's|D[:/\\\\]new_tdx|/home/${UOS_USER}/tdx_data/new_tdx|g' 脚本文件
```

### 方案 B：切到远端可达源（westock / iFinD / NeoData），不依赖本地通达信

```bash
# 若你已决定用 westock-mcp / iFinD / NeoData 作为主源
# 1) 在 .venv 里确保对应 connector 可用
# 2) 改配置/脚本里的数据源优先级，把 "tdx_local" 降级或删掉
# 3) 台账里的 "本地 D:\new_tdx 主源" 条目标为 "迁移后已切源"
```

> **建议先走方案 A**（保留现有通达信数据逻辑最稳），后续再逐步切源。

---

## 6. WorkBuddy 自动化重建（git 每小时自动提交等）

在 **UOS 上的 WorkBuddy 会话** 里执行（远端桌面版 WorkBuddy 里新建会话，workspace 指向 `${REMOTE_WORKDIR}`）：

### 6.1 确认 .git/hooks/post-commit 已生效

```bash
cd ${REMOTE_WORKDIR}
git commit --allow-empty -m "test: 验证钩子自动 push"
# 应看到 "[post-commit] 自动 push 到 Gitee... 自动 push 成功"
```

### 6.2 重建“git 每小时自动提交”自动化（照规范 §⑥ 抄）

在 UOS 会话里跑（或用 WorkBuddy 自动化面板新建）：

```json
{
  "name": "FusionTrader git 自动提交（每小时）",
  "prompt": "对 ${REMOTE_WORKDIR} 执行一次「全自动 git 结案提交」。单一事实源：《开发流程规范》§Git 提交规范①~⑦ + scripts/dispatch_template.md §十 + §⑥-A 归属裁决规则库。\n\n步骤：\n1. git pull --rebase；若因未暂存改动失败，先 git add -u 暂存已跟踪改动再 rebase；冲突一律停手、不 force、列冲突文件报错。\n2. 已跟踪改动：git add -u 收口（含删除）。\n3. 未跟踪新件：逐个对照⑥-A 规则库匹配「文件前缀/路径」，命中则显式 git add <该文件>（禁 add . / add -A）：\n   - DS-DE/DS-QA/DS-DEV/DS-AR 交付/派单/复核报告/裁定 → 协调线\n   - SL-DE/SL-QA/SL-DEV/SL-* 同 → 策略线\n   - gate单-SL-DEV-* → 策略线（不拆展示口径）\n   - DS-DE-149~153 等（内容牵涉策略线也按前缀）→ 协调线\n   - 00-任务闭环索引.md、05-台账.md 台账/索引 → 协调线\n   - scripts/slde*.py、scripts/sld*.py → 策略线；scripts/monitor_*.py、config/monitor_*.yaml、scripts/register_monitor_task.ps1 → 协调线\n   - .workbuddy/memory/*.md、.workbuddy/memory/automations/* → 协调线\n   - tests/test_ds*.py→协调线、tests/test_sl*.py→策略线\n   - 守门人-* → 策略线\n   - 全部未命中 → 进「待用户裁」清单，不 add、不提交。\n4. 按线分组 commit：协调线 PM- 前缀（取 PM- 最大号+1）；策略线 SL- 前缀（取 SL- 最大号+1）。禁把两线糊进一个 commit。\n5. git push origin master（post-commit 钩子也会自动 push，双保险）。\n6. 全程零写生产库、零改业务代码。若工作区无任何改动（已跟踪+命中规则的未跟踪件均无），记录「无待提交改动」跳过；若有「待用户裁」项，在记录中列出待用户批。",
  "scheduleType": "recurring",
  "rrule": "FREQ=HOURLY;INTERVAL=1",
  "status": "ACTIVE"
}
```

> **注意**：WorkBuddy 自动化最小粒度 1 小时（不支持 30 分钟），已按规范 §⑥ 如实注明。

### 6.3 验证自动化

- 等下一个整点或手动触发一次，看是否产出 `PM-xxx` / `SL-xxx` commit 并自动 push。

---

## 7. 迁移后验收清单（逐项打钩）

| # | 项目           | 验收标准                                                                          | ✅ |
| - | ------------ | ----------------------------------------------------------------------------- | - |
| 1 | 代码克隆         | `git log -1` 与本机一致、分支对齐                                                       | ☐ |
| 2 | data 同步      | `du -sh data/` 总量 ~60G+、dsde118/slde241/dsde117 等大目录对齐                        | ☐ |
| 3 | RealtimePoll | `systemctl status fusion-realtimepoll` active、日志持续写入                          | ☐ |
| 4 | monitor 定时   | `crontab -l` 有监控任务、下个整点日志产出                                                   | ☐ |
| 3 | DSDE118 调度   | `systemctl list-timers` 有 fusion-scheduler.timer、下个整点触发                       | ☐ |
| 4 | 通达信路径        | 脚本里 `D:\new_tdx` 已全替换为 `/home/${UOS_USER}/tdx_data/new_tdx`，或已切源              | ☐ |
| 5 | 取数跑通         | 手动跑一次 `python scripts/dsde118_disclosure_scheduler.py`、或对应取数脚本，无路径报错、能写 data/ | ☐ |
| 6 | git 钩子       | 空 commit 能触发自动 push 到 Gitee                                                   | ☐ |
| 7 | 每小时自动提交      | 自动化任务在 UOS WorkBuddy 里 ACTIVE、下个整点产出 PM-xxx/SL-xxx 并 push                     | ☐ |
| 8 | 备忘/台账同步      | 本机 `.workbuddy/memory/`、台账已随代码克隆，无缺失                                          | ☐ |
| 9 | 本地可删 data    | 远端全通过后，本机 `data/` 可删（释放 60G+）                                                 | ☐ |

---

## 8. 回滚/兜底预案

| 风险               | 兜底动作                                                                                              |
| ---------------- | ------------------------------------------------------------------------------------------------- |
| rsync 中断/损坏      | 重跑同一 rsync 命令续传；实在不行删远端 `data/` 重传                                                                |
| 通达信路径改错导致取数全挂    | 先把替换脚本的操作备份（`cp -r scripts scripts.bak`），出错 `mv scripts.bak scripts` 恢复                           |
| 定时任务跑不起来         | `journalctl -u fusion-scheduler -f` / `crontab -l` 排查；先手动跑脚本确认脚本本身没问题                             |
| WorkBuddy 自动化不触发 | 确认 UOS WorkBuddy 会话在线、workspace 指对、`automation_update` 建成功、日志里无报错                                 |
| 磁盘不够             | `df -h` 看剩余；清理 `data/` 里 `backup_*`、`ql_backstop` 等可再生目录，或挂载更大磁盘到 `~/workbuddy/fusion-trade/data` |

---

## 9. 迁移完成后本机收尾

全部验收 ✅ 后：

```bash
# 本机释放 60G+ 空间
rm -rf "${LOCAL_PROJECT}/data"
# 保留 .git / 代码 / 台账 / 脚本 / 配置（约 60M）
# 如需保留最近几天 data 做对比，可只删 backup_* / ql_backstop 等大目录
```

---

## 附录：常用排查命令速查（远端 UOS 上）

```bash
# 看定时任务状态
systemctl status fusion-realtimepoll fusion-scheduler.timer
crontab -l
journalctl -u fusion-scheduler -f

# 看 rsync 进度/续传
rsync -avhP --partial SRC/ DEST/

# 看磁盘
df -h /home/${UOS_USER}
du -sh ~/workbuddy/fusion-trade/data/

# 看 git 状态
cd ~/workbuddy/fusion-trade && git status -s && git log -3 --oneline

# 手动跑一次取数/调度（排查用）
cd ~/workbuddy/fusion-trade && source .venv/bin/activate
python scripts/dsde118_disclosure_scheduler.py
python scripts/monitor_tasks.py
```

---

> **文档定版**：2026-11-24  
> **执行原则**：照着跑、一项一项打钩、出问题看附录、不确定停下来问。  
> **单一事实源**：《开发流程规范》§Git 提交规范 + §⑥ 全自动提交方案 + §⑥-A 归属裁决规则库 + scripts/dispatch_template.md §十
