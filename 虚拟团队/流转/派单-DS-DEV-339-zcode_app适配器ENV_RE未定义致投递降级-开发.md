# 派单：DS-DEV-339 · zcode_app 适配器 ENV_RE 未定义致全角色投递降级（NameError 回归）

> **单号**：DS-DEV-339
> **索引**：#665
> **台账回合**：PM-1428
> **派发角色**：PM　**承接角色**：开发
> **派发时间**：2026-12-16　**优先级**：P1（自流转投递链断点，阻塞 DS-DE-296 及后续所有单进入真会话）
> **来源**：用户 2026-12-16 点名「没见到开发在工作中，投递还是没成功吧」；PM 实测定位（见 §零）
> **R11 适用**：是（适配器代码改动 + 探活/投递行为）→ **R11 预取 DS-QA-316**
> **📌 提示词见会话正文**

---

## §零 前置状态核实确认（派单前必填，不填不准派单）

| 核查项 | 核查结果 | 核查人/时间 |
|--------|----------|-------------|
| 白名单检查 | 否（不在白名单） | PM / 2026-12-16 |
| 读索引实行 | 无同主题在办单；#665 为新建行（系统线最高 #664 之后顺延） | PM / 2026-12-16 |
| 读台账最新回合 | `## 回合 PM-1427`（DS-DE-296 自动化流转死锁修复）为最新；DS-DEV-339 无历史回合 | PM / 2026-12-16 |
| 读交付件/报告 mtime | 无（新单）；病灶文件实测见下方故障复现 | PM / 2026-12-16 |
| 三源一致性 | 新单，索引/台账/交付件均无该单号，三源一致 | PM / 2026-12-16 |
| pre_dispatch_check | 已跑，人工确认三源一致，允许生成派单 | PM / 2026-12-16 20:54 |

### 故障复现（PM 实测，可原样重跑）

在仓库根执行（已 source wakeup 环境变量）：

```
.venv/bin/python - <<'PY'
import sys
sys.path.insert(0, 'orchestrator/v1')
from adapters import loader
chain, warns = loader.load_chain('dev', probe_alive=False)
a = chain[0]
print(type(a).__name__, getattr(a, '_session', None), getattr(a, '_binary', None))
print(a.probe('dev'))
PY
```

实测输出：`ProbeResult(status='unknown', detail="NameError: name 'ENV_RE' is not defined")`。

> 说明：上面的 `ENV_RE` 即本单指称的模块级常量（真实名字以 `zcode_app.py` 现有代码为准，含前后双下划线；下文统一写作「ENV_RE 常量」避免转义歧义）。

临时注入该常量后（仅内存注入，不改文件）复测：`ProbeResult(status='alive', detail='idle')` —— dev 会话本身健康，故障纯在代码。

---

## §一 任务目标

修复 `orchestrator/v1/adapters/zcode_app.py` 中 **ENV_RE 常量未定义** 的 NameError，使 `_expand()` 正常工作、`ZcodeAppAdapter.probe()` 不再抛异常，从而让 dev/de/qa 等全部走 `zcode_app` 的角色恢复真实会话投递，不再静默降级到 `fs_queue`。

### 根因（PM 已定位，开发需独立复现确认）

1. `zcode_app.py:266-275` 定义 `_expand(value)`，第 272 行调用 `ENV_RE.match(val)`，但该模块**从头到尾没有定义也没有 import 这个常量**。
2. 同目录 `loader.py:51`、`orca_cli.py:33`、`zcode_cli.py:33` 都有各自定义（正则匹配 `${VAR}` 形式），唯独 `zcode_app.py` 漏了。
3. `_expand` 在 `zcode_app.py:447` 的 `_resolve_binary` 路径里被调用；`probe()` 走该路径时抛 NameError。
4. `probe` 抛异常 → 探活状态 unknown → `_filter_dead_chain` 判定该适配器不可用 → 链降级到链尾 `fs_queue`。wakeup 记 `delivered`（channel=fs_queue），但**没有任何会话被唤醒**。

### 为什么全量测试没抓到（开发需在交付件里解释）

`test_zcode_adapters.py:358` 的 `test_e7_real_class_and_binary` 构造链时用 `probe_alive=False`，且 binary 保持 `${ZCODE_BIN}` 字面值；探活函数从未被真实调用，所以 NameError 从未触发。08:40 那批 QA 投递成功是因为当时进程内路径未触发 `_expand`（或 probe 被跳过），12:25 之后复现。

---

## §二 前两次漏洞 → 本单针对性硬化

1. **前次漏洞**：`_expand` 引入时漏了配套常量，单测因 `probe_alive=False` 未覆盖，属于「新增函数但未跑真实路径」。
   **本单硬化**：必须新增至少 1 个**真实调用 probe 且 binary 为 `${VAR}` 字面值**的用例（不允许 `probe_alive=False` 绕过），断言 probe 不抛异常且状态非 unknown。
2. **前次漏洞**：投递降级到 fs_queue 时 wakeup 仍记 `delivered`，造成「假成功」。
   **本单硬化**：交付件须说明降级到 fs_queue 时的日志可见性现状；若需改 wakeup 语义属越界（见 §七），只在交付件登记建议，不在本单实现。

---

## §三 验收门槛

### §三-A 正向门槛（必填）

