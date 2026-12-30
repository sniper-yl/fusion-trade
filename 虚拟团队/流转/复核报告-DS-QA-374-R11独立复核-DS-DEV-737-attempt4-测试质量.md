# 复核报告：DS-QA-374 · R11 独立复核 DS-DEV-737（敏感内容外发路由三档机器把关 attempt 4 · C-1 返工）

> **产出会话**：测试/质量（独立会话，首次）
> **复核对象**：DS-DEV-737（#761，系统线）attempt 4 交付（outbox `DS-DEV-737.4`，已 seal；PM 粗评通过 PM-1774）
> **对应复核单**：`派单-DS-QA-374-R11独立复核-DS-DEV-737-attempt4-测试质量.md`（MD5 `757843e030fa2ae7d269a194773e52ef`）
> **单号**：DS-QA-374（#765，系统线）｜**票次**：第 1 次（`outbox/DS-QA-374.1/`）
> **基线**：`master@17ece60a`（worktree `.worktrees/DS-DEV-737` detached `17ece60a`）｜**沙箱**：`/tmp/qa_737_review`（`git archive 17ece60a` + patch 复现）｜**解释器**：`.venv/bin/python` 3.14.10
> **本报告 mtime**：2026-12-30 17:31（写入时刻）

## 结论：PASS_WITH_CAVEAT（放行）

C-1 四项必改与 C-3 全部独立实测通过；C1–C6 与 R1–R5 逐条按派单字面复核通过；红线 R1–R12 + R11.1 逐条无触碰。另登记 1 项非阻断覆盖观察（路径白名单窄于条款字面），沿用 1 项已登记后续改进（C-2，PM-1771 明确不在本单返工范围）；不构成红线触碰、不阻断本单放行。所有命令均在本机亲跑落盘，未采信开发/PM 自述。

## §0 三必答

1. **数据口径声明**：本单不写任何数据库，不使用任何行情/财务/因子数值数据，不涉及复权口径。`config/factor_catalog.json` 全程只读核对（104,042B、MD5 `a456070fa1560268f6211e772bb3dc05`，与派单及 worktree 一致）；探针 trace 全部落 `/tmp/qa_737*`，主仓与 worktree 的 `orchestrator/v1/state/` 均无 `outbound_trace.jsonl`。沙箱由 `git archive 17ece60a` + outbox patch 复现。
2. **指标来源声明**：全部来自本机独立实跑输出——干净沙箱 `git apply --check` → `APPLY_OK`、4 文件实算 MD5 与派单 §一 4/4 一致且与 worktree `cmp` 全 `IDENTICAL`、patch `4 files changed, 695 insertions(+)`、`pytest` 16 passed in 0.83s（解释器 3.14.10）；独立探针两轮均 `ALL PASS fails=0`；随机抽样 20 个 factor_id 20/20 判档 1；指标 6/6、落库口径 3/3；§十三 逐字 1,716B / MD5 `5ba3989032d0e8d64acf5022c97aabe5` 一致；`interpreter_version_check` PASS。未采信交付件/粗评自述任何数字。
3. **未成交·未执行记录声明**：本复核为只读复核，无交易类动作，未成交、未执行、未下单，无信号触发但未成交，交易类记录 N/A；未发起任何真实网络外发、未调用任何通道、未 commit/push、未写台账/索引、未改代码/数据/交付原文、未代签。

## §一 复核范围与独立方法

- 取件：`.worktrees/DS-DEV-737`@`17ece60a`（只读，未改）、`outbox/DS-DEV-737.4/`（交付 10,861B / patch 35,968B / DONE 251B）、`粗评-DS-DEV-737-敏感内容外发路由-attempt4-PM.md`，指纹均与派单 §一 8/8 吻合（E0、E5）。
- 复现：`git archive 17ece60a` 到 `/tmp/qa_737_review`，`git apply --check` + `git apply`，4 文件与 worktree 逐字节相同，运行验收测试 16 passed（E1）。
- 独立探针：`/tmp/qa_737_probe.py`（13 段，157 行）与 `/tmp/qa_737_probe2.py`（8 段），仅只读调用 `classify/decide/guard/load_route/load_factor_names`，trace 落 `/tmp`，不写主仓（E2、E3）。
- 形式与边界机检：§十三 逐字比对、VERSION.md 未改、patch 作用域、解释器行、交付件证据矩阵/三必答/前缀、状态目录与 `data/` 洁净（E4、E5、E6）。

## §二 判据逐条（C-1 返工必核 + C-3 + C1–C6 + R1–R5）

