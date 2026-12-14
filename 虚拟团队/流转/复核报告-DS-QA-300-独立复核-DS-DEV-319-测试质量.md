# 复核报告：DS-QA-300 · 独立复核 DS-DEV-319（自流转适配层 M6：定时器接线切换到 wakeup.py + 端到端演练）

【复核报告】
产出会话：测试/质量（独立会话）
独立性声明：本报告由测试/质量会话独立产出，不采信开发/PM/守门人自述；所有数字/结论均由复核方独立重跑或构造探针得到，附可复跑命令与落盘输出。
复核对象：DS-DEV-319（索引 #647 / PM-1366）交付件 `虚拟团队/流转/交付-DS-DEV-319-自流转适配层M6-定时器接线与端到端演练-开发.md` + `虚拟团队/流转/接线说明-DS-DEV-319-M6定时器切换wakeup-开发.md` + `虚拟团队/流转/DS-DEV-319.patch` + 代码 `orchestrator/v1/drill/m6_e2e_drill.py`（41,150 B / MD5 `b491a3c3f6d133ff0b6908e6b49051f4`）+ `orchestrator/v1/config/cron_wakeup.sh.example`（1,829 B / MD5 `2bd3e1d111fc4492939036caa83250a7`）
对应复核单：`虚拟团队/流转/复核单-DS-QA-300-独立复核-DS-DEV-319-测试质量.md`（mtime 2026-12-14 13:11:15 +0800）
本报告 mtime：见落盘 stat；晚于复核单 13:11:15 与交付件 13:01:35（R11.1 时序通过）
复核性质：R11 独立复核（文档 + 离线演练脚本 + 薄壳样例；不改核心、不跑真实 24h）
复核基线：patch 基线 `358c3e0`；干净环境 = `git archive 358c3e0` → `/tmp/qa300-clean` + `git apply DS-DEV-319.patch`；原样基线对照 `/tmp/qa300-base`；证据 `/tmp/qa300-evidence/`；探针 `/tmp/opencode/qa300_*`。按复核单 §三.1「在你自己的干净环境」执行；正式产出全部写回仓库内，未改 PM 主仓源码/数据/索引/台账/流水，未 commit/push。
派单方：PM；上游：DS-DEV-319（PASS_WITH_CAVEAT，2026-12-14 13:01）；PM 粗评 PASS_WITH_CAVEAT（四模式 13/13）

---

## 〇、输入核验与 C3/C4 独立裁决

| 项 | 独立实测（size / MD5 / mtime） | 裁决 |
|---|---|---|
| `DS-DEV-319.patch` | 71,603 B / `cfc6e5be2fd6b5638bc24f6e3ea7d166` / 12:58:25 | `git apply --stat` = 4 文件新增（cron 样例、演练脚本、交付件、接线说明），1267+ / 0−，无修改型变更 |
| `orchestrator/v1/drill/m6_e2e_drill.py` | 41,150 B / 847 行 / `b491a3c3f6d133ff0b6908e6b49051f4` / 12:49:35 | patch 内嵌 blob（`git apply` 后实测）与 PM 主仓实测**逐字节一致**，与复核单记载一致 |
| `orchestrator/v1/config/cron_wakeup.sh.example` | 1,829 B / 36 行 / `2bd3e1d111fc4492939036caa83250a7` / 12:49:35 | 与交付件/复核单声明一致 |
| `DS-DEV-319.patch.new` | 0 B / 12:51:33 | C4 残留，未纳入 patch、未入库；本复核未提交（符合「不入库」要求） |
| 交付件 §一 #1 / §六 E1–E8 | 记 825 行 / 39,769 B / `07f41a2f581c4f7376a05a3384cdbf6c` | **C3 裁决：报告字段 stale、交付物自洽**。非「交付物被篡改」：patch blob 与 PM 主仓代码同为 41,150 B / `b491a3c3…`；交付件 13:01 落盘晚于 patch 12:58 与代码 12:49，却仍写旧值，属交付件未同步更新。作为 CAVEAT 登记（见 §五-C1），请 PM/开发归零字段，不影响代码放行。 |

交接完整性（复核单 §三.6）：patch + 交付件 + 接线说明 + 两代码文件均在 PM 主仓 `虚拟团队/流转/` 与 `orchestrator/v1/` 内；非 PM worktree 交接路径满足。`.patch.new` 0 字节残留按 C4 不入库。

---

## 一、功能与测试

### 1. 四模式正式命令（§三.1，每模式 `--repeat 3`）