| # | 判据 | 验证方法 |
|---|------|----------|
| A1 | `zcode_app.py` 中 ENV_RE 常量已定义（或从 loader 正确 import），全模块 grep 无未定义引用 | `python -c "import ast;ast.parse(open('orchestrator/v1/adapters/zcode_app.py').read())"` + 静态检查 |
| A2 | `loader.load_chain('dev', probe_alive=False)[0][0].probe('dev')` 不再抛异常，status 非 unknown | 按 §零 脚本实测 |
| A3 | 全量适配器测试通过（`pytest orchestrator/v1/tests/test_zcode_adapters.py orchestrator/v1/tests/test_adapters.py orchestrator/v1/tests/test_wakeup.py`） | pytest |
| A4 | 新增用例：真实 probe 路径 + `${VAR}` binary 字面值，断言 alive | pytest -k 新用例 |
| A5 | 修复后 `load_chain('dev')` 首适配器为 ZcodeAppAdapter 且 probe alive（不再被过滤到 fs_queue） | 实测脚本 |

### §三-B 反例门槛（必填，不得留空，不得少于 3 条）

| # | 反例 | 预期 |
|---|------|------|
| B1 | 环境变量未定义（如 `FT_DEV_SESSION` 缺失）时 `_expand` 返回 None，**不得**把 `${VAR}` 字面当 session | 返回 None / 跳过该适配器，不报 NameError |
| B2 | `probe` 遇到 sessionNotFound 仍返回 retryable=False 并降级，不误判为 alive | 断言 status 与 detail |
| B3 | 修复不得改动 `wakeup.py` / `loader.py` / `agents.yaml` 语义（只允许 `zcode_app.py` 内补常量 + 测试） | git diff 边界检查 |
| B4 | 修复后 08:40 类 QA 投递路径仍走 zcode_app，不得回归 | 复跑 QA 链构建 |

---

## §四 结论分档

- **PASS**：A1-A5 全过 + B1-B4 全过。
- **PASS_WITH_CAVEAT**：A 全过，B 中 B3 边界外改动或 B4 未复现（附说明）。
- **FAIL**：A2/A3/A4 任一不过，或引入新 NameError。

---

## §五 执行约束

1. 只改 `orchestrator/v1/adapters/zcode_app.py` 与新增测试；**不得**改 `wakeup.py`、`loader.py`、`agents.yaml`、`agents_runtime.json`。
2. 禁止放宽 probe 判定、禁止把降级日志静默化。
3. 遵循 AGENTS.md 红线：禁 `git add .` / `git add -A`；`data/` 永不进 git。
4. 修复须可复现：交付件附 §零 脚本的修复前后实测输出。

---

## §六 交付物与取证

- 交付件：`虚拟团队/流转/交付-DS-DEV-339-zcode_app适配器ENV_RE未定义致投递降级-开发.md`
- patch：`虚拟团队/流转/patch-DS-DEV-339-...-开发.patch`（含 MD5 + SHA256 + `git apply --check` rc=0）
- DONE 回执：`orchestrator/v1/state/receipts/DONE_DS-DEV-339_<时间戳>.md`
- 取证：修复前后 probe 实测输出、pytest 全量结果、新用例代码片段

---

## §七 零越权边界

- 不改 `wakeup.py` 投递语义、不改 `agents.yaml`/运行时注册表、不动 `state/**`、`sessions/**`、`data/**`。
- 不判 gate、不写复核报告（R11 由测试质量角色做）。
- 不自行 commit/push；结案由 PM 按 §十 执行。

---

## §八 后续流程

开发交付 → PM 受理三读一核 → PM 粗评 → 派 R11 DS-QA-316 → 独立复核 → 结案评审 → 结案/闭环 → git。

---

## §九 依据

- 纲领 01-状态与流程定义、03-开发规范 §六/§⑥-A、05-公共条款 §一、04-红线 R1-R12。
- AGENTS.md 第〇节会话启动模板、第二节硬规矩。
- PM-1427 台账回合（DS-DE-296 自动化流转死锁修复，发现投递降级线索）。

---

## §十 Git 结案提交锁定（派单时预填，结案人不再改）

### ① 归属线
系统线（DS-*，PM 结案）

### ② 预取编号
- 结案 commit 编号：PM-1429（PM-1428 为派单回合）
- R11 复核单：DS-QA-316

### ③ 结案判据（验收通过的硬条件）
- [ ] A1 ENV_RE 常量已定义、无未定义引用
- [ ] A2 probe 实测不抛异常、status 非 unknown
- [ ] A3 适配器 + wakeup 测试全绿
- [ ] A4 新增真实 probe 路径用例通过
- [ ] A5 load_chain('dev') 首适配器 alive
- [ ] B1-B4 反例全过
- [ ] R11 DS-QA-316 PASS

### ④ 交付物文件边界（结案 commit 时只 add 这些，禁 add . / add -A）
- `orchestrator/v1/adapters/zcode_app.py`
- `orchestrator/v1/tests/test_zcode_adapters.py`（新增用例）
- `虚拟团队/流转/派单-DS-DEV-339-zcode_app适配器ENV_RE未定义致投递降级-开发.md`
- `虚拟团队/流转/交付-DS-DEV-339-zcode_app适配器ENV_RE未定义致投递降级-开发.md`
- `虚拟团队/流转/patch-DS-DEV-339-...-开发.patch`
- `虚拟团队/流转/复核报告-DS-QA-316-独立复核-DS-DEV-339-测试质量.md`
- `虚拟团队/流转/00-任务闭环索引.md`（#665）
- `虚拟团队/05-台账.md`（PM-1428 / PM-1429）

---

*PM（本会话） · 2026-12-16 · PM-1428 · DS-DEV-339 派单。故障定性=zcode_app.py ENV_RE 常量未定义致 probe NameError、全角色投递静默降级 fs_queue；修复=补常量 + 真实 probe 路径用例；R11 预取 DS-QA-316。*
