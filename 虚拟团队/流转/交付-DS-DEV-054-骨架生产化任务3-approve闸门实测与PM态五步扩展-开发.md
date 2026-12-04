# 交付：DS-DEV-054 · 骨架生产化任务3（approve 签字闸门实测 + PM 态五步扩展）

> **产出会话**：开发（真独立执行会话，非 PM/守门人/测试自兼、非编排子代理）
> **派单**：`虚拟团队/流转/派单-DS-DEV-054-骨架生产化任务3-approve闸门实测与PM态五步扩展-开发.md`（索引 #542 · 台账 PM-949 · 2026-12-03）
> **执行**：开发独立会话 · 2026-12-03
> **状态**：E1~E8 全过 + 反例 C1/C2/C3 全过；单测 46/46 全绿；活体实测 7 项 ✓ 0 ✗；任务2 成果不回退；待 PM 受理（R11 预取 PM-950）

---

## ⚠️ 首屏 · 结论先行

1. **验收全过**：E1（未签字推不过去）/ E2（闸门三拒）/ E3（--back-to 打回）/ E4（PM 五步映射对照纲领01 §三逐节点一致）/ E5（受理不过打回）/ E6（done_inbox 二元键）/ E7（既判豁免名单两向）/ E8（proto 零污染）；反例 C1/C2/C3 全过。
2. **实测方式**：活体实测（夹具单 DS-DE-0541 + v1 内 override 样例，12 段流程）+ 单测 46 项。**夹具单号不占真实编号、不入索引/台账**。
3. **实现要点**：新增 `sign_gate.py`（纯逻辑层：三拒/五步子步/受理检查/映射自检）+ `orchestrator.py` 接线（`sign` 子命令、闸门态 advance 拒绝推进+hold+报警、pm_step 子步前进、R11 待办生成、done_inbox 二元键消费）+ `three_read.py`（R11.1 倒挂两向）+ `config/justified_exceptions.json`（PM 维护名单，空起步）。

---

## 【交付】

- **任务对应**：DS-DEV-054 骨架生产化任务3（系统线，PM 派单；索引 #542）
- **线别**：系统线
- **改了什么**（git 改动文件清单；`orchestrator/v1/` 内，生产代码）：
  - `orchestrator/v1/sign_gate.py`（**新增** 7613B：闸门三拒/五步子步序/受理检查/五步↔纲领01 §三 映射自检）
  - `orchestrator/v1/orchestrator.py`（sign 子命令 + 闸门 hold/alarm + pm_step 前进 + R11 待办 + done_inbox 二元键消费 + board 子步展示）
  - `orchestrator/v1/three_read.py`（R11.1 倒挂两向：名单内→警告，名单外→hold）
  - `orchestrator/v1/v1bridge.py`（done_inbox 键 = `(单号,阶段)` 二元组）
  - `orchestrator/v1/config/justified_exceptions.json`（**新增** 547B：既判豁免名单，PM 维护，空起步）
  - `orchestrator/v1/test_sign_gate.py`（**新增** 7338B：E2/E4/E5/E7 单测）
  - `orchestrator/v1/test_done_guard.py`（E6 键断言 + 双阶段并存测试）
  - 取证 `data/dsdev054/`（活体输出/live_test.sh/E8 前后 md5/取证清单）；夹具 `orchestrator/v1/tests/fixtures/dsdev054/`（v1 内，不入权威）
  - **零改动**：`orchestrator/proto/`（E8 md5 前后一致）、`src/`、生产库、权威三件（变化系并行 PM 会话，见 §六）