```
cd /tmp/qa300-clean/orchestrator/v1
for m in fs_queue null explode fail-delivery; do
  echo "===== MODE=$m ====="
  python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode "$m" --repeat 3
  echo "RC=$m:$?"
done
```

落盘：`/tmp/qa300-evidence/four_modes.log`（另存 `mode_fs_queue.log` / `mode_null.log` / `mode_explode.log` / `mode_fail-delivery.log`）。独立实测：四模式各 **13/13 PASS、15 步阶段序列符合预期、rc=0**；fs_queue/null/explode 序列 `inbox→check×3→pm-review×3→test×6→test-review×2→done`；fail-delivery 序列末态 `dev`（闸门三拒，未进 done，符合 R2）。脚本打印的 `delivered=0 条` 是 `main()` 在 `d.exit()` 清理沙箱**之后**再读 `wakeup.jsonl` 所致，非投递失败（见 §四-R3 独立取证）。

### 2. E7 回归（§三.3，`python3 -I` 在干净副本）

```
cd /tmp/qa300-clean/orchestrator/v1
python3 -m unittest test_done_guard tests.test_adapters tests.test_min_loop_contract \
  tests.test_wakeup tests.test_writeback tests.test_validate_deliverable_head
```
输出：`Ran 94 tests in 1.458s / OK`（41 + 12 + 41 其余四套件，合计 94 OK）；落盘 `/tmp/qa300-evidence/e7_unittest.log`。注意 `test_done_guard` / `tests.test_writeback` 会向所在副本的 `state/violations.jsonl` 追加既有行为记录；本次在 `/tmp/qa300-clean` 执行，未污染 PM 主仓。

### 3. 核心零改动（独立比对，不采信交付件自述）

```
git apply --stat 虚拟团队/流转/DS-DEV-319.patch      # 4 文件新增，修改型变更 0
git diff --name-only 358c3e0 -- orchestrator/v1/wakeup.py orchestrator/v1/orchestrator.py \
  orchestrator/proto orchestrator/v1/adapters orchestrator/v1/safeio.py \
  orchestrator/v1/v1bridge.py orchestrator/v1/state_map.py orchestrator/v1/three_read.py \
  orchestrator/v1/sign_gate.py orchestrator/v1/heartbeat.py
# → 输出为空
diff -rq -x __pycache__ -x '*.pyc' /tmp/qa300-base/<上述路径> /tmp/qa300-clean/<上述路径>
# → 全部 IDENTICAL（adapters 首次 DIFF 仅由测试生成 __pycache__，排除后一致）
```

结论：新增文件均在 `drill/`、`config/` 与交付文档；`wakeup.py` / `orchestrator.py` / `proto/` / `adapters/` / 核心六文件 / `safeio.py` 全部零改动。

### 4. 功能缺陷（独立发现，非阻断）

- **O2（可选诊断选项 `--keep/--root`）**：`m6_e2e_drill.py:803` 的打印行对 `d.jsonl("state/wakeup.jsonl")` 返回的全部记录直接取 `r['channel']`；沙箱保留时日志中第 3 条 `event=skipped` 记录无 `channel`，触发 `KeyError: 'channel'` 并以 rc=1 退出。默认命令（无 `--keep`）在 `d.exit()` 已删除沙箱，故该行读到空列表、不触发；正式四模式 13/13 与 R3 实证不受影响。属演练脚本诊断路径潜在缺陷，建议另单修复（本单 R11 禁改交付代码，不在本复核范围）。取证：`/tmp/qa300-evidence/r3_explode_keep.log`、`expkeep/m6drill_explode_*/state/wakeup.jsonl`。

---

## 二、红线与约束（独立复核）

### 红线 R1–R12 + R11.1

