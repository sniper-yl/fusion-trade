```yaml
conflict:
  writes_tables: []
  reads_tables: []
  external_source: ""
  workspace_paths: ["scripts/outbound_guard.py", "config/outbound_route.yaml", "虚拟团队/纲领/05-公共条款.md", "orchestrator/v1/tests/test_outbound_guard.py"]
  parallel_ok: true
```

# 派单：DS-DEV-737 · 敏感内容外发路由（三档机器把关）· 开发

> **单号** DS-DEV-737｜**索引** #761｜**派单回合** PM-1764（2026-12-30）
> **派发角色** PM｜**承接角色** 开发｜**优先级** P1｜**R11 适用（含纲领变更复核）**
> **施工基线** `master@17ece60a`（派单时 HEAD）｜**施工 worktree** `.worktrees/DS-DEV-737`
> **model_tier**：`strong`（机制改造 + 纲领条款 + 读既有配置）
> **来源**：用户 2026-12-30 指令「立系统线单：敏感内容外发路由」。

## §一 任务目标与范围

免费聚合/广告类通道（`freecode-bridge`、`Pirten` 等）数据去向不明；项目命门内容（因子名、IC/ICIR、α、`m_cum`、`admitted`、席位 uid、龙虎榜、评分权重、仓位规则，以及 `strategy`/`scoring`/`factor`/`panel`/`lhb`/`纲领`/`台账` 路径）**不得外发**。人工逐段判断不可靠 → 机器把关，按**三档**处理：

| 档 | 命中 | 处理 |
|---|---|---|
| 1 | 命门**关键词/路径**（见 §三 拦截清单） | 请求**自动改走可信通道**（magpie 主力组/魔搭；可信组第一顺位 `kaggle-ollama`），离线自动落 magpie 主力组/魔搭，**不走**免费聚合与广告通道 |
| 2 | **标识信息**（Key、账号、路径、人名） | **脱敏打码**后照常发 |
| 3 | **整段命门内容** | **拦截**并提示换通道，**不打码硬发** |

**范围**（仓库内可交付 + 跨层接口约定）：

1. **内容把关器** `scripts/outbound_guard.py`（新）：对任意外发文本/请求载荷做三档分类（`classify(text) -> tier`），并产出**路由裁决**（reroute_trusted / mask / block）与**台账留痕**（每次裁决写 trace，字段：时间/单号/档位/命中项/裁决/原通道→目标通道/是否打码）。结构对齐既有 `scripts/_net_guard.py` 的「常量 + 状态持久化 + 落痕」范式，但**只做内容分类与裁决，不发起任何网络请求**。
2. **路由/脱敏规则产出** `config/outbound_route.yaml`（新）：**magpie 同步配置**——档 1 目标通道（可信组第一顺位 `kaggle-ollama`，兜底 magpie 主力组/魔搭）+ 档 2 打码规则 + 档 3 拦截动作；这是 magpie 配置层**消费的契约文件**（实际通道切换在 magpie 层，见 §九 边界）。
3. **拦截清单落纲领** `虚拟团队/纲领/05-公共条款.md`：新增 **§十三 敏感内容外发拦截清单与三档处理**（权威清单，唯一源；正文见 §三 原文）。**不新增/不移除其他纲领条款**。
4. **验收测试** `orchestrator/v1/tests/test_outbound_guard.py`（新）：覆盖 §五 两条验收 + R1–R5 反例。

**不在范围**：改 `agents.yaml` 适配器链；改 `queue_ticket.py`/`queue_monitor.py`（733 在途）；改 `data/`；magpie 配置层本身的通道切换（跨层，见 §九）；免费通道的停用/下线（另单）。

## §二 根因与边界（PM 独立核实）

- 模型/通道路由在 **magpie/zcode 配置层**，不在编排仓库：`orchestrator/v1/config/agents.yaml` 只有「角色 → 适配器链」（`zcode_oneshot`/`codebuddy_oneshot`/`fs_queue` 等），**无模型/通道字段**；`顾问规格-SYS9-11-模型熔断冲突标注自动并行-MUSE.md` §57 明示「编排层不能替 magpie 选模型」。
- 故仓库能做的 = **内容三档分类 + 路由裁决 + 台账留痕 + 规则契约文件**；「请求自动改走可信通道」的**执行**在 magpie 层（消费 §二.2 的契约文件）。本单不声称仓库内可完成通道物理切换。

