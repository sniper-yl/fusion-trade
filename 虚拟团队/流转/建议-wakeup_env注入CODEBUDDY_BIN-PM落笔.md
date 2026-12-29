# 建议：wakeup_env.sh 注入 CODEBUDDY_BIN（DS-DEV-731 · 交 PM 落笔）

> 本件为开发侧建议件。开发**不改仓库外文件**（AGENTS.md「禁止到仓库外读写」），
> 请 PM 提请用户落笔到 `~/.orca/wb-sign-notify/wakeup_env.sh`。

## 一、为什么需要

DS-DEV-731 让 `queue_monitor` 对 qa 角色走 CodeBuddy 无头 CLI（`codebuddy_oneshot`）。
cron 非交互 shell 的 PATH 下 `command -v codebuddy` 为 NOT_FOUND，真实二进制位于
`/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy`。

`queue_monitor._spawn_env` 已内置解析兜底（`env` → 已知 nvm 路径 → `which`），
**即使不改仓库外文件也能真实唤醒**（C2 自足）。本建议是把 `CODEBUDDY_BIN` 显式写进
wakeup_env，作为**声明 + 双保险**，便于审计与临时切版本。

## 二、建议追加行

在 `~/.orca/wb-sign-notify/wakeup_env.sh` 现有 `export ZCODE_BIN=...` 附近追加：

```sh
# DS-DEV-731：CodeBuddy 无头 CLI（qa 唤醒灰度）；真实二进制在 nvm 安装位。
export CODEBUDDY_BIN="${CODEBUDDY_BIN:-/home/super/.nvm/versions/node/v22.23.5/bin/codebuddy}"
```

用 `${CODEBUDDY_BIN:-...}` 形式：已显式设置时不覆盖，便于临时指向其他版本。

## 三、cron 生效步骤

1. 落笔后确认可被 cron 读取：
   `bash -lc 'source ~/.orca/wb-sign-notify/wakeup_env.sh; echo "$CODEBUDDY_BIN"'`
   应输出真实路径。
2. 若 cron 任务通过 `source wakeup_env.sh` 加载，下一拍自动生效，无需重启。
3. 若 cron 以其他方式注入 env，在 crontab 对应行确认可见：
   `bash -lc 'source ~/.orca/wb-sign-notify/wakeup_env.sh; env | grep CODEBUDDY'`
4. 验证：`~/.nvm/versions/node/v22.23.5/bin/codebuddy --version` 可执行；
   `queue_monitor` 下一拍 qa 票应出现 `channel=codebuddy_oneshot`。

## 四、与 _spawn_env 的关系

- `_spawn_env` 已保证：cron 未注入时也能解析到真实二进制（C2 自足）。
- 本建议是 env 层显式声明，便于审计与临时切版本。
- 二者不冲突：`_spawn_env` 仅在 `CODEBUDDY_BIN` 未设时注入，显式设置优先。

## 五、回退

若 CodeBuddy 通道异常，删掉该行或置 `CODEBUDDY_BIN=/nonexistent/codebuddy`，
`queue_monitor` 自动回退 `zcode_oneshot`（R2 已验证）。