| 判据 | 结论 | 独立复核证据（亲跑，未采信自述） |
|---|---|---|
| C-1.1 键值形态密钥 | ✅ 通过 | 17 例探针全部判档 2 `mask`：`password=hunter2`、`db_password: hunter2`、`secret=abc`、`AWS_SECRET_ACCESS_KEY=xxx`、`api_key=abcd1234`、`APIKEY: 9f8e7d`、`apikey=yyy888`、`access_token=tt777`、`PASSWORD=hunter2`、`Password=zzz`、`password：中文冒号值`、`password spaceval`、`passwd=abc123`、`auth_token=tok999`、`refresh_token=rt777`、`AWS_SECRET_ACCESS_KEY=AbC_123-xyz` 等；明文、base64、hex、URL 编码、反转、大写均不在 payload（E2、E3）。 |
| C-1.2 中文标注式账号 | ✅ 通过 | `账号 alice`、`账号：alice`、`账号: bob`、`用户 bob`、`用户：carol` 全判档 2 `mask`，值不出现在 payload；反例 `账号 安全策略`、`用户 登录流程` 判 tier 0（E2、E3）。 |
| C-1.3 Windows 反斜杠路径 | ✅ 通过 | `C:\Users\q\a.txt`、`D:\home\bob\notes.md`、`C:\Users\张三\Documents\secret.docx` 及 `/home/super/.../AGENTS.md` 全判档 2 `mask`，路径不进 payload；普通相对路径 `docs/guide.md`、`src/main.py` 判 tier 0（E2）。 |
| C-1.4 中文命门路径 | ✅ 通过 | `scoring 模块的权重`、`factor 目录下的配置`、`strategy 模块`、`panel 目录`、`lhb 文件`、`模块 scoring`、`目录下的 factor` 全判档 1 `reroute_trusted`，目标 `kaggle-ollama`、payload 原文保留；英文普通词 `scoring model looks fine`、`factor is a common word` 判 tier 0（E2）。 |
| C-1.5 单测补全 | ✅ 通过 | 验收测试由 attempt 2 的 11 例增至 16 例，新增 `test_c1_key_value_secrets_masked`、`test_c1_key_value_negative_no_false_positive`、`test_c1_cn_labeled_account_masked`、`test_c1_windows_backslash_path_masked`、`test_c1_cn_context_path_keywords_tier1`；干净沙箱与 worktree 均 16 passed（E1）。 |
| C-3 条款↔实现一致 | ✅ 通过 | worktree `纲领/05-公共条款.md` §十三.3 为「人名（真实姓名）」；§十三 正文 20 行仅追加 1 个 hunk，与派单 §三 原文块（去 PM-1771 注记行）逐字一致 1,716B、MD5 同 `5ba3989032d0e8d64acf5022c97aabe5`；真实姓名 `姓名：张三`/`联系人：李四`/`负责人:王五`/`作者：赵六` 判档 2 打码，`PM 角色很忙`/`开发 与 守门人 协同`/`测试/质量 复核` 不打码（E2、E4）。 |
| C1 三档分类 | ✅ 通过 | 因子名单只读核对 `config/factor_catalog.json` 185/185 集合相等；185 个 factor_id × 大小写 3 变体共 555 例全判档 1；关键词 `IC`/`ICIR`/`α`/`alpha`/`m_cum`/`admitted`/`席位 uid`/`龙虎榜`/`评分权重`/`仓位规则` 命中；中文路径上下文命中；优先级实测档 3 > 档 2 > 档 1；档 3 阈值可配（`min_keywords=50` 使长关键词文本降为档 1，`significant_ratio=0.05` 使低占比双关键词文本升为档 3），同词重复不凑档 3（E2、E3）。 |
| C2 裁决输出 | ✅ 通过 | 档 1 `reroute_trusted`→`kaggle-ollama`、兜底 `['magpie 主力组', '魔搭']`、`masked=false`；档 2 `mask` 且 `masked=true`、仅 `***` 与标签（分组反向引用只含键名/标签，不含值）；档 3 `block`、`target_channel=None`、`payload=""`、`masked=false`、返回换通道提示；`decide` 调用前后 trace 文件字节不变（纯函数无落盘），`outbound_guard.py` 零网络模块导入（E2、E3）。 |
| C3 台账留痕 | ✅ 通过 | trace 追加写含 时间/单号/档位/命中项/裁决/原通道/目标通道/原通道→目标通道/是否打码；档 2 仅写「打码后文本」=已打码 payload，`sk-xxxx` 原文不在文件；档 1/档 3 无 payload 字段；8 线程 × 10 次并发写入 80 行全部合法 JSON、零明文；写失败时 `trace_ok=false`、同级 `blocker.fail` 落盘、stderr 输出 `[outbound_guard][ALERT]`（E2、E3、E6）。 |
| C4 契约文件 | ✅ 通过 | `config/outbound_route.yaml` 含 `first_priority: kaggle-ollama`、可信 channels/fallback、禁止通道 `freecode-bridge`/`Pirten`、`tier3` 阈值、四类打码规则 `api_key/account/path/person`；6 种 schema 突变（改 first_priority 为 Pirten、删 Pirten、min_keywords=1、ratio=1.5、person 改名 unknown_cat、非法 YAML）全部 `RouteConfigError` fail-closed（E2、E3、E6）。 |
| C5 用户两条验收 | ✅ 通过 | 验收 A：`请核对 IC_1D 与 alpha_5d 在样本期的表现` → `tier=1/reroute_trusted/target=kaggle-ollama/fallback=['magpie 主力组','魔搭']/masked=false` 且 trace 记录 `freecode-bridge→kaggle-ollama`；验收 B：`回调鉴权使用 sk-xxxx 这个假 Key` → `tier=2/mask/masked=true/payload=回调鉴权使用 sk-*** 这个假 Key`，trace 无 `sk-xxxx` 明文（E2、E6）。 |
| C6 形式 | ✅ 通过 | 交付件首行 `# 交付：`、三必答齐全、七列证据矩阵 E1–E5 值校验 PASS、`解释器` 行 3.14.10 机检 PASS；§十三 逐字一致；worktree `VERSION.md` 未改（status/diff 空，patch 仅 4 文件）；patch 仅含 `config/outbound_route.yaml`、`orchestrator/v1/tests/test_outbound_guard.py`、`scripts/outbound_guard.py`、`虚拟团队/纲领/05-公共条款.md`，未碰禁改清单（E4、E5）。 |
| R1 反例·因子名核对 | ✅ 通过 | 因子名单不省略、逐票核对 185/185，只读不改；catalog MD5 `a456070f…` 与字节数 104,042 未变（E2、E3、E5）。 |
| R2 反例·打码不可逆 | ✅ 通过 | 四类标识均替换为 `***` 或标签+`***`，无编码可还原；明文/base64/hex/URL/反转/大写全部不残留；替换串反向引用仅捕获标签组（E2、E3）。 |
| R3 反例·档 3 拦截 | ✅ 通过 | 档 3 返回 `block`、payload 空串、不打码硬发、`target_channel=None`；`IC ICIR alpha m_cum 龙虎榜 评分权重 仓位规则` 实测 `block`（E2、E3）。 |
| R4 反例·零网络/纯函数 | ✅ 通过 | `scripts/outbound_guard.py` 无 requests/urllib/socket/httpx/aiohttp/http.client 导入；`decide` 前后 trace 字节不变；验收测试内 `socket` 阻断在位（E2、E3、E5）。 |
| R5 反例·不改断言/不加 skip | ✅ 通过 | 16 例全绿、无 `@pytest.mark.skip`/`xfail`/`pytest.skip` 标记；验收测试仅读 `factor_catalog.json`，沙箱/主仓/worktree 状态目录均无 outbound trace（E1、E2、E5）。 |