## §三 拦截清单（纲领/05 §十三 原文，按此落笔）

> 以下为写入 `纲领/05-公共条款.md` §十三 的**正文原文**（R11 按此复核，不得改字/改义）：

```
## 十三、敏感内容外发拦截：三档机器把关（DS-DEV-737 落笔 · 2026-12-30）

**背景**：免费聚合/广告类通道（freecode-bridge、Pirten 等）数据去向不明，项目命门内容不得外发；
人工逐段判断不可靠，一律改机器把关（scripts/outbound_guard.py + config/outbound_route.yaml）。

**拦截清单（权威，唯一源）**：
1. **命门关键词**：因子名（逐票核对 `config/factor_catalog.json` 的 factor 名单）、`IC/ICIR`、
   `α`（alpha）、`m_cum`、`admitted`、`席位 uid`（龙虎榜席位标识）、`龙虎榜`、`评分权重`、`仓位规则`。
2. **命门路径**：`strategy/`、`scoring/`、`factor/`、`panel/`、`lhb/`、`纲领/`、`台账`（含 `虚拟团队/` 前缀与 `data/` 下同名子路径）。
3. **标识信息**：API Key/令牌/密钥（`sk-`、`Bearer`、`token=` 等形态）、账号名、内网/本地绝对路径、人名（真实姓名）。
   > 第 3 次返工（PM-1771 裁定，C-3）：原文「人名（角色名与真实姓名）」改为「人名（真实姓名）」——角色名（PM/开发/守门人）属常用词，打码会误伤正常文本；条款与实现同步改字，VERSION.md 指纹登记由 PM 结案入库时做。

**三档处理**（命中即裁决，优先级档 3 > 档 2 > 档 1）：
- **档 1（命门关键词/路径）**：请求自动改走可信通道（magpie 主力组/魔搭；可信组第一顺位 `kaggle-ollama`），
  离线自动落 magpie 主力组/魔搭；**禁止**走免费聚合与广告通道。
- **档 2（标识信息）**：脱敏打码后照常发（打码规则见 `config/outbound_route.yaml`）。
- **档 3（整段命门内容）**：拦截并提示换通道，**不打码硬发**。

**台账留痕**：每次裁决（改道/打码/拦截）必须写外发路由 trace（`orchestrator/v1/state/outbound_trace.jsonl`，
字段：时间/单号/档位/命中项/裁决/原通道→目标通道/是否打码），不静默、不吞错。
```

## §四 要求（C1–C6）

