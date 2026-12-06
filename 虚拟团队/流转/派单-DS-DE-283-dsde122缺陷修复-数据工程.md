# 派单：DS-DE-283 · dsde122 月度抽查脚本缺陷修复（_proc_lock 未定义）

> **单号**：DS-DE-283　**索引**：#580　**台账回合**：PM-1082
> **派发角色**：PM　**承接角色**：数据工程
> **任务性质**：新派单（缺陷修复：定时任务 dsde122-monthly 自 12-06 06:10 起持续失败，重启计数 47）
> **优先级**：**P0**（定时任务失效）

---

## §零 前置状态核实确认

- [x] 白名单检查：DS-DE-283 非白名单（pre_dispatch EXIT=0）
- [x] 索引实行已读：#580 原不存在
- [x] 台账最新回合已读：PM-1079；缺陷实测=`scripts/dsde122_monthly_spotcheck.py:348` 调用 `_proc_lock.startup_guard()` 但 **`_proc_lock` 未定义**（NameError），每 30 分钟失败重启计数 47；`scripts/_proc_lock.py` 模块在位（锁层公共模块）
- [x] 三源一致性确认：一致

> **派单人确认**：三源一致，同意派单。**PM · 2026-12-06**

---

## §一 任务目标

**修复 `scripts/dsde122_monthly_spotcheck.py` 的 NameError**：
1. 根因：L348 使用 `_proc_lock.startup_guard("dsde122_spotcheck")`，但脚本**缺少 `scripts/_proc_lock` 的导入**（模块在位、其他脚本有引用先例）；
2. 修复：补 import（按模块实际导出方式，核对 `_proc_lock.py` 的导出名）；**禁改其他业务逻辑**；
3. 验证：① 手动跑一遍脚本**全量通过**（贴输出）② systemd 单元重启成功、不再失败（`systemctl status` / 重启计数归零）③ 后续一次定时触发正常（或确认下次触发在窗内）

## §二 前两次漏洞 → 本单针对性硬化

- 缺陷性质=缺 import（机械性），**修复后必须手动复跑+服务重启双验证**，禁「改完即交」
- 锁层机制（_proc_lock）属运行时防护，修复不得绕过锁语义

## §三 验收门槛

### §三-A 正向门槛
- [ ] git diff 仅新增 import 行（+ 任何必要的局部引用修正），业务逻辑零改动
- [ ] `python scripts/dsde122_monthly_spotcheck.py` 手动运行 **exit=0**（贴完整输出尾部）
- [ ] `systemctl restart fusiontrader-dsde122-monthly` 后单元 `active`、无 failure；等待下次定时触发或手动触发验证
- [ ] 取证 `data/dsde283/` 全非零 + 三必答

### §三-B 反例门槛
| # | 反例输入 | 期望行为 |
|---|---|---|
| R1 | 修复后手动运行仍 NameError/其他报错 | 判 FAIL |
| R2 | 单元重启后仍持续失败 | 判 FAIL |
| R3 | 顺手改抽查业务逻辑/口径 | 判 FAIL（本单仅修 import） |

## §四 结论分档

PASS / FAIL。

## §五 执行约束

- ❌ 禁改业务逻辑/口径；禁绕过锁机制；禁动其他脚本
- ❌ 分钟库铁律不碰

## §六 交付物与取证

- `交付-DS-DE-283-dsde122缺陷修复-数据工程.md`（首行「# 交付：DS-DE-283」，三必答 + 验证输出）
- 取证 `data/dsde283/`
- 台账取号：**回合 DE-293**（DE 段水位 DE-292 预留 282；落盘前 grep 自证）

## §七 零越权边界

- 白名单：`scripts/dsde122_monthly_spotcheck.py`（仅 import 修复）、`scripts/_proc_lock.py`（只读核对）、`data/dsde283/`
- 禁碰：其他脚本、业务逻辑、生产库写

## §八 后续流程

交付 → PM 受理+粗评 → **R11 必派**（脚本代码修复，预取 **DS-QA-227**）→ 结案评审 → 结案 → git。

## §九 依据

- 2026-12-06 定时任务异常核查（用户点名 P0）：dsde122 重启计数 47，NameError 根因
- `scripts/_proc_lock.py` 模块在位实测

## §十 Git 结案提交锁定

### ① 归属线：☑ 协调线（结案人=PM）　### ② 预取编号：结案 **PM-1083**
### ③ 结案判据
- [ ] §三-A 四项全 ☑（含手动复跑 exit=0 + 单元重启验证）
- [ ] §三-B R1~R3 全过
- [ ] R11（DS-QA-227）PASS/以上
- **结案判定**：☐ 全部通过 → 结案放行提交
### ④ 交付物文件边界
| # | 文件/路径 | 性质 |
|---|---|---|
| 1 | scripts/dsde122_monthly_spotcheck.py | 修改（仅 import） |
| 2 | 虚拟团队/流转/交付-DS-DE-283-*.md | 新增 |

---

*PM 派单 · 2026-12-06 · DS-DE-283 · #580*
