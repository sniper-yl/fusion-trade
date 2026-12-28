# 派单 · DS-DEV-721 · seal 失败原因回传到票面（下个会话不再盲转）· 开发

> **单号** DS-DEV-721｜**索引** #726｜**派单回合** PM-1662（2026-12-27 19:32）
> **角色**：开发（DEV）｜**优先级** P1｜**线**：系统线 DS
> **基线** 以派单当日 HEAD 为准（PM 派单时贴 commit）
> **依据**：现网实证 `SL-DE-145` 18:31/18:34/18:36 连续 3 次 `seal_fail`（失败项：交付目录存在 / 交付文件存在>200B / 首行前缀 / Evidence Matrix 七列 / 三必答），每次失败只写 `_log`，**票面上没有任何痕迹** → 下一个领票会话仍按同样方式写交付件，形成盲转。

---

## §一 缺口（现状实测）

`scripts/queue_ticket.py` `cmd_seal` 失败分支（约 :853-856）：

```python
print("[seal] 失败：检查未过 → 不写 DONE、不删产物（fail-closed）", file=sys.stderr)
log_line(q, "seal_fail", tid=args.tid, role=role, attempt=attempt,
         failed=[r["item"] for r in results if not r["ok"]])
return 1
```

只有 `_log/<date>.jsonl` 留痕；`_queue/claimed/<role>/<tid>.<att>.md`（票）与回盘后的 `inbox` 票正文都没写「上次为什么没过」。

## §二 判据 T21-1..T21-4

| # | 判据 | 要求 |
|---|---|---|
| T21-1 | 失败写回票面 | seal 失败时，若票仍在 `claimed/<role>/<tid>.<att>.md`，在其 front-matter 写 `seal_fail_count`（整数，累加）与 `last_seal_fail`（失败项以 `; ` 连接，总长 ≤200 字符）；同时 stderr 打印一行「已回传票面」提示 |
| T21-2 | 成功清除 | seal 通过时把 `seal_fail_count` 置 0、`last_seal_fail` 清空（或移除两字段），DONE 照常写 |
| T21-3 | best-effort | 票文件不存在/不可写时不抛异常，只 `log_line(..., "seal_fail_note_skip")`，seal 仍按原逻辑 return 1 |
| T21-4 | 沙箱单测 | tempfile 造票 + 造失败交付件：跑 3 次失败 → `seal_fail_count=3`、`last_seal_fail` 含首个失败项；补齐后 seal 通过 → 字段归零 |

## §三 交付要求

- **patch 文件域白名单**：`scripts/queue_ticket.py`、新建 `orchestrator/v1/tests/test_dev721_seal_fail_note.py`。**禁碰** `scripts/queue_monitor.py`（另单在改）、`data/`、`虚拟团队/`、卡片、台账、索引。
- **交付件**：首行 `# 交付：DS-DEV-721 …`；三必答三字段；`## Evidence Matrix` 七列 E1–E5 实值。
- **交付落点**：`虚拟团队/流转/_queue/outbox/DS-DEV-721.1/` + `seal --tid DS-DEV-721 --role dev --repo-root /home/super/workbuddy/fusion-trade`。
- 零写库；C8 双树 `^FAILED|^ERROR` diff 为空；不 commit。

*PM · 2026-12-27 · PM-1662 · 派单 DS-DEV-721*

## R7 · PM-1687 原单返工第 2 轮（PM，2026-12-28 12:36，P1，dev）

> 末尾 R7 优先。前文首尾 PM-1662 更正为实际派单回合 PM-1669，见台账及 #726。原 T21-1 至 T21-4、两文件白名单不变。本轮**只读核验并补交**，不在共享工作区改任何代码。不以首轮已盖章代替新交付。

### §零 前置核实

| 项目 | 核查 | 结论 |
|---|---|---|
| 白名单与专项 | pre_dispatch_check.sh DS-DEV-721 rc=0 | 非白名单，hm_map 不涉及 |
| 双表及台账 | #726 执行中、#731 暂缓；PM-1669、1683、1685 | 首轮受理撤回，未放行复核 |
| 实物与三源 | 冻结清单逐项核对、正式矩阵与 Git 增量 | 交付 12-27 21:06:38、报告 23:17:19。三源吻合为退回补证；非通过 |

### §一 目标与取件

# DS-DEV-721 取件指纹（机出，禁止手抄；共 1 个 attempt 目录）