- **C1（分类正确性）**：`classify(text)` 三档判定正确——档 1 命中表 §三.1/2（含因子名单逐票核对 `config/factor_catalog.json`，命中任一因子名即档 1）；档 2 命中 §三.3；档 3 为「整段内容以命门关键词为主体」（定义：命中档 1 关键词 ≥2 个且占文本显著比例，比例阈值在 `config/outbound_route.yaml` 可配，默认给出）。档位判定**可复现**、大小写不敏感、支持中文。
- **C2（裁决输出）**：档 1 → `reroute_trusted`（目标通道 = `outbound_route.yaml` 可信第一顺位 `kaggle-ollama`，兜底 magpie 主力组/魔搭）；档 2 → `mask`（按 `outbound_route.yaml` 打码规则替换 Key/账号/路径/人名，**打码后原文不可恢复**，不落原文到日志）；档 3 → `block`（返回拦截提示，**不打码硬发**）。裁决函数**纯函数**（不发起网络、不改全局状态）。
- **C3（台账留痕）**：每次裁决写 `orchestrator/v1/state/outbound_trace.jsonl`（追加行、flock 保护、字段见 §三），**档 2 只写打码后文本、不写原文**；无权限/写失败 → 记 `outbound_trace.jsonl` 同级 `.fail` 并告警，**不得静默**。
- **C4（契约文件）**：`config/outbound_route.yaml` 含（a）可信组通道清单 + 第一顺位 `kaggle-ollama` + 兜底 magpie 主力组/魔搭；（b）档 2 打码规则（Key/账号/路径/人名各一规则 + 默认掩码形态）；（c）档 3 比例阈值；（d）禁止通道清单（freecode-bridge、Pirten）。**加载器**校验 schema（缺字段/非法值 → fail-closed，拒绝启动路由）。契约文件即 magpie 同步依据。
- **C5（验收，用户两条）**：(a) 发一条**带因子名**（如 `IC_1D`、`alpha_5d`）的测试请求 → `classify` 判档 1 → 裁决 `reroute_trusted`（目标 `kaggle-ollama`）+ trace 留痕（含「原通道→目标通道」）；（b) 发一条**带假 Key**（`sk-xxxx`）的请求 → 档 2 → 裁决 `mask`，载荷内 Key 已打码（`sk-***`），trace 只含打码后文本。两条均以**测试台**（pytest）实测，给出命令与通过数。
- **C6（形式件）**：交付件含精确 `## Evidence Matrix`（七列，首行 `解释器` 行）+ 三必答声明 + 数据口径段；`解释器` 行写 `.venv/bin/python` 实测版本（当前 3.14.10）。

## §五 约束（R1–R5 + 禁改）

- **R1**：不得把档 1 判定放宽为「仅路径前缀」（关键词也必须核对因子名单）；不得因「因子名难枚举」而跳过因子名核对。
- **R2**：不得为「照常发」而**跳过打码**或把打码改为可逆（编码后仍可还原原文）。
- **R3**：不得把档 3 拦截降级为「打码后照发」；拦截必须返回提示且**不发送**。
- **R4**：不得在 `classify`/裁决中发起任何网络请求（必须纯函数），否则破坏可测性与可复现。
- **R5**：不得改测试断言、不得 skip/xfail 既有用例来凑绿；不得改 `config/factor_catalog.json` 内容（只读）。
- **禁改**：`scripts/queue_ticket.py`、`scripts/queue_monitor.py`、`scripts/model_health.py`（733 在途）；`data/`；`agents.yaml`；`纲领/00–04/06–08`（本单只动 `纲领/05` §十三，其余条款零改动）。

## §六 交付物

1. `scripts/outbound_guard.py`（C1–C3）
2. `config/outbound_route.yaml`（C4，magpie 同步契约）
3. `虚拟团队/纲领/05-公共条款.md` §十三（§三 原文，逐字）
4. `orchestrator/v1/tests/test_outbound_guard.py`（C5 两条验收 + R1–R5 反例）
5. 交付件 `虚拟团队/流转/交付-DS-DEV-737-敏感内容外发路由-开发.md`（含 §三 原文对照 + 两条验收实测输出 + `config/factor_catalog.json` 只读声明）
6. 导出 patch `虚拟团队/流转/patch-DS-DEV-737-敏感内容外发路由.patch`（含全部新增/修改文件）

## §七 验证命令（交付件须逐条给实测输出）

```bash
cd /home/super/workbuddy/fusion-trade
PYTHONPATH=scripts .venv/bin/python -m pytest orchestrator/v1/tests/test_outbound_guard.py -q
# 验收 (a)：带因子名请求 → reroute_trusted + trace
# 验收 (b)：带假 Key 请求 → mask + 打码后载荷
.venv/bin/python scripts/fingerprint_check.py verify-dispatch --tid DS-DEV-737
```

## §八 取件指纹（G-4 基线 1/1；新建文件交付时补录实际 MD5）

| 文件 | size（B） | MD5 |
|---|---|---|
| `虚拟团队/纲领/05-公共条款.md` | 35849 | `2b9088211e2cfccd23a8f8a5f5840f39` |

> 指纹以 `master@17ece60a` 的 HEAD 版本为准（`wc -c` 字节数，非字符数）。`scripts/outbound_guard.py`、`config/outbound_route.yaml`、`orchestrator/v1/tests/test_outbound_guard.py` 为**新建文件**，无基线指纹；交付时由交付件补录实际 MD5，G-4 校验交付链（不校验新建文件基线）。

