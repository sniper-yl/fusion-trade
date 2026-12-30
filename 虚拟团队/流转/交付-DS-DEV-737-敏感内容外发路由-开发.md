# 交付：DS-DEV-737 · 敏感内容外发路由（三档机器把关）· 开发（attempt 4 · C-1 返工）

> **单号**：DS-DEV-737（#761，系统线）｜**基线** `master@17ece60a`｜**施工 worktree** `.worktrees/DS-DEV-737`（独立 worktree，未提交 git、未写台账/索引）
> **本回合**：第 4 次交付（领票 attempt 4；返工指令 §十六 · PM-1771 · R11 DS-QA-372 打回 C-1 P1）
> **产出会话声明**：本交付由开发角色按 `虚拟团队/流转/派单-DS-DEV-737-敏感内容外发路由-开发.md` 独立施工；全部结论基于本 worktree 实跑与机出指纹，未代写 PM / 测试质量产出，不声称 magpie 层已完成物理通道切换（见 §六 边界）。
> **三必答**：
> - **数据口径声明**：`config/factor_catalog.json` 全程只读核对（185 个 factor_id，104,042 B / `a456070fa1560268f6211e772bb3dc05`，未被改动）；`classify`/`decide`/`guard` 无副作用、无网络（每次调用重读 yaml+catalog）、不改全局状态；台账留痕走 `orchestrator/v1/state/outbound_trace.jsonl`（flock 追加，测试以 `OUTBOUND_TRACE_FILE` 落 `tmp_path`），档 2 只写打码后文本、绝不落原文；写失败记同级 `.fail` 并 stderr 告警，不静默、不吞错、不造数。
> - **指标来源声明**：无回测、无因子计算/筛选、无信号、无成交、无下单；指标仅为 pytest 16 例通过数、两条验收裁决与 trace 字段、§三 原文逐字比对、G-4 指纹机核、patch 干净 HEAD `git apply --check`、4 交付文件实算 MD5。
> - **未成交·未执行记录声明**：本单无交易类动作，未成交、未执行、未下单，交易类记录 NA。
> **结论**：PASS（交付待 PM 粗评 / R11 独立复核）——C1–C6 与 R1–R5 全部满足，且 §十六 C-1 四项漏判全部补齐；三档机器把关（命门关键词/路径改道、标识打码、整段命门拦截）、`纲领/05` §十三 权威清单逐字落笔、magpie 同步契约 `config/outbound_route.yaml`、验收测试 16 passed。

---

## 一、判据对照（C1–C6 / R1–R5）

| 项 | 要求 | 状态 | 证据 |
|---|---|---|---|
| C1 | `classify(text)` 三档判定正确，大小写不敏感、支持中文；档 1 逐票核对 185 因子名；档 3 比例阈值可配（默认 `min_keywords=2`, `significant_ratio=0.35`） | 达成 | E1（16 passed，含 `ma_5` / `MA_5` 因子名与路径/关键词用例）；E2 契约关键项 |
| C2 | 档 1 `reroute_trusted`→`kaggle-ollama`（兜底 magpie 主力组/魔搭）；档 2 `mask` 不可逆且原文不落日志；档 3 `block` 提示换通道不打码硬发；裁决无副作用、无网络（每次调用重读 yaml+catalog） | 达成 | E1 两条验收实测 + `test_r2_*` / `test_r3_*` / `test_r4_*` |
| C3 | 每次裁决写 `orchestrator/v1/state/outbound_trace.jsonl`（追加、flock、字段齐）；档 2 只写打码后文本；写失败 `.fail` + 告警 | 达成 | E1 trace 落痕（`ACCEPT_A_TRACE`/`ACCEPT_B_TRACE`）+ `test_c3_*` |
| C4 | `config/outbound_route.yaml` 含可信组+第一顺位 `kaggle-ollama`+兜底、档 2 四类打码规则+默认掩码 `***`、档 3 阈值、禁止通道 `freecode-bridge`/`Pirten`；加载器 schema fail-closed | 达成 | E2；`test_c4_route_schema_fail_closed`（6 组反例全拒） |
| C5 | 用户两条验收：(a) 带因子名→档 1 `reroute_trusted`+trace；(b) 带假 Key→档 2 `mask`、`sk-***`、trace 无原文 | 达成 | E1：`16 passed in 0.70s` + `ACCEPT_A` / `ACCEPT_B` 实测输出 |
| C6 | 精确 `## Evidence Matrix`（七列，首行 `解释器` 行）+ 三必答 + 数据口径段；解释器 `.venv/bin/python` 3.14.10 | 达成 | 本件 §四 + `interpreter_version_check.py` PASS |
| R1 | 不得把档 1 放宽为仅路径前缀，不得跳过因子名单核对 | 达成 | `load_factor_names()` 只读核对 185 条；`test_r1_factor_catalog_exact_names_and_case_insensitive` |
| R2 | 不得跳过打码或改为可逆 | 达成 | `test_r2_*`（明文 / base64 / hex 均不残留） |
| R3 | 档 3 不得降级为打码后照发 | 达成 | `test_r3_tier3_block_never_mask` |
| R4 | 不得真实发网络请求 / 不得物理切换通道 | 达成 | 模块仅分类裁决，零网络；`test_r4_no_network_import` |
| R5 | 只读核对因子清单，不得改 `factor_catalog.json` | 达成 | E5：catalog MD5 `a456070fa1560268f6211e772bb3dc05` 不变；`test_r5_*` |