| 项 | 判定 | 依据 |
|---|---|---|
| R1 禁造数 | 通过（仅离线夹具） | 演练夹具 `DS-DEV-3190` / 索引 #9901 / PM-9901 为明示合成单，全部写入沙箱；快照比对实盘 `state/`/`tasks/`/`sessions/` 零写入（§三-E4） |
| R2 滑点 | 不适用 | 无回测/成交/滑点路径 |
| R3 迭代轮数 | 不适用 | 策略线约束，本单系统线 |
| R4 indicators 共用 | 不适用 | 未触及 `indicators/` |
| R5 双管线口径 | 不适用 | 未触及策略/因子管线 |
| R6 因子上限 | 不适用 | 未触及因子 |
| R7 更正注记优先 | 通过 | 按 AGENTS.md R7 更正注记与纲领现行版核对；C3 以 patch blob 实测优先于交付件旧字段 |
| R8 计划字段开仓前 | 不适用 | 无开仓/交易路径 |
| R9 未成交计入 IS | 不适用（类比项见 R5 CAVEAT） | 无 IS 计算；真实平台投递未实测已登记缺口 |
| R10 模拟盘按正式标准 | 不适用 | 无模拟盘功能 |
| R11 独立复核只能由测试质量产出 | 通过 | 本报告由测试/质量会话独立产出；开发/PM 自述均未采信；未代写开发交付件；DONE 回执由本 QA 会话自行落盘 |
| R11.1 首屏三要素 + mtime | 通过 | 首屏含产出会话/复核对象/对应复核单；mtime 晚于复核单 13:11:15 与交付件 13:01:35 |
| R12 策略线禁 DS 前缀 | 通过 | 本单系统线 `DS-DEV-319`，无策略线编号触碰 |

### 约束 C1–C8

| 项 | 判定 | 依据 |
|---|---|---|
| C1 技术栈固定 | 符合（无变更） | 仅新增离线 Python 演练脚本与 bash 样例，未改前后端/DB/回测栈 |
| C2 存储口径统一 | 符合（无变更） | 演练用沙箱 JSONL/本地文件，未引入 MySQL/Redis 混用 |
| C3 指标层独立成模块 | 不适用 | 未触及指标 |
| C4 可见性分层 / 执行通道手动 | 符合 | 样例仅说明定时器调用 wakeup.py，无自动下单设计；执行通道保持手动 |
| C5 IS 分析早于实盘 | 不适用 | 无实盘功能与 IS 字段变更 |
| C6 策略演进上限 | 不适用 | 无策略迭代字段/回测引擎改动 |
| C7 批次与口径标签、降级显式告知 | 符合 | 三条 CAVEAT 显式登记（§四-C）；null/explode 降级与 HOLD 均在输出中显式留痕，无静默失效 |
| C8 不得引入规范外依赖 | 符合 | 新增脚本仅用 Python 标准库（argparse/json/hashlib/mock 等），无新中间件/ORM |

### 三个必答声明

- **数据口径声明**：不适用——本复核对象为编排调度文档/离线演练脚本，无行情数据或复权口径。
- **指标来源声明**：不适用——未产出任何策略指标；94 项回归为编排骨架单测，非指标计算。
- **未成交记录**：不适用——无交易/成交域；类比项「真实平台投递未实测」已按 R5 CAVEAT 登记（交付件 §四-C 第 2 条）。

数据/指标/口径抽查：本次无适用样本，故未做随机抽样；E4 快照（sha256 逐文件 + 变更集 ⊆ 基线）替代数据面抽查，证明演练未写实盘。

---

## 三、正向门槛 E1–E8 逐项独立取证

| 门 | 结论 | 独立证据（不采信脚本自述） |
|---|---|---|
| E1 接线说明完整性 | PASS | 独立核 `接线说明…md` 标题行：§1 cron 行写法（21 行含 cd /usr/bin/python3 wakeup.py + 日志重定向）、§2 薄壳样例（36 行）、§3 env 注入（FUSION_ROOT / FT_DEV_SESSION / FT_QA_SESSION / FT_PM_SESSION / ZCODE_BIN）、§4 用户侧 9 步、§5 回滚方案，五项齐全 |
| E2 演练链路跑通 | PASS | 四模式独立重跑，15 步阶段序列与预期逐项对齐；fail-delivery 末态 dev 属 R2 预期 |
| E3 离线无平台依赖 | PASS | 自写探针 `/tmp/opencode/qa300_static_probe.py`（`-I`）：剔除注释/文档串/词表定义整块后，演练脚本 563 行有效代码、薄壳样例 6 行，`orca/zcode/trae/workbuddy/mira/dsh/app-server/crontab` 与 `/home/super` `/root` `/tmp/` `/etc/` `/var/` 命中 **0**（`/tmp/qa300-evidence/e3_e6_probe.log`） |
| E4 状态隔离 | PASS | 独立 sha256 快照：干净副本 `state/`+`tasks/`+`sessions/`+`虚拟团队/` 与 PM 主仓 `orchestrator/v1/{state,tasks,sessions}` 在 R1、R2 前后均 **逐文件一致**；沙箱 `m6drill_*` 无残留（`e4_*_before/after_*.txt`） |
| E5 DONE guard | PASS | 演练脚本 `check_e5` 在沙箱内调用 `safeio.v1_write("sessions/dev/DONE_guard_probe.md")` 被拒；实盘 `sessions/*/DONE_*` 零新增；94 项回归中 `test_done_guard` 12 OK |
| E6 薄壳样例纯净 | PASS | 自写探针：可执行体 6 行 = `set -u` + `cd "${FUSION_ROOT}/orchestrator/v1"` + 一行 `python3 wakeup.py … >> cron_wakeup.log` + `exit 0`；`DONE_`/`sessions/`/`虚拟团队/`/索引/台账/`git add`/`advance_cron.sh`/`crontab` 命中全 False |
| E7 回归 | PASS | 94 tests / OK（命令见 §一.2）；核心路径 `git diff --name-only 358c3e0` 为空；基线对照 `diff -rq` 全 IDENTICAL |
| E8 可重跑与清理 | PASS | 独立探针 `/tmp/opencode/qa300_e8_probe.py` 不经 `main()` 直连 `Drill`，同 `--now` 连跑 3 pass：每 pass 15 步、13/13 门、`wakeup` 记录签名 sha256 同为 `4bd36476a2d24bd9a336ef139e0554179f410c231feea7f754d420141c4e9354`；沙箱残留 `[]`（`e8_probe.log`） |