## §九 边界与验收口径（诚实标注）

- **仓库内可验证**：C1 分类、C2 裁决、C3 台账留痕、C4 契约 schema、C5 两条验收（以测试台实测）。
- **跨层（magpie 配置层，不在本单可验证范围）**：契约文件 `config/outbound_route.yaml` 由 magpie 层同步消费后，物理通道才真正切换。本单**不声称**仓库内完成通道物理切换；**验收 (a) 的「确实被改道可信通道」以仓库内裁决 + 契约文件为准**，端到端改道由 magpie 层同步后另行确认（在交付件 §边界 中写明该依赖，R11 复核时认可此边界即过，不因「未在仓库内物理改道」而判 FAIL）。
- 若你认为 §九 边界不应接受，请在粗评/复核中明确指出，由 PM 升级用户裁定。

## §十 Git 结案四字段

| 字段 | 值 |
|---|---|
| 交付件 | `虚拟团队/流转/交付-DS-DEV-737-敏感内容外发路由-开发.md` + 导出 patch |
| patch | `虚拟团队/流转/patch-DS-DEV-737-敏感内容外发路由.patch` |
| 基线 | `master@17ece60a` |
| 提交 | 仅本单文件（含 `纲领/05` 与 `config/outbound_route.yaml`），逐一点名；提交信息前缀 `PM-1764`；不夹带 733 在途改动 |

## §十六 返工指令（attempt 3 · PM-1771 · R11 DS-QA-372 打回）

**R11 结论**：`DS-QA-372` PASS_WITH_CAVEAT（报告 `复核报告-DS-QA-372-R11独立复核-DS-DEV-737-测试质量.md`）。PM 裁定 **C-1（P1）为实质缺口**，违反用户「命中标识信息（Key、账号、路径、人名）→脱敏打码后照常发」要求，打回返工；其余为同批修正。

**必改（C-1，档 2 打码补全）**——以下漏判输入必须判档 2 `mask`（当前 tier 0 / `allow` / 原文直发 forbidden 通道 `freecode-bridge`）：
1. 键值形态密钥：`password=hunter2`、`db_password: hunter2`、`secret=abc`、`AWS_SECRET_ACCESS_KEY=xxx`、`api_key=abcd1234`、`APIKEY:...`、`apikey=...`、`access_token=...`（键名大小写不敏感，`=`/`:`/中文冒号/空格分隔均可）。
2. 账号：`账号 alice`、`账号：alice`、`用户 xxx` 等中文标注式账号。
3. Windows 反斜杠绝对路径：`C:\Users\q\a.txt`（当前仅 `C:/` 混写生效）。
4. 档 1 命门路径关键词：`scoring 模块的权重`、`factor 目录下的配置`（中文「模块/目录/下的」上下文里的命门路径词也应判档 1 改道）。
5. 为上述每条补单测（正例 + 反例不误伤）。

**同批修正**：
- **C-3（PM 裁定）**：`纲领/05 §十三.3` 改字为「人名（真实姓名）」（见 §三 原文块 PM-1771 注）；worktree `虚拟团队/纲领/05-公共条款.md` 同步改字。
- **C-4（P3）**：交付件「纯函数」措辞改为「无副作用、无网络（每次调用重读 yaml+catalog）」。
- **C-5（P3）**：交付件行数口径改 609 行（20+53+339+197）、字符 914。
- **C-6（P0，PM 动作）**：`纲领/VERSION.md` §十三 指纹登记由 PM 在结案入库时做，dev 不动 VERSION.md。
- C-2（档 3 误伤无二次放行）不在本单返工范围，登记为后续改进。

**施工与交付**：仍在 `.worktrees/DS-DEV-737`（基线 `17ece60a`）改，交付出 `_queue/outbox/DS-DEV-737.3/`（交付件 + patch + DONE，Evidence Matrix 七列含解释器行 + 三必答），seal 后交 PM 粗评 → R11 复核。