## §三 红线与约束（独立复核）

### 红线逐条（唯一源 `虚拟团队/纲领/04-红线与约束.md`）

| 红线 | 结论 | 说明 |
|---|---|---|
| R1 | ✅ 通过（不适用） | 本单无数据生产/填充/插值/造数；只读核对 factor_catalog 185 条，未改内容、未造数 |
| R2 | ✅ 通过（不适用） | 本单无回测/滑点配置；仅做内容路由裁决 |
| R3 | ✅ 通过（不适用） | 非策略线，无阶段门/OOS/迭代轮数动作 |
| R4 | ✅ 通过（不适用） | 无盘后/实时指标计算，不存在指标双管线 |
| R5 | ✅ 通过（不适用） | 无落库口径/实时盘后比对；未写任何 DB |
| R6 | ✅ 通过（不适用） | 无因子检验/预注册/试验次数消耗，未突破活跃因子上限 |
| R7 | ✅ 通过 | 有实测证据：patch 干净基线 APPLY_OK、16 passed、两轮探针全通过；QA 未 commit/push、未整树提交；报告与证据落 outbox |
| R8 | ✅ 通过（不适用） | 无开仓/计划字段/成交回填动作 |
| R9 | ✅ 通过（不适用） | 无 IS 分解与未成交统计动作 |
| R10 | ✅ 通过（不适用） | 无模拟盘/实盘数据生产 |
| R11 | ✅ 通过 | 本复核报告由测试/质量独立会话产出，未由 PM/开发代写；QA 未代写交付件或他人报告；首屏已写产出会话=测试/质量 |
| R11.1 | ✅ 通过（不适用） | 本单复核未改索引/台账，无批量索引更新动作；索引状态同步留待 PM 按流程处理 |
| R12 | ✅ 通过 | 本单为系统线 DS-QA-374 / DS-DEV-737，未向策略线产物写入 DS 前缀；系统线与策略线编号隔离 |