---

## 四、反例 R1–R5 独立实证

- **R1 非法 `--now`**：`python3 -I drill/m6_e2e_drill.py --now not-a-date` → **rc=2**，stderr `⛔ --now 不是合法 UTC ISO8601：not-a-date`；干净副本与 PM 主仓四目录快照前后完全一致（零写入）；E4 仍 PASS。证据 `r1_invalid_now.log` + `e4_clean/prod_after_r1.txt`。
- **R2 fail-delivery 未进 done**：四模式命令中该模式 **13/13 PASS、rc=0**；阶段表第 6 步 `sign(accept) rc=1`（缺「未成交」必答 → 打回 dev）、第 15 步 `sign(close) rc=2`（当前 dev 非闸门态 → 拒绝），末态 `dev`，未进 done；R2 门 PASS。独立单跑 `--repeat 1` 时整体 rc=1 仅因 E8 门按设计要求 `--repeat ≥3`，非 R2 失败（`r2_fail_delivery.log` 12/13，唯一 FAIL=E8）。
- **R3 explode 降级 fs_queue**：explode 模式 13/13 PASS；`--root … --keep` 保留沙箱后直接读 `state/wakeup.jsonl`：两条 `event=delivered` 记录 `channel` 均为 `fs_queue`（`expkeep/m6drill_explode_*/state/wakeup.jsonl`），证实 ExplodingAdapter 异常被捕获后由 fs_queue 完成投递。默认四模式输出中的 `delivered=0 条` 为清理后读取的显示瑕疵，不影响门判定。
- **R4 真实路径守卫**：由 E4 快照同证——演练全部写经沙箱 `guard_write`，PM 主仓 `state/`/`tasks/`/`sessions/` 前后逐文件一致；脚本 `check_r4` 自述未被单独采信。
- **R5 真实 24h 未取证如实标注**：交付件 §四-C 明确列三条缺口（真实 crontab 未改/未跑满 24h；真实平台 E2E 未实测；safeio 白名单内容校验加固另单）；演练脚本在 `fs_queue --repeat 3` 输出同样 CAVEAT；本复核沿用该分档，不伪造 24h 取证。

---

## 五、CAVEAT 与观察项

- **C1（C3 裁决，CAVEAT）**：交付件 §一 #1 / §六 E1–E8 的演练脚本字段 825 行 / 39,769 B / `07f41a2f…` 已 stale；权威值 847 行 / 41,150 B / `b491a3c3…`（patch blob = PM 主仓 = 复核单三源一致）。结论为「报告字段 stale、交付物自洽」，非篡改；请开发/PM 更正交付件字段，不影响本次代码放行。
- **C2（R5 缺口，CAVEAT）**：真实 24h 常驻运行未取证、真实平台 E2E 未实测、safeio 白名单加固另单——维持上游 PASS_WITH_CAVEAT 分档，不得据此宣称已生产验证。
- **C3（C4 残留）**：`DS-DEV-319.patch.new` 0 B 仍在流转目录；未纳入 patch、未入库；本复核未提交，符合 PM 粗评 C4「不入库」。建议 PM 结案批次清理，QA 不代删。
- **O2（非阻断缺陷）**：`--keep/--root` 诊断路径 `m6_e2e_drill.py:803` KeyError（`skipped` 记录无 `channel`），建议另单修复；正式命令不受影响。
- **O3（既有行为）**：`test_done_guard` / `tests.test_writeback` 在真实仓库运行会追加 `state/violations.jsonl`（DS-DEV-052 时代既有行为）；本次全部回归在干净副本内执行，未污染实盘。建议另单加固。
- **环境 WARN（非本单阻断）**：`python3 scripts/doc_maintenance_check.py` 报流转索引文件登记 2275 / 实际 2300（差 +25）与本地工作区 125 处未提交改动（备份痕迹 3 天前）；纲领版本 9 份指纹与 VERSION.md 一致，台账新鲜。均非本复核缺陷，按 `纲领/08` 由 PM 归口。