- **怎么验收**：§二 E1~E8 真实命令+输出；§三 反例 C1~C3；§五 取证
- **自查结果**：E1~E8 全过、C1~C3 全过、46/46 单测全绿、零越权全过；迭代 2 轮（accept 分支无条件追加打回文案的 bug→修；pm_step 不前进→修）
- **数据口径声明**：本轮**未动任何数据清洗/填充逻辑**——纯骨架代码 + 测试夹具；生产库零连接（活体测试走 v1 内 override 样例，不读写真实索引/台账/流转区）
- **指标来源声明**：本轮**未动指标计算**——不涉 `src/indicators/`、`src/factors/`；五步映射以 `纲领/01-状态与流程定义.md` §三 流程链为**活文对照**（selfcheck 运行时读原文，非硬编码副本）
- **未成交/未执行记录**：本单为流程骨架代码，**不涉及回测、不产生信号**，无「信号触发但未成交」记录（N/A）
- **遗留/风险**：见 §七（4 项登记）

---

## 一、E1~E3：approve 签字闸门实测（活体，夹具单 DS-DE-0541）

命令：`bash data/dsdev054/live_test.sh`（脚本自 cd orchestrator/v1；输出 `data/dsdev054/live_output.txt`）

### E1 未签字推不过去 ✅

```
$ python3 orchestrator.py advance --only DS-DE-0541     # dev DONE 校验通过 → pm-review
  ✅ DS-DE-0541: DONE 校验通过（执行方自落盘）→ dev→pm-review（回执归档 state/receipts/DONE_DS-DE-0541.md）

$ python3 orchestrator.py advance --only DS-DE-0541     # 未签字
  🖊 DS-DE-0541: pm-review/accept 未签字 → 拒绝推进（hold=await_sign + 报警；签者 pm）
--- hold ---
- 闸门态 pm-review（子步 accept）未签字 → advance 拒绝推进；须 pm 执行 sign 后才可过闸（DS-DEV-054 E1，骨架不代签）
--- alarm ---
{"at": "2026-12-03T09:22:52Z", "task": "DS-DE-0541", "reasons": ["await_sign@pm-review/accept"]}
```

### E2 闸门三拒 ✅

```
C1 无 --who：$ python3 orchestrator.py sign --id DS-DE-0541 --reason x
  （argparse required 拒：the following arguments are required: --who）exit=2

C2 打回无 reason：$ orchestrator.py sign --id ... --who pm --back-to dev
  ⛔ 闸门三拒：打回无 reason（--reason 必填）——拒绝打回   exit=2

C3 非闸门态（手工置 dev）：$ orchestrator.py sign --id ... --who pm --reason x
  ⛔ 闸门三拒：单不在闸门态（当前 dev；闸门态=pm-review/test-review）  exit=2
  C3 ✓ 非闸门态 sign 被拒，态未动
```

### E3 --back-to 打回 ✅

```
$ orchestrator.py sign --id DS-DE-0541 --who pm --back-to dev --reason "E3 打回实测"
  🔁 DS-DE-0541: 由 pm 打回至 dev，history 已记 who/reason/back_to   exit=0

E3 ✓ history 三字段全量: {"event": "sign_back_to", "to": "dev", "at": "2026-12-03T09:22:53Z",
                          "who": "pm", "reason": "E3 打回实测", "back_to": "dev"}
```

---

## 二、E4/E5：PM 态五步映射 + 受理检查

### E4 五步映射（对照纲领01 §三 流程链逐节点）✅

单测（活文对照）：

```
$ python3 -m unittest -v test_sign_gate.TestFiveStepMapping
test_flow_chain_map_covers_all_nodes ... ok
test_selfcheck_passes_on_real_authority ... ok        ← 真 纲领01 §三 原文对照通过
test_selfcheck_detects_missing_node ... ok
test_selfcheck_detects_wrong_label ... ok
test_pm_steps_order_locked ... ok
```

五步映射表（`sign_gate.FLOW_CHAIN_MAP`，①~⑦ 恰好覆盖，selfcheck 运行时对照 01 §三 原文）：

