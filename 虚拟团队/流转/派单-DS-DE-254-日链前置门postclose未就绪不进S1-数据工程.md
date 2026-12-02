# 派单：DS-DE-254 · 日链前置门：postclose 未就绪不进入 S1

> **单号**：DS-DE-254　**索引**：#530　**台账回合**：PM-877
> **派发角色**：PM（系统线）　**承接角色**：数据工程
> **任务性质**：**执行（链路前置门 · 最小改动）**
> **立单时间**：2026-12-02 10:2x　**优先级：P0（今晚 20:40 前生效）**

---

## §零 前置

- [x] `pre_dispatch_check.sh DS-DE-254` EXIT=0；`DS-DE-254`/`#530`/`DE-259` 均 0
- [x] DS-DE-249 已交付：`postclose --check-only` 未就绪 → exit 1；monitor failed 可见
- [x] **缺口**：daily-chain 20:40 的 `depends_on` 只到 `S0_upstream_arrival`（TDX `_ready`），**不依赖 postclose**。若 20:30 postclose 因 adj<5000 退出 1，20:40 链仍会跑 S1→S2→S2b→S7，可能在未就绪数据上产出派生/快照/判定。

## §一 任务目标

在 daily-chain 增加 **S0b 前置门**：调用 `postclose --check-only`，未就绪则**链停止、不进入 S1**，失败可见并返回非 0；就绪则原链路不变。

## §二 范围

### ✅ 做

| # | 内容 |
|---|---|
| **R-1** | `config/daily_chain.yaml`：在 `S0_upstream_arrival` 之后新增 step `S0b_postclose_ready`，`cmd: ".venv/bin/python scripts/dsde231_postclose_refresh.py --check-only"`，`depends_on: ["S0_upstream_arrival"]`，`must_run: false`（失败即阻断下游，不强制继续） |
| **R-2** | `scripts/run_daily_chain.py`：若编排器不识别“无产出、仅退出码”的 step，补最小支持（如 `gate: true`），**不得改动现有 S1~S7 命令/依赖/健康报告结构**；若已支持则零代码，仅改 yaml |
| **R-3** | 反例 C1~C3：未就绪 → 链在 S0b 停止、S1 未执行、exit≠0；就绪 → S1 正常；非交易日 → 按既有语义 skip/exit 0 |
| **R-4** | 取证 `data/dsde254/`：yaml diff、链 run json（S0b 失败/成功两态）、S1 未执行的证据 |

### ❌ 不做

- ❌ 不改 `dsde231_postclose_refresh.py`（重用 `--check-only`）
- ❌ 不改 5000 门槛、不改 adjfactor/dsde155/dsde119/dsde122
- ❌ 不改 S1~S7 的命令与依赖顺序、不改健康报告字段
- ❌ 不改 unit/timer、不 sudo、不写库、不 git add
- ❌ 不安装/不触发今晚的真实链路（由 DS-DE-253 值守）

## §三 验收（命令+输出）

| # | 判据 |
|---|---|
| **E1** | yaml 解析成功；S0b 位于 S0 与 S1 之间；S1 的 depends_on 含 S0b 或 S0b 失败阻断 |
| **E2** | `run_daily_chain --dry-run`（或等价）显示 S0b 先于 S1；就绪时两态均通过 |
| **E3** | C1：`--check-only` exit 1 → S1 **未执行**、run json 记录 S0b failed、链 exit≠0 |
| **E4** | C2：exit 0 → S1 正常执行；C3 非交易日 → exit 0/skip，无 failed |
| **E5** | `git diff --name-only` 仅 `config/daily_chain.yaml`（+必要时 `run_daily_chain.py`） |
| **E6** | 三必答；E7 零写库、零 sudo、零 unit 变更 |

## §四 约束

- 只读调用 `--check-only`，**不得**因本门触发 postclose 流水线
- 失败语义：就地停止并 exit≠0，**不得**跳过 S0b 继续
- 取证落 `data/dsde254/`（不入 git）

## §五 交付物 + 提示词

1. 交付件：`虚拟团队/流转/交付-DS-DE-254-日链前置门postclose未就绪不进S1-数据工程.md`
2. 取证：`data/dsde254/`
3. 台账：**DE-259**（`^## 回合 DE-259`=0）

```text
① 身份：FusionTrader 虚拟团队 · 数据工程
② 任务：执行 DS-DE-254 —— daily-chain 增加 S0b postclose 就绪前置门
③ 性质：新派单（链路前置门 · 最小改动）
④ 口径：在 config/daily_chain.yaml 的 S0 后加 S0b（cmd=.venv/bin/python scripts/dsde231_postclose_refresh.py --check-only，depends_on=[S0_upstream_arrival]，must_run=false）；未就绪必须阻断 S1 并 exit≠0；就绪/非交易日语义不变；不改 postclose/阈值/S1~S7/unit；不写库、不 sudo、不 git add。C1~C3 附命令+输出。
⑤ 产出：交付件落 虚拟团队/流转/交付-DS-DE-254-日链前置门postclose未就绪不进S1-数据工程.md；取证 data/dsde254/；台账 DE-259（grep 自证=0）。
```

## §六 后续

交付 → PM 粗评 → **必派 R11**（验证 S0b 失败时 S1 确实不跑）→ 结案（预取 **PM-879**）。

## §七 依据

- `config/daily_chain.yaml`（S0→S1…S7 依赖）
- DS-DE-249 交付（`--check-only` 未就绪 exit 1）
- 今晚 DS-DE-253 值守（20:30→20:40）

## §八 Git 结案锁定

| 项 | 内容 |
|---|---|
| 归属线 | ☑ 系统线（结案人＝PM） |
| 预取结案 | **PM-879** |
| 边界 | `data/` 不入 git；零 sudo；不改既有 S1~S7 |