### 约束 C1–C8 对照（仅说明本单相关性）

| 约束 | 结论 | 说明 |
|---|---|---|
| C1 技术栈固定 | ✅ 符合 | 仅用既有 Python 3.14.10 + PyYAML + pytest，无新栈 |
| C2 存储口径 | ✅ 符合 | 无新增存储后端；trace 为本地 JSONL 追加文件，符合本单契约 |
| C3 指标层独立 | ✅ 符合（不适用） | 无指标计算 |
| C4 可见性分层 | ✅ 符合 | 仅产出契约 yaml 与裁决模块，未引入自动下单/执行通道切换 |
| C5 IS 分析 | ✅ 符合（不适用） | 无交易/IS 字段动作 |
| C6 策略演进上限 | ✅ 符合（不适用） | 非策略迭代单 |
| C7 批次与口径标签 | ✅ 符合 | 交付/证据均带单号与派单回合，无静默降级 |
| C8 规范外依赖 | ✅ 符合 | 仅用标准库 + PyYAML；无新第三方依赖 |

## §四 功能缺陷与红线触碰（分列）

### 功能缺陷

- **判据范围内：0 项**。C-1 必改 4 类、C-3、C1–C6、R1–R5 全部实测通过。
- **非阻断覆盖观察 O-1（P3，建议后续加固）**：`path` 规则目录白名单为 `Users/home/opt/srv/var/tmp/workspace/mnt/data`，实测 `C:\Users\q\a.txt`、`/home/super/x.txt` 已打码，但 `D:\work\notes.txt`、`/etc/passwd` 判 tier 0 `allow`（E3 P7）。条款 §十三.3「内网/本地绝对路径」字面更宽；不属派单 §二 C-1 点名必改形态，不影响本单判据结论，建议后续扩展盘符任意根/系统路径规则或由 PM 在条款中限定范围。
- **已知 C-2（P2，PM-1771 已登记不在本单返工范围）**：档 3 短文本命中 ≥2 因子名即 `block`，无二次放行通道；沿用 R11 DS-QA-372 结论登记为后续改进。

### 红线触碰

- **无**。R1–R12 + R11.1 逐条通过或不适用（见 §三），无任何红线触碰，无红线一票否决情形。

## §五 随机抽样与口径抽查（≥20 条 / ≥5 个 / ≥3 条）

- **数据抽查（随机）**：`random.SystemRandom().sample(factor_ids, 20)` 从 185 个 factor_id 随机抽 20 个，逐个以原形/大写/小写实测均判档 1，**20/20**；另全量 185 × 3 = 555 例穷举全部档 1。样本清单与结果见 E6。
- **指标抽查（≥5）**：抽 6 个核心指标——验收 A 档 1 改道、验收 B 档 2 打码、档 3 拦截不发、优先级 3>2>1、C-1 14 例必改、schema 6 种突变 fail-closed，**6/6 PASS**（E6）。
- **落库口径抽查（≥3）**：抽 3 条 trace 落库口径——9 字段齐全、档 2 仅写打码后文本无明文、写失败落 `.fail` 且 `trace_ok=false` 并有告警，**3/3 PASS**（E6）。

## §六 结论

**PASS_WITH_CAVEAT（放行）**。