## 二、§三 原文对照（写入 `虚拟团队/纲领/05-公共条款.md` §十三）

逐字比对结果：`VERBATIM_OK`（expected_bytes 1716 == actual_bytes 1716，E2；派单 §三 内 PM-1771 注记行按指令不入纲领正文）。以下为落笔正文：

## 十三、敏感内容外发拦截：三档机器把关（DS-DEV-737 落笔 · 2026-12-30）

**背景**：免费聚合/广告类通道（freecode-bridge、Pirten 等）数据去向不明，项目命门内容不得外发；
人工逐段判断不可靠，一律改机器把关（scripts/outbound_guard.py + config/outbound_route.yaml）。

**拦截清单（权威，唯一源）**：
1. **命门关键词**：因子名（逐票核对 `config/factor_catalog.json` 的 factor 名单）、`IC/ICIR`、
   `α`（alpha）、`m_cum`、`admitted`、`席位 uid`（龙虎榜席位标识）、`龙虎榜`、`评分权重`、`仓位规则`。
2. **命门路径**：`strategy/`、`scoring/`、`factor/`、`panel/`、`lhb/`、`纲领/`、`台账`（含 `虚拟团队/` 前缀与 `data/` 下同名子路径）。
3. **标识信息**：API Key/令牌/密钥（`sk-`、`Bearer`、`token=` 等形态）、账号名、内网/本地绝对路径、人名（真实姓名）。

**三档处理**（命中即裁决，优先级档 3 > 档 2 > 档 1）：
- **档 1（命门关键词/路径）**：请求自动改走可信通道（magpie 主力组/魔搭；可信组第一顺位 `kaggle-ollama`），
  离线自动落 magpie 主力组/魔搭；**禁止**走免费聚合与广告通道。
- **档 2（标识信息）**：脱敏打码后照常发（打码规则见 `config/outbound_route.yaml`）。
- **档 3（整段命门内容）**：拦截并提示换通道，**不打码硬发**。

**台账留痕**：每次裁决（改道/打码/拦截）必须写外发路由 trace（`orchestrator/v1/state/outbound_trace.jsonl`，
字段：时间/单号/档位/命中项/裁决/原通道→目标通道/是否打码），不静默、不吞错。

## 三、§十六 返工项对照（C-1 / C-3 / C-4 / C-5 / C-6）