| 件 | size(B) | mtime | MD5 |
|---|---|---|---|
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/DONE_DS-DEV-721.md` | 251 | 1798376814 | `18131dfeb5e5e525216101fa35a658c6` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/patch-DS-DEV-721-seal失败原因回传票面-开发.patch` | 11844 | 1798376566 | `39c82ad85c1ef62c4b8629cf11cb42c5` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/交付-DS-DEV-721-seal失败原因回传票面-开发.md` | 4727 | 1798376798 | `5e3a7637cfba180684882d34c4cc3f67` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/证据-E1-三次失败回传票面.txt` | 801 | 1798376676 | `087def5bc3ee2f762e657eaf4141be6a` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/证据-E2-沙箱单测与回归.txt` | 382 | 1798376677 | `a6c8479203868ac9c9ac3ea7b61f4d35` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/证据-E3-patch-clean-HEAD校验.txt` | 367 | 1798376681 | `fb17d93910a30961bf660bc6b0496e85` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/证据-E4-机械体检与K1.txt` | 423 | 1798376684 | `5be1deeb124e17a0b6969b0b2786a6db` |
| `虚拟团队/流转/_queue/outbox/DS-DEV-721.1/证据-E5-交付前体检.txt` | 1079 | 1798376798 | `c17450b3deb9c00b0fe813e7c77035d3` |

- PM 主仓 `/home/super/workbuddy/fusion-trade`，master `b4d3848`。首轮生产增量已经随 `fe7ccbb` 入库。本轮核验基线为该 master 提交 `b4d3848`，其中 `scripts/queue_ticket.py` blob `3426d26b0093c3759adea8b59bd1a1d2a884d969`；未跟踪测试 `orchestrator/v1/tests/test_dev721_seal_fail_note.py` 应为 `dff10093d048ff36c606c2da5b78af3d432045ee`。核对首轮原件、基线与测试，不符即停报。本轮交付不依赖现场 722 改动，主仓若已有 722 正常差量，仅记录并区分，禁恢复、覆盖或纳入。
- 【照搬】Git `git apply -h` 的 `--reverse --check` 与 `--include`，对首轮按路径分核：生产部分在基线上反向检查，测试从首轮提取后逐字节比对。**不重套旧生产补丁**。仅在仓内独立开发树工作，展示路径、分支、基线、命令与输出，不得操作主仓暂存区。

### §三 验收与反例

1. E1 实跑沙箱 3 次失败逐次计数、分隔符和截断、成功回执及清零；E2 缺票、不可写等 best-effort 不掩盖 rc=1，无失败历史不误改。须有新输出，不复用首轮日志。
2. E3 原两路径逐项核验；本次 patch 只含相对基线尚缺的原测试一个文件，干净树正向检查和应用、解出物与实物相等。若含生产差量、722 或其它文件即退回。
3. E4 按原 C8 双树实跑，报命令、收集数与 `FAILED`/`ERROR` 节点集合差。另列干净树应用后和主仓只读对照：用 pytest 明确包含 716、718、719、720、721、pm1656_status_board 六个文件；真实样本缺失导致的 skip 逐个说明。不得以 unittest 未收集的函数式用例或跳过项算通过。若主仓共享代码在测试期间变化，注明前后指纹、待稳定后重验。
4. E5 独立沙箱体检和契约。交付首行 `# 交付：DS-DEV-721`，三必答；标题独占一行 `## Evidence Matrix`，七列 E1–E5 实值，路径/mtime/size/MD5 全核。交付前实跑 `_check_matrix` 和 `orchestrator/v1/orchestrator.py` 的 `validate_evidence_matrix(交付件路径)`，后者须 `(True, [])`。不得以 seal 成功替代正式机检。

### §五 交接与 §七 边界

- 本轮唯一交付落点 `虚拟团队/流转/_queue/outbox/DS-DEV-721.2/`：`交付-DS-DEV-721-seal失败原因回传票面-开发.md`、`patch-DS-DEV-721-seal失败原因回传票面-开发.patch`、新证据 E1–E5。附真实 patch MD5、diff --stat 和复跑说明。按原命令 seal，stage=dev，工具生成 DONE/manifest，禁止手造。未导出到 PM 可读落点即未交付。受阻原样报错，不绕检。
- 工作文件和 TMPDIR 均限仓内。零写库、不接生产库、不联网、不动生产调度。不得改派单、首轮、他单、台账、索引、卡、纲领或检查器；禁重置、暂存、提交、推送，PM 记回合。交付方与 QA 独立。

### §十 结案锁定

系统线 PM，#726；当前 PM 最大 1686，按模板预取 PM-1687，非占号，结案时记实际漂移。原 T21-1..4、上述证据、PM 重验、#731 独立 R11 与结案评审均过方可结案。代码边界仍为原两文件：生产部分只核已入库增量，待入库只含原测试。不夹带 722。
