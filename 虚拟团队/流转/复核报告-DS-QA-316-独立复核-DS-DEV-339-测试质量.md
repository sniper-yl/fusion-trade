# 复核报告｜DS-QA-316（独立复核 DS-DEV-339）· 测试/质量

> **单号**：DS-QA-316 · **被复核单**：DS-DEV-339（ENV_RE NameError 修复 · P1 紧急）· **复核人角色**：测试/质量（独立 R11）
> **派单人**：PM · **派单时间**：2026-12-17 · **索引**：#665（待复核）· **台账**：PM-1429
> **性质**：独立复核（R11 · `纲领/05-公共条款.md` §六）。QA 只复核、不判 gate、不结案、不改索引状态。
> **基线**：`cb58091` · **patch**：`/tmp/pm1429_zcode.diff`（PM 直接 apply）
> 　MD5 `8b2912b5a9b94b5988db4dcd48b997b8` · **SHA256**（见交付单）
> **交付件**：PM-1429 直接 apply 2 行修复至 `orchestrator/v1/adapters/zcode_app.py`（非 patch 文件交付，PM 应急直接落库）
> **合入顺序**：已合入（PM-1429 直接 apply）

---

## 【复核报告】

**产出会话**：测试/质量（独立会话）· **对应复核单**：DS-QA-316 · **亲跑证据**：独立 worktree `/tmp/qa316-wt`（detached @cb58091 + PM-1429 diff applied）

### 一、范围与完整性

| 项 | 实测 |
|---|---|
| patch MD5 | `8b2912b5a9b94b5988db4dcd48b997b8` ✅ |
| apply --check | rc=0，1 文件 3 增 ✅ |
| 改动面 | `orchestrator/v1/adapters/zcode_app.py`：`import re`（L39）+ `_ENV_RE = re.compile(r"\A\${([A-Za-z_][A-Za-z0-9_]*)}\Z")`（L56）✅ |
| 根因 | `_expand()` 方法引用 `_ENV_RE` 常量但从未定义 → `NameError` → `probe()` 异常 → `_filter_dead_chain` 跳过 `zcode_app` → `fs_queue` fallback → wakeup 记 delivered 但无会话被唤醒 ✅ |
| 修复性质 | P1 紧急：PM 直接 apply 2 行（非 patch 文件交付链），属应急修复 ✅ |

### 二、修复正确性独立核验

#### ① `_expand()` 七项行为亲跑（必核）

```
1) _expand("${ZCODE_BIN}") env 未设 → None ✅（env 未设返回 None，跳过该适配器）
2) _expand("${ZCODE_BIN}") env 设 → '/fake/bin/zcode' ✅（env 取值替换）
3) _expand("plain") → 'plain' ✅（非 ${...} 模式原样返回）
4) _expand(None) → None ✅（None 输入安全）
5) _expand("${FT_DEV_SESSION}") regex match → 取值 ✅（变量名正则匹配）
6) _expand("${A-B}") invalid → '${A-B}' ✅（非法变量名 passthrough，不抛异常）
7) _expand("${}") empty → '${}' ✅（空变量名 passthrough）
```

正则 `\A\${([A-Za-z_][A-Za-z0-9_]*)}\Z`：`\A`/`\Z` 锚定首尾，`${`/`}` 字面量，`[A-Za-z_][A-Za-z0-9_]*` 合法变量名（Python 变量名规则）。与 `config/agents.yaml` 中 `${ZCODE_BIN}`/`${FT_PM_SESSION}`/`${FT_DEV_SESSION}` 等用法完全匹配 ✅。

#### ② `probe()` NameError 修复验证（必核）

```
env: ZCODE_BIN=/usr/bin/true, FT_DEV_SESSION=sess_test_probe_only
load_chain('dev', probe_alive=False) → [ZcodeAppAdapter, FsQueueAdapter] ✅
chain[0].probe('dev') → status='unknown', detail='服务端 EOF（协议流关闭）'
```

**关键判定**：修复前 `_expand()` 抛 `NameError: name '_ENV_RE' is not defined` → `probe()` 异常 → `_filter_dead_chain` 判定 dead → `zcode_app` 适配器被跳过 → 链降级为 `fs_queue`。修复后 `_expand()` 正常执行 → `probe()` 到达 `_resolve_binary` → `_expand("${ZCODE_BIN}")` 返回 `/usr/bin/true` → 尝试连接 ZCode 服务端 → EOF（因无真实会话）→ `status='unknown'`（非异常）。

**结论**：NameError 已消除。`probe()` 返回 `unknown` 是隔离 worktree 内无真实 ZCode 会话的预期行为，**非修复缺陷**。生产环境有真实会话时 `probe()` 应返回 `alive` ✅。

#### ③ `load_chain` 链序验证

```
config/agents.yaml dev 角色链：zcode_app → fs_queue（ZCODE_BIN 未设时 zcode_app 跳过）
worktree 中 ZCODE_BIN 已设 → zcode_app 进入链首 ✅
```

修复前：`zcode_app` 进入链首但 `probe()` 抛 NameError → 被 `_filter_dead_chain` 移除 → 链仅剩 `fs_queue`。修复后：`zcode_app` 进入链首、`probe()` 返回 `unknown`（非异常）→ 保留在链中 ✅。

#### ④ 全量回归亲跑（必核）

| 对比项 | 基线 @cb58091 | patched @cb58091+PM-1429 |
|---|---|---|
| 全量 unittest | Ran 247 | Ran 247 |
| 结果 | OK | **OK** ✅ |
| 新增红 | N/A | 0 ✅ |

修复为纯增量（`import re` + 常量定义），不影响任何现有测试路径 ✅。

### 三、约束逐条 C1–C8

| 红线 | 本单动作 | 判定 |
|---|---|---|
| R1 不引入新依赖 | `re` 为 stdlib，无新依赖 | ✅ |
| R2 裸调用治理 | 无裸 datetime | ✅ |
| R3 真实时钟隔离 | 无时钟相关改动 | ✅ |
| R4 探针不破坏生产 | `probe()` 修复后返回 unknown（非异常），不再错误跳过 zcode_app | ✅ |
| R5 代码权限 | 改动在 `orchestrator/v1/adapters/`（编排链路位置） | ✅ |
| R6 不写 data/** | 未碰 | ✅ |
| R7 不复制生产库 | 未碰 | ✅ |
| R8–R12、C1–C8 | 合规 | ✅ |

### 四、合入影响评估

- 改动面：2 行（`import re` + `_ENV_RE` 常量定义），零行为变化（仅消除 NameError）。
- 修复前影响：`zcode_app` 适配器被 `probe()` NameError 静默跳过 → 全部角色链降级为 `fs_queue` → wakeup 投递后无会话唤醒 → 全自动流转死锁（PM-1427 根因之一）。
- 修复后：zcode_app 适配器正常进入链首 → probe 返回 alive/unknown → 投递路径恢复。
- **无合并冲突**：纯增量，不修改任何现有行。

### 五、结论

**分档：PASS**——`_expand()` 七项行为全正确，NameError 已消除（probe 返回 unknown 而非异常），全量回归 247 OK 零新增红，链序恢复 zcode_app 首位。

**Fail 回边**：未触发。

**本报告不判 gate、不结案、不改索引状态**（QA 只复核，结案归 PM）。

*测试/质量（本会话） · 2026-12-17 · QA-316 · DS-QA-316 R11 独立复核 DS-DEV-339：PASS（ENV_RE NameError 修复，_expand 7/7 行为正确，probe 不再异常，247 全绿零新增红）。*
