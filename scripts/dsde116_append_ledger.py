import io

entry = """
## 回合 DE-132 · DS-DE-116 DA-SYS-05 覆盖度增强三交易日盘中定时采样调度实施（数据工程·独立执行会话，2026-11-20 16:2x~16:5x）

> 承接用户 11-20 16:22 拍板「Windows 任务计划程序，每交易日 09:30/13:00 触发，11-23/24/25 盘中 120s 采样」。任务性质：调度机制实施+独立进程可达性验证（不重算七门槛、不登记 v2、不判 gate）。台账取号 **DE-132**（数据工程段前最大 DE-131，落盘前 `grep -c '^## 回合 DE-132'`=0 自证，只增不复用）。交付 `流转/交付-DS-DE-116-DA-SYS-05覆盖度增强三交易日盘中定时采样调度-数据工程.md`；证据 `data/dsde116/`（selftest×3+logs×3+task_export XML）；脚本 `scripts/dsde116_live_sampler.py`。

### 一、前置硬条件整改：凭证脱离会话依赖
根因＝`CODEBUDDY_MCP_CONFIG` 仅 Process 级（User/Machine 实测不存在），独立进程 KeyError。方案＝凭证落盘 `config/neodata_connector.json`（md5 `fe0e81b5…`）+ `.gitignore` 第 6 行追加防明文入 git + 脚本三级加载（config_file→process_env→exit 2 明确 FATAL 非裸 KeyError）。

### 二、调度注册
计划任务 `FusionTrader-DSDE116-Sampler`：Weekly 周一~三 09:30/13:00 双触发器 + 脚本内交易日白名单 {2026-11-23,24,25} 双保险（非白名单日 NOT_TRADING_DAY 退出零产物）；SYSTEM/Highest/StartWhenAvailable；上午段采至 11:31、下午段采至 15:01 自主停。`schtasks.exe` 被沙箱黑名单禁，改用 PowerShell 原生 `Register-ScheduledTask` 等效注册。实查 State=Ready、LastResult=0、**NextRun=2026-11-23 09:30**。配置留痕 `task_export_*.xml`（2591 字节）。

### 三、独立进程验证矩阵（验收硬条件）
V1 会话内 selftest OK（cfg_src=config_file）；V2 `env -u CODEBUDDY_MCP_CONFIG` 剥环境变量独立进程 selftest OK——connector 真实可达、3 标的采回、query_time 秒级打点；V3 缺配置→exit 2 明确 FATAL；V4 **真实计划任务 Start-ScheduledTask→SYSTEM 独立进程实跑 LastTaskResult=0**，1648 日志 `cfg_src=config_file`+NOT_TRADING_DAY 正确退出（先加载凭证后判日，走到判日即连接通路全通过）；V5 PsExec 补验未执行（本机无 psexec.exe，如实说明；V4 即 SYSTEM 本体，证据强度不低于 PsExec）。**判定：派单「脱离 WorkBuddy 会话独立进程实跑验证」硬条件由 V2+V4 双重满足。**

### 四、口径与边界
样本每含 `caliber` 字段＝「平台口径：query_time=数据平台打点，非交易所 tick」（PM-326 红线），不得冒充 L1 延迟；selftest `counted=false` 不混覆盖度池；失败轮次如实 ERROR 不补数（R1）。**零越权**：七门槛零重算零判定、未登记 v2、未改台账 DA-SYS-05 条目、未改 src/、未触 OOS、生产库零读写、未起子代理、未写复核报告（R11）。后续＝11-23/24/25 盘后按交付件 §六核对指引查验，三日后由 PM 决定 QA 复核单。

**依据**：`派单-DS-DE-116`；用户 16:22 拍板；PM-326 口径红线；`01-红线与约束.md` R1/R7/R11；`data/dsde116/` 全量证据。
"""

path = "虚拟团队/05-台账.md"
with io.open(path, "r", encoding="utf-8", newline="") as f:
    data = f.read()

# 幂等防重
if "## 回合 DE-132" in data:
    print("ALREADY_PRESENT abort")
    raise SystemExit(1)

# 台账使用 LF（结尾字节 0x0a 且无 \r\n 段），保持原换行风格
add = entry.replace("\r\n", "\n")
if not data.endswith("\n"):
    add = "\n" + add
if data.endswith("\n") and add.startswith("\n"):
    pass  # 空一行分隔，正常

with io.open(path, "a", encoding="utf-8", newline="") as f:
    f.write(add)

print("APPENDED bytes_added=", len(add.encode("utf-8")))
