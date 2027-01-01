# 敏感过滤接入说明（DS-DEV-737 优化，2027-01-01 清单第 11 项）

## 分级（单源：config/sensitive_routing.yaml）
- 可信组（接项目执行）：Kaggle、magpie `trusted-exec`（LongCat→商汤→词元所，
  7 角色常驻 `custom-local:trusted-exec`）、LongCat、魔搭、词元所、商汤官方、
  CodeBuddy 内置。
- 不可信（默认不接项目内容，只接脱敏判断/通用短任务）：DJB、X6（含
  `group/x6-flagship`）、Adaption、PicoX、Pirten、freecode-bridge、
  never-stuck 混合兜底、一切名称含中转/赠额/公益的渠道、**未登记渠道**。
- 改分级只改 `config/sensitive_routing.yaml`；`config/outbound_route.yaml`
  只保留打码规则与整段命门阈值，渠道列表为同步副本，加载以分级文件为准。

## 内容判定（三信号任一命中 → 只走可信组）
1. 命门关键词/因子名（config/factor_catalog.json 逐票）/命门路径；
2. 策略逻辑特征：强词（选股/调仓/止损/回测/仓位上限…）、弱词组合
   （信号+权重+敞口等 ≥2 组）、代码形态（策略函数名、buy/sell 调用、
   sorted(score)[:N]、weight=0.05…）——不带命门词也命中；
3. 路径/来源：fusion-trade 仓库路径、派单/台账/任务单号、数据文件，
   或调用方传 `source_path` 指向项目内文件。
- 拿不准（这段代码/这个参数/我们项目、本地文件来源不明、context=unknown）
  → 可信组，不把分类负担推给用户。
- 凭据/系统文件路径（/etc/passwd、.ssh、.env、密钥文件、SAM）→ block，
  任何渠道都不发。
- 普通绝对路径（D:\…、C:\Windows\…、/etc/hosts）→ 打码后可发，不再 allow 原文。
- 普通公开问题（含“什么是止损”类定义提问）→ allow；纯标识信息 → 打码可发。
- 项目内容 + 标识信息同时命中 → 打码并改道可信组（旧版打码后发原渠道的
  漏放已修复）。

## 调用方式
```python
import sys; sys.path.insert(0, "scripts")
import outbound_guard as g
d = g.guard(text, channel="PicoX", task_id="DS-DEV-001",
            source_path=path_or_none, context=None)  # context: project/unknown/public
# d["action"]: allow / mask / reroute_trusted / mask_and_reroute_trusted / block
# 只有 allow/mask 且 d["released_to_original"] 时才可发往原渠道；
# reroute 时改发 d["target_channel"]（载荷 d["payload"]，已按需打码）。
```
命令行（落审计日志，默认不回显原文）：
```bash
.venv/bin/python scripts/outbound_guard.py channels
.venv/bin/python scripts/outbound_guard.py check --channel PicoX --stdin
.venv/bin/python scripts/outbound_guard.py check --channel DJB --file 派单.md
# 退出码 0 allow/mask，4 须改道，3 block，2 配置/用法错误
```

## 审计与漏放抽查
- 审计日志：`orchestrator/v1/state/sensitive_audit.jsonl`（每次 guard 一行：
  时间/渠道/分级/分类/信号类型计数/hash/长度/放行或拦截；不落原文、
  不落打码后文本、不落命中值）。`SENSITIVE_AUDIT_FILE` 可覆盖路径。
  审计写失败且本会放行到不可信渠道 → 自动降级 block（fail-closed）。
- 旧台账 `outbound_trace.jsonl` 保持兼容字段；项目内容改道时不写载荷。
- 抽查：`.venv/bin/python scripts/sensitive_audit_check.py`
  （扫审计+旧台账中放行到非可信渠道的记录复检一致性；`--samples` 可传
  样本 jsonl 用当前分类器复跑；退出码 0 无疑似漏放，1 有，2 错误）。
  建议每周随研究简报跑一次或接入现有监控定时；本次未新建定时任务，
  需用户批准后再挂（避免擅自新增常驻任务）。

## 接入状态（实测口径，不假装）
- 已接入：`scripts/flagship_prereview.py`（唯一仓库内直连不可信渠道 X6
  旗舰组的外发点）。发送/dry-run 前先过 guard（channel 默认 x6-flagship，
  来源按派单文件判定）；项目/拿不准内容 → 拦截 exit 3，不再送 X6。
  如需继续用旗舰预审，把 `--channel` 指向可信渠道并把 endpoint/model
  换到可信组，或由用户明确批准例外。
- 未接入（原因）：magpie 路由在 210 机、本次不改其配置，仓库内无 magpie
  调用点可挂；queue_monitor/model_resolve 只按角色选模型、不接触消息内容，
  在其投递路径强行加内容分类风险高（常驻唤醒链路），且 7 角色已切
  trusted-exec 可信组。后续如要在投递前按票面内容分流，单独立项：
  在 queue_monitor 投递前对票面文本调用 guard，按裁决选模型组并落审计。
- 角色会话在会话内自行调用外部工具/中转的路径，仓库代码管不到，靠分级表
  + 审计 + 抽查兜底；新外发点必须先接 guard 再上线。

## 回滚
改前备份在 80 机 `/tmp/zhunxing-bak-20270101-sensitive/`（含 SHA256SUMS.before）。
回滚 = 把备份中 4 个文件按原路径拷回，并删除新增文件
（config/sensitive_routing.yaml、scripts/sensitive_audit_check.py、
orchestrator/v1/tests/test_sensitive_routing.py、docs/sensitive_routing.md）。
注意新版 outbound_guard 要求 sensitive_routing.yaml 存在（fail-closed），
回滚须整套一起回，不能只删分级文件。