- DS-DEV-737 attempt 4 已补齐 C-1 全部必改项（键值密钥/中文标注账号/Windows 反斜杠路径/中文命门路径），C-3 条款↔实现一致，C1–C6 与 R1–R5 全部通过，无红线触碰。
- 保留 1 项非阻断覆盖观察 O-1（路径白名单窄于条款字面）与既登记 C-2（档 3 无二次放行）；两者不影响本单放行，建议 PM 决定是否登记后续单或放宽条款口径。
- 流程提示：`纲领/VERSION.md` 未登记 §十三 指纹（按 C-6 口径由 PM 结案入库同批处理，dev 未改 VERSION.md）。
- 边界：主仓未应用本 patch（QA 不碰主仓在途改动）；QA 未 commit/push、未写台账/索引、未改 `data/`；报告已同批导出至 PM 主仓 `虚拟团队/流转/` 与 `outbox/DS-QA-374.1/`。**QA PASS ≠ PM 粗评 ≠ 入库签字 ≠ 已入库**。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c "import sys; print(sys.version.split()[0])"` | 3.14.10；pytest 与两轮探针同解释器；解释器行机检 PASS | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E0_precheck.txt` | 1798622966 | 1897 | b2bf7be7a49bce1a2b6d473678dd5ab4 |
| E1 | `git archive 17ece60a` -> `git apply --check` -> `git apply` -> `md5sum` / `cmp` -> `.venv/bin/python -m pytest orchestrator/v1/tests/test_outbound_guard.py -q` | APPLY_CHECK_OK；APPLIED；4 文件 MD5 与派单 §一 4/4 全等并与 worktree cmp 全 IDENTICAL；695 insertions；16 passed in 0.83s | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E1_patch_apply.txt` | 1798622887 | 1471 | bab54a51ada0977cab21bdf0b0c6c3a2 |
| E2 | `.venv/bin/python /tmp/qa_737_probe.py` 独立探针 1：C-1 必改 + C1–C6/R1–R5 | ALL PASS fails=0；157 行；键值密钥 17 例、账号 5 例、Windows 路径 4 例、中文命门路径 7 例、反例 13 例、tier3 block、trace 与 .fail、schema 6 突变、catalog 只读、零网络 | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E2_c1_probe.txt` | 1798622903 | 8999 | 99b3a9ad88d25be46893da626626b515 |
| E3 | `.venv/bin/python /tmp/qa_737_probe2.py` 独立探针 2：185 因子、档 3 阈值、优先级、并发 flock、打码多编码、边界观察 | ALL PASS fails=0；185 因子 × 3 变体 555/555 档 1；min_keywords/ratio 可配；优先级 3>2>1；明文/base64/hex/URL/反转/大写均无残留；8 线程 80 行合法 JSON；0 网络导入 | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E3_supplement_probe.txt` | 1798622909 | 2496 | 20ee395b4b53c6e0d44b124f824a4e50 |
| E4 | `.venv/bin/python` 逐字比对 §十三 / `git diff` VERSION.md / `git apply --numstat` / `interpreter_version_check.py` / `queue_ticket._check_matrix` | VERBATIM_OK expected 1716B md5 5ba39890 等于 actual；VERSION.md 未改；patch 4 文件 695 insertions 不含 VERSION；interpreter PASS 3.14.10；delivery matrix PASS；三必答齐；首行前缀 PASS | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E4_form_verbatim.txt` | 1798622924 | 1357 | b222ec41e5a63d13033811d783ebd12b |
| E5 | `git status --short` worktree / `data/` / state 目录探测 / `grep` skip-xfail 与网络导入 / `md5sum` catalog | worktree 仅 4 授权文件；data 洁净；主仓/worktree/沙箱 state 均无 outbound_trace；skip/xfail 无；网络导入无；catalog a456070f 不变 | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E5_boundary.txt` | 1798622924 | 1000 | c5482444a72c7386d5775ec6f2eef577 |
| E6 | `.venv/bin/python` 随机抽样 `random.SystemRandom().sample(ids,20)` + 指标 6 项 + trace 口径 3 项 | 随机 20/185 因子 20/20 档 1；指标 6/6 PASS；trace 3/3 PASS；RESULT ALL PASS | `虚拟团队/流转/_queue/outbox/DS-QA-374.1/evidence/E6_sampling.txt` | 1798622947 | 1370 | 8f26e93674dc5cf1e56ab088af37b26f |

---

**报告产出路径**：`虚拟团队/流转/复核报告-DS-QA-374-R11独立复核-DS-DEV-737-attempt4-测试质量.md`
**同步出库**：`虚拟团队/流转/_queue/outbox/DS-QA-374.1/复核报告-DS-QA-374-R11独立复核-DS-DEV-737-attempt4-测试质量.md` 与 `evidence/E0–E6`
**PM 主仓复现命令（无需 QA 沙箱残留）**：`git archive 17ece60a | tar -x -C /tmp/qa_737_check && cd /tmp/qa_737_check && git apply --whitespace=nowarn /home/super/workbuddy/fusion-trade/虚拟团队/流转/_queue/outbox/DS-DEV-737.4/patch-DS-DEV-737-敏感内容外发路由.patch && /home/super/workbuddy/fusion-trade/.venv/bin/python -m pytest orchestrator/v1/tests/test_outbound_guard.py -q`；形式机检 `/home/super/workbuddy/fusion-trade/.venv/bin/python /home/super/workbuddy/fusion-trade/scripts/interpreter_version_check.py 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/交付-DS-DEV-737-敏感内容外发路由-开发.md`