| 纲领节点 | v1 节点 | 说明 |
|---|---|---|
| ① 派单 | check | 任务单落盘 + PENDING 投递 |
| ② 执行 | dev | DONE 执行方自落盘、骨架只校验 |
| ③ 受理检查 | pm-review/accept | 交付件齐全+三必答，不过打回 dev |
| ④ 粗评 | pm-review/review | PM 判定（--verdict），fail 打回 dev |
| ⑤ 独立复核 | test | r11 派 R11 待办→转 test；QA DONE→test-review |
| ⑥ 结案评审 | test-review/close | 对照 R11 报告结论，派单方签字通过转 done |
| ⑦ 结案 | done | 验收通过 |

活体验证（五步全链，实测输出）：

```
sign accept  → ✅ 受理检查通过 → pm-review，下一步子步 review
sign review  → ✅ 粗评通过 → pm-review，下一步子步 r11（派 R11）
sign r11     → 📨 派 R11 待办（state/todo/R11_DS-DE-0541.md）→ test，等 QA 报告
advance      → ✅ DONE 校验通过 → test→test-review
sign close   → ✅ 结案评审通过（对照 R11 报告）→ done=结案
五步全链 ✓ → done
```

索引态同步段（骨架 test=待复核 vs 夹具索引「执行中」→ **三读一核正确判漂移 hold**——三源一致门在干活，实测留痕）。

### E5 受理不过打回 ✅

```
# 交付件换成派单拷贝（首行「# 派单」非「# 交付」）
$ orchestrator.py sign --id DS-DE-0541 --who pm --step accept --reason 受理检查
  ⛔ 受理检查不过（交付-DS-DE-0541-坏.md）：首行非「# 交付」…缺三必答字段「数据口径声明」…「指标来源声明」…「未成交」→ 打回 dev（派单 §三 E5）  exit=1
E5 ✓ 坏交付件 → 受理不过 → 打回 dev
```

---

## 三、反例 C1~C3（三条全过）

| # | 反例 | 期望 | 实测 | 结果 |
|---|---|---|---|---|
| C1 | 未签字仍推进 | 拒 | E1b：advance → hold=await_sign + alarm，态不动 | ✅ |
| C2 | 五步压缩回单态 | 拒 | `sign --step r11`（accept 态）→「五步不可压缩/跳步：应签子步 accept，收到 r11」exit=2，态未动 | ✅ |
| C3 | 名单外倒挂放行 | 拒 | E7 单测：名单外倒挂 → reasons 含「R11.1 时序倒挂未在豁免名单」→ hold 停单 | ✅ |

---

## 四、E6/E7/E8

### E6 done_inbox 二元键 + 任务2 成果不回退 ✅

- `v1bridge.collect` 写键 `state/done_inbox/<单号>__<阶段>.json`；orchestrator advance 双侧消费（新二元键 + 兼容清历史单键）。
- 单测：`test_two_stage_keys_coexist`（dev 已收后再收 test，两键并存不覆盖）✓；`test_accepted_moves_only`（键断言更新）✓；46/46 全绿（含任务2 既有 27 项不回退）。

### E7 既判豁免名单两向 ✅

- `config/justified_exceptions.json`（PM 维护，空起步）+ `three_read.load_exceptions()`。
- 单测：`test_in_list_is_warning`（名单内倒挂→警告不 hold）✓ / `test_out_of_list_is_hold`（名单外→hold）✓ / `test_ok_timing_neither`（正常时序两不触发）✓。

### E8 权威三件 + 原型 ✅

```
$ diff e8_md5_before.txt e8_md5_after.txt   # proto 13 文件段
（空）→ proto 零污染 ✓
权威三件 md5 变化 → 归因：并行 PM 会话（PM-949 写索引行 #542、PM-953/DE-272 台账回合在本单执行窗口内追加），
本单零写（本单全部写操作经 safeio 限制在 orchestrator/v1/ 内，权威三件在 safeio 黑名单）
proto mtime 全部早于派单 mtime（13:46）✓
```

---

## 五、取证清单（`data/dsdev054/`，不入 git）