---

## 六、结论

**PASS（放行）**。理由：复核单 §三 6 项独立实证全部完成；E1–E8 与 R1–R5 共 13 门 × 四模式全数 PASS（13/13），94 项回归 OK，核心/`wakeup.py`/`proto/`/`adapters/` 零改动，E4 实盘零写入，C3 三源一致裁决为「字段 stale、交付物自洽」，C4 残留未入库，R11.1 时序成立。放行附带 C1/C2 两条 CAVEAT 与 O2/O3 观察项；均不构成打回条件。结案评审（test-review/close）须对照本报告与本 mtime。

*测试/质量 · 2026-12-14 · DS-QA-300 · R11 独立复核 DS-DEV-319 · 结论 PASS（带 CAVEAT）*

---

## 七、复现命令与证据落盘

| 证据文件 | 内容 |
|---|---|
| `/tmp/qa300-evidence/four_modes.log` | §三.1 四模式 ×3 正式命令全程输出（各 13/13，rc=0） |
| `/tmp/qa300-evidence/mode_{fs_queue,null,explode,fail-delivery}.log` | 分模式输出 |
| `/tmp/qa300-evidence/r1_invalid_now.log` | R1 非法 `--now`，rc=2 + stderr |
| `/tmp/qa300-evidence/r2_fail_delivery.log` | R2 单跑（12/13，唯一 FAIL=E8 repeat<3），R2 门 PASS |
| `/tmp/qa300-evidence/r3_explode_keep.log` + `expkeep/` | R3 保留沙箱的 delivered 记录（两条 fs_queue）与 O2 KeyError 取证 |
| `/tmp/qa300-evidence/e7_unittest.log` | 94 tests / OK |
| `/tmp/qa300-evidence/e4_clean_before.txt` / `e4_clean_after_r1.txt` / `e4_clean_after_r2.txt` / `e4_prod_before.txt` / `e4_prod_after_r1.txt` / `e4_prod_after_r2.txt` | R1/R2 前后 sha256 逐文件快照（全部 identical） |
| `/tmp/qa300-evidence/e8_probe.log` | 3 pass 签名 sha256 一致 + 沙箱残留空 |
| `/tmp/qa300-evidence/e3_e6_probe.log` | E3 零命中 + E6 薄壳纯净 |

关键命令：

```
cd /home/super/workbuddy/fusion-trade
git archive 358c3e0 | tar -x -C /tmp/qa300-clean
cd /tmp/qa300-clean && git apply /home/super/workbuddy/fusion-trade/虚拟团队/流转/DS-DEV-319.patch
stat -c '%s %n' orchestrator/v1/drill/m6_e2e_drill.py orchestrator/v1/config/cron_wakeup.sh.example
md5sum orchestrator/v1/drill/m6_e2e_drill.py orchestrator/v1/config/cron_wakeup.sh.example
cd orchestrator/v1 && for m in fs_queue null explode fail-delivery; do \
  python3 -I drill/m6_e2e_drill.py --now 2026-12-14T09:00:00Z --mode "$m" --repeat 3; done
python3 -m unittest test_done_guard tests.test_adapters tests.test_min_loop_contract \
  tests.test_wakeup tests.test_writeback tests.test_validate_deliverable_head
python3 -I /tmp/opencode/qa300_e8_probe.py
python3 -I /tmp/opencode/qa300_static_probe.py
```

## 八、本复核产生文件

1. `虚拟团队/流转/复核报告-DS-QA-300-独立复核-DS-DEV-319-测试质量.md`（本报告）
2. `orchestrator/v1/sessions/qa/DONE_DS-DEV-319.md`（QA 执行方自落盘回执，front-matter `task_id` / `stage: test` / `role: qa`）

未改动任何交付代码、既有文档、索引、台账、流水、卡片；未 commit/push。