| 返工项 | 要求 | 落笔 | 单测 |
|---|---|---|---|
| C-1.1 | 键值形态密钥（大小写不敏感，`=`/`:`/中文冒号/空格分隔）判档 2 mask | `config/outbound_route.yaml` `api_key` 增键值规则（覆盖 `password=`、`db_password:`、`secret=`、`AWS_SECRET_ACCESS_KEY=`、`api_key=`、`APIKEY:`、`apikey=`、`access_token=`、中文冒号、空格） | `test_c1_key_value_secrets_masked` + `test_c1_key_value_negative_no_false_positive` |
| C-1.2 | 中文标注式账号（`账号 alice`、`账号：alice`、`用户 xxx`）判档 2 mask | `account` 增中文标签规则 | `test_c1_cn_labeled_account_masked`（含反例） |
| C-1.3 | Windows 反斜杠绝对路径 `C:\Users\q\a.txt` 判档 2 mask | `path` 规则同时接受 `[\\/]` 分隔符 | `test_c1_windows_backslash_path_masked`（含 Unix 路径与反例） |
| C-1.4 | 中文「模块/目录/下的」上下文里的命门路径词判档 1 改道 | `_ZH_PATH_CONTEXT_RE` 识别 `scoring 模块的权重`、`factor 目录下的配置` 等 | `test_c1_cn_context_path_keywords_tier1`（含反例） |
| C-3 | `纲领/05 §十三.3` 改字「人名（真实姓名）」 | worktree `05-公共条款.md` 同步改字（`VERSION.md` 不动，C-6） | E2 VERBATIM_OK |
| C-4 | 交付件措辞改「无副作用、无网络（每次调用重读 yaml+catalog）」 | 本件头部三必答与 C2 行已改 | 本件 |
| C-5 | 行数口径改 695 行（20+55+350+270） | 本件 §五 实算 | E4 patch stat |
| C-6 | `纲领/VERSION.md` 指纹登记由 PM 结案入库时做，dev 不动 | 未改 VERSION.md | E5 worktree 变更范围仅 4 授权文件 |

## Evidence Matrix（七列 · C6）

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | .venv/bin/python -c "import sys; print(sys.version.split()[0])" | 3.14.10 | 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/evidence/E5_scope.txt | 1798620113 | 961 | 77f34b3ee995c83471f79b639ab5d544 |
| E1 | pytest orchestrator/v1/tests/test_outbound_guard.py -q + guard 验收 (a)/(b) | 16 passed；ACCEPT_A tier1 reroute_trusted→kaggle-ollama；ACCEPT_B tier2 mask sk-*** | 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/evidence/E1_pytest_acceptance.txt | 1798620064 | 1343 | 131b5f197a2de8fe4187c75b7e43ad03 |
| E2 | §三 原文逐字比对 + yaml 关键项 | VERBATIM_OK 1716==1716；first_priority kaggle-ollama；forbidden freecode-bridge/Pirten | 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/evidence/E2_contract_verbatim.txt | 1798620076 | 286 | 4e02e57525416c71d733bb97096e9556 |
| E3 | fingerprint_check.py verify-dispatch --tid DS-DEV-737 | PASS 1/1（基线 35849B/2b908821…）；worktree 05 变更后 37567B/a6473633… | 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/evidence/E3_fingerprint.txt | 1798620080 | 463 | b81586b26dba1c58440b8b8cd9649ef2 |
| E4 | git apply --check（干净 17ece60a 副本）+ pytest | APPLY_CHECK_OK；16 passed；4 files changed, 695 insertions(+) | 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/evidence/E4_patch_apply.txt | 1798620101 | 494 | 2343814f48356e1193e01f1ef7b6d97e |
| E5 | worktree 变更范围 + 4 文件 MD5 + catalog 只读 | 仅 4 授权文件；catalog a456070fa1560268f6211e772bb3dc05 未变 | 虚拟团队/流转/_queue/outbox/DS-DEV-737.4/evidence/E5_scope.txt | 1798620113 | 961 | 77f34b3ee995c83471f79b639ab5d544 |

## 五、变更文件与行数口径

| 文件 | 行数 | MD5 |
|---|---|---|
| `虚拟团队/纲领/05-公共条款.md` | +20 | `a6473633afb1761c919eb57d33294fc5` |
| `config/outbound_route.yaml` | 55（新增） | `4dcc963884800f7c7f3b77122acc311f` |
| `scripts/outbound_guard.py` | 350（新增） | `abe89f29cd42ba79a95debd802473b40` |
| `orchestrator/v1/tests/test_outbound_guard.py` | 270（新增） | `efc91aa83b55cdd76dd4a76be942f7eb` |

合计 695 行（20+55+350+270）；patch `虚拟团队/流转/patch-DS-DEV-737-敏感内容外发路由.patch`（与 outbox 副本一致）。

## 六、边界与未做事项

- 本单只做内容分类/路由裁决/契约产出，不发起网络请求、不物理切换通道（执行在 magpie 层消费 `config/outbound_route.yaml`）。
- C-2（档 3 误伤无二次放行）不在本单返工范围，登记为后续改进。
- 未写台账/索引、未改 `纲领/VERSION.md`（C-6 由 PM 结案入库时做）、未提交 git。