```
   8911  live_test.sh              ← 活体实测脚本（可复跑）
   7687  live_output.txt          ← 12 段全量输出（7 ✓ / 0 ✗）
   1350  e8_md5_before.txt        ← E8 基线（权威三件+proto 13 文件）
   1350  e8_md5_after.txt         ← E8 终态（proto 段 diff 空）
     47  evidence_summary.txt     ← 取证清单+改动文件+E8 归因
   19345 总计（6 文件全非零）
```

单测全量：`cd orchestrator/v1 && python3 -m unittest -q test_state_map test_done_guard test_sign_gate` → `Ran 46 tests … OK`。

---

## 六、零越权自证

- **生产代码只改 `orchestrator/v1/`**（git status 交叉：orchestrator/ 整目录未跟踪文件系任务1/2 遗留工作区快照，本单在其内增量）；`orchestrator/proto/` 零改动（E8 md5 前后一致）。
- **制度前提不变**：骨架不持状态权（safeio 黑名单机械拦权威三件）、DONE 只校验不代写（任务2 `test_done_guard` 27 项全绿未回退；本单 sign 的 R11 待办/hold/history 均为骨架态文件，非权威三件）。
- **生产库零连接**：活体测试全走 v1 内 override 样例（夹具索引/台账/flow 目录），不读写真实索引/台账/流转区。
- **不碰在办单**：#540/#541/#529/#505 未触碰；并行会话对权威三件的写入（PM-949/PM-953/DE-272）非本单所为，如实归因。
- **不 git commit/push**（派单 §二）。

### 完成汇报三行实况

1. **交付件**：`虚拟团队/流转/交付-DS-DEV-054-骨架生产化任务3-approve闸门实测与PM态五步扩展-开发.md`（首行「# 交付：DS-DEV-054」，mtime 见落盘 stat）
2. **取证**：`data/dsdev054/` **6 文件 19,345 字节**全非零；单测 **46/46 OK**；活体 **7 ✓ / 0 ✗**
3. **关键验收命令原样输出**：`bash data/dsdev054/live_test.sh`（exit=0；E1 hold+alarm / E2 三拒 exit=2×3 / E3 history 三字段 / E5 打回 exit=1 / 五步全链→done / C3 已结案拒签）

---

## 七、遗留/风险（4 项登记）

1. **真实流转区 43 例 R11.1 倒挂待 PM 处置**：实测扫描真实流转区，**43 份复核报告 mtime 早于其复核单/派单**（QA-175 仅其一）。E7 名单空起步 → 骨架下次真实 advance 遇到倒挂将 hold 停单（从严，符合 QA-186 建议①）。**须 PM 逐条裁定后登记 `justified_exceptions.json`**（既判豁免）或补时序修正——此为本单上线后第一动作，建议 PM 受理时同步排期。
2. **夹具残留**：活体测试夹具单 DS-DE-0541 终态留 `tasks/done/`（与任务1/2 先例一致：DS-DE-256/DS-DEV-051/052 均留）；`sessions/{de,qa}/PENDING_*` 残留同先例。re-run 脚本自带清理+夹具重置段。
3. **签者归属裁定**：五步③④⑥ 签字人取「派单方」（DS→pm / SL→gk 守门人），依据纲领01 §三（受理/粗评/结案评审均为派单方动作）。若 PM 认为 test-review 结案评审应由 QA 签（谁复核谁结案口径），`sign_gate.SIGN_ROLE` 一处可改——已登记供裁定。
4. **advance 无 --only 时全量处理**：多任务并发时闸门 hold 逐单进行（幂等 hold 不刷档），行为已实测；如后续任务4（DS-DEV-055）全链单测需要，可在 tick 场景再验。

---

*开发 · 2026-12-03 · DS-DEV-054 · approve 闸门实测 + PM 态五步扩展 · 系统线 · 待 PM 受理（R11 预取 PM-950）*
