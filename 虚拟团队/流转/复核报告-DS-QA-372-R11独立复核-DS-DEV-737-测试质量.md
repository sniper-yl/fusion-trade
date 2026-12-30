# 复核报告：DS-QA-372 · R11 独立复核 DS-DEV-737（敏感内容外发路由三档机器把关）

> **单号** DS-QA-372（#763，系统线）｜**派发** PM-1768（2026-12-30）｜**承接** 测试质量（R11 独立复核，只读）
> **被复核单** DS-DEV-737（#761）attempt 2 交付（outbox `DS-DEV-737.2`，已 seal；PM 粗评通过）
> **基线** `master@17ece60a`｜**沙箱** `/tmp/qa_737sandbox`（`git archive 17ece60a` + patch 应用）｜**性质** 纯只读复核（不写库 / 不改码 / 不 commit / 不代签）

## 结论：PASS_WITH_CAVEAT

C1–C6 与 R1–R5 均按派单 §四 契约字面独立实跑通过（11 例 pytest 重跑全绿、patch 干净基线复现 4/4 指纹一致、§十三 逐字 1,728B/914 字符完全一致）；另发现**契约覆盖度缺口**（档 2 打码规则对主流密钥/账号/Windows 反斜杠路径形态漏判，实测原文可发到广告通道）与 2 项流程/口径项，详见 §三，须在 magpie 层消费本契约前闭环。

## §0 三必答

1. **数据口径声明**：无。全程未写任何 DB；探针只调 `decide()`/`guard()` 并只读 `config/factor_catalog.json`（185 条，MD5 `a456070f…` 与基线一致，见 E7）。
2. **指标来源声明**：全部来自本机实跑输出——pytest 11 passed、patch 干净基线复现指纹、探针裁决矩阵、trace 落痕、形式机检返回值；未采信交付件/PM 自述任何数字。
3. **未成交·未执行记录声明**：本复核未做任何真实外发、未调用任何通道、未 commit/push、未写台账与索引、未改码改数据（`data/` 干净、主仓 state 无 `outbound_trace.jsonl`），未代签。

## §一 判据逐条（C1–C6 + R1–R5，独立实跑）

| 判据 | 结论 | 独立复核证据（未采信交付件自述） |
|---|---|---|
| C1 三档分类 | PASS | 因子名 `ma_5`/`MACD_DIF`/`RSI_14` 命中档 1（185 条因子名单集合一致、大小写不敏感）；`IC`/`ICIR`/`α`/`m_cum`/`admitted`/席位 uid/龙虎榜/评分权重/仓位规则 命中；`strategy/`、`scoring/`、`台账` 命中档 1；档 3 阈值 `min_keywords=2`/`significant_ratio=0.35` 可配且实测生效（E3-1、E5-2） |
| C2 裁决输出 | PASS | 档 1 → `reroute_trusted`，目标恒为 `kaggle-ollama`，兜底 `['magpie 主力组','魔搭']`，从不落 `freecode-bridge`/`Pirten`；档 2 → `mask`，打码后原文/Base64/Hex 三种编码均不回露（E3-2）；档 3 → `block`、`target_channel=None`、`masked=False`、不打码（E3-1）；`decide()` 无网络、无写副作用（E7-1） |
| C3 台账留痕 | PASS | trace 字段齐（时间/单号/档位/命中项/裁决/原通道→目标通道/是否打码），档 2 只写「打码后文本」，档 1/3/0 不含载荷；写失败 → 同级 `.fail` + stderr `[ALERT]`；8 线程 ×5 次并发 40 条全部单行合法 JSON（E4-1/2/3） |
| C4 契约 fail-closed | PASS | 缺 `first_priority`、trusted 空、缺 `significant_ratio`、ratio>1、缺 `person` 规则类、缺 `forbidden_channels` 6 例全部 `RouteConfigError`（E5） |
| C5 用户两条验收 | PASS | 沙箱内 pytest 11 passed（`test_acceptance_a_factor_name_reroute_trusted`、`test_acceptance_b_fake_key_mask_and_trace_no_plaintext` 均绿）；本复核另用独立探针复现同源结论（E2、E3） |
| C6 形式 | PASS | `## Evidence Matrix` 七列 + `解释器` 行（`.venv/bin/python` / `3.14.10`）→ `interpreter_version_check` PASS；`queue_ticket._check_matrix` PASS；三必答齐；`纲领/05` §十三 与派单 §三 正文 914 字符 / 1,728B **逐字一致**（E6） |
| R1 因子名单不得跳过 | PASS | 185 条 factor_id 全量加载并与 catalog 集合相等；单因子名即判档 1（E5-2） |
| R2 不得可逆打码 | PASS | 打码为常量替换/整段掩码，无 Base64/Hex/反向保留原文（E3-2） |
| R3 档 3 不得降级照发 | PASS | `block` 分支返回提示、`target_channel=None`、`masked=False`，无载荷外发字段（E3-1、E4-1） |
| R4 纯函数零网络 | PASS | 库内 `requests/urllib/http/socket` 0 处；测试内 monkeypatch `socket.socket` 抛错；`decide()` 只读文件、不落盘（E7-1、E2） |
| R5 因子目录只读、无 skip/xfail | PASS | `config/factor_catalog.json` 与主仓同 MD5 `a456070f…`；测试文件 `pytest.mark.skip\|xfail` 命中 0（E7-2、E2） |

## §二 复算侧与交付件的一致性核对

| 核对项 | 交付件自述 | QA 实算 | 判定 |
|---|---|---|---|
| 4 件指纹 | 见交付 §四 | `c91b48ad…` / `c57e97e0…` / `4b74a998…` / `768f6e88…`，size 15,783 / 2,127 / 9,750 / 37,579 | 一致 |
| patch 可应用 | `git apply --check` 通过 | 干净 `git archive 17ece60a` 上 `--check` 通过、应用后 4 件 `cmp` 全 `IDENTICAL`、`numstat` 20/53/339/197 | 一致 |
| 代码改动面 | 4 文件 609 行新增 | 609 新增 / 0 删除（patch 文件 633 行） | 一致（见 §三 C-5 数字口径） |
| §十三 落笔 | 「915 字符」 | 914 字符 / 1,728B，与派单 §三 正文 MD5 同为 `acad0625…` | 一致（差 1 为尾换行计数口径） |
| 主仓未应用 patch | 声明未应用 | 主仓 `05-公共条款.md` 仍 35,849B / `2b908821…`（= 基线）；`fingerprint_check verify-dispatch --tid DS-DEV-737` PASS | 一致 |
| 交付落点 | outbox `DS-DEV-737.2` | 流转区根目录同名交付件 + patch 亦在位（`_queue` 已由 PM 导出） | 一致 |

## §三 Caveat（须闭环项，按优先级）

**C-1（P1，实质覆盖度缺口，建议单独立单返工）· 档 2 打码对主流标识形态漏判，漏判即原文直发**
实测（通道 `freecode-bridge`＝契约内 `forbidden_channels`，档 0 → `allow` → 原文照发）：

| 漏判输入 | 实测裁决 | 应有裁决 |
|---|---|---|
| `password=hunter2`、`db_password: hunter2` | tier 0 / `allow` / `masked=false` | 档 2 打码（密钥） |
| `secret=abc`、`AWS_SECRET_ACCESS_KEY=xxx` | tier 0 / `allow` | 档 2 打码 |
| `api_key=abcd1234`、`APIKEY: 9f8e7d` | tier 0 / `allow` | 档 2 打码 |
| `gitee token ghp_abcdef123456`、`ssh-rsa AAAAB3Nza…` | tier 0 / `allow` | 档 2 打码（令牌形态） |
| `账号 alice`、`账号：alice`、`user alice` | tier 0 / `allow` | 档 2 打码（账号名，无 `=`/`:` 分隔即漏） |
| `C:\Users\q\a.txt`（反斜杠） | tier 0 / `allow` | 档 2 打码（本地绝对路径；仅 `C:/` 混写生效） |
| `scoring 模块的权重`、`factor 目录下的配置` | tier 0 / `allow` | 档 1 改道（命门路径仅匹配带 `/` 字面） |

现有规则只覆盖条款 §十三.3 三个**明示**形态（`sk-`/`Bearer`/`token=`）+ `user=`/`username=` 标注式账号 + Unix/`C:/` 路径，未覆盖「等形态」的常见等价写法。**为何不判 FAIL**：派单 §四 C4(b) 只要求「四类各一规则」，C2 只要求「按 `outbound_route.yaml` 打码」，实现与自身契约字面一致；且本单 §二/§九 明确**不做通道物理切换**，漏判今日不构成活体泄露。**升级条件**：若 PM 认定条款「等形态」为强制覆盖范围，则本项应判 FAIL 并返工。建议返工范围＝扩 `config/outbound_route.yaml` 规则（通用密钥标签、无分隔符账号、Windows 反斜杠路径、无斜杠路径别名）+ 补对应用例，改动小、不触实质逻辑。

**C-2（P2，可用性）· 档 3 误伤无二次放行**：短文本含 ≥2 个因子名即 `block`（实测 `MACD_DIF 与 RSI_14 共振` → block），`block` 无复核/最小放行通道。属设计取舍，建议后续给 block 加人工复核入口或阈值调优，不在本单返工范围。

**C-3（P2，条款↔实现口径不一致）· 角色名未打码**：条款 §十三.3 把「角色名与真实姓名」同列人名，实现仅按「姓名/联系人/负责人/提交人/作者：中文姓名」标注式打码，`PM/开发/守门人` 原样外发。需 PM 裁定：或在 `known_names` 补角色名，或修订条款把角色名移出打码范围（本复核不代改）。

**C-4（P3，措辞精度）**：交付件称 `decide()`「纯函数」，实测为每次调用重读 yaml + catalog（无缓存），严格意义非引用透明；建议措辞改「无副作用、无网络」以避免后续误用为热路径。

**C-5（P3，数字口径）**：交付件 §零 自述「4 文件 632 行」，实算新增 609 行（其 E4 行自述 `+20/+53/+339/+197` 即为 609，632 疑按 patch 文件行数 633−1 计）；派单标「915 字符」实测 914（尾换行）。均非实质偏差，登记备查。

**C-6（P0，结案前必做·PM 动作）· `纲领/VERSION.md` 未登记 §十三 新指纹**：worktree `05-公共条款.md` sha256 = `75ea7a8345f7c896914db2666aee10831f417477a6e7c983606ec959487ccc80`，而 `VERSION.md` 登记值仍为 `4c4d098e…`（当前主仓未应用 patch，故今日启动校验仍 PASS）。patch 一落主仓，**所有角色会话启动模板第 8 步将全线报「文件已变更但未登记」**。须在结案同批把 §十三 变更与 05 新指纹登记进 `VERSION.md`（含原值→新值），否则后续会话会误判读到旧版纲领。

## §四 边界声明（R11 纪律）

- 只读复核：未改任何仓库文件（除本单 outbox 交付目录）、未写 DB、未 commit、未 push、未签核、未代 PM/开发产出。
- 沙箱：`/tmp/qa_737sandbox`（git archive 基线 + patch），探针与测试全部在沙箱内跑，结案同批清理（`/tmp/qa_737*`）。
- 未采信交付件自述：所有指纹、测试、裁决、形式机检均在本机重跑落盘（见 Evidence Matrix）。
- 未做的事（留待 PM 裁决）：C-1 是否升级为 FAIL、C-3 角色名是否入打码范围、C-6 VERSION.md 登记时机。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -c "import sys; print(sys.version.split()[0])"` | 3.14.10（pytest 同解释器） | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E0_precheck.txt | 1798615664 | 1812 | 366b6699e61a8afc7e099b0a8c2ee38e |
| E0 | `ls -l` + `md5sum` + `git -C .worktrees/DS-DEV-737 rev-parse HEAD/status` | 交付 10,994B `dc0ab050…`、patch 31,654B `8768096e…`、DONE `fc0ce9bb…`、manifest `1d2d4a01…`；worktree detached `17ece60a`，改动面 4 件 | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E0_precheck.txt | 1798615664 | 1812 | 366b6699e61a8afc7e099b0a8c2ee38e |
| E1 | `git archive 17ece60a` → `git apply --check` → `git apply` → `md5sum`/`cmp` | `--check` OK；numstat 20/53/339/197；4 件 MD5 与派单 §一 全等（4/4），与 worktree `cmp` 全 `IDENTICAL` | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E1_patch_apply.txt | 1798615664 | 1163 | fde8293918cc3d8457a68cf3c71c3a3c |
| E2 | `pytest orchestrator/v1/tests/test_outbound_guard.py -v` + `grep -cE 'skip\|xfail'` | **11 passed**；skip/xfail 命中 0；测试内 `socket` 阻断在位 | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E2_pytest.txt | 1798615664 | 1792 | 57284fc1dde2966e05d21d773f7c2d68 |
| E3 | `probe_qa737.py`（16 例三档裁决 + 打码可逆性 + 15 例覆盖度反例） | 档 1 恒 `kaggle-ollama`+兜底两条；档 2 三种编码零回露；档 3 block 无目标通道；覆盖度反例 15 例中 8 类漏判（C-1） | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E3_E4_E5_probe.txt | 1798615664 | 7749 | 4701f49d6f4380b422ec2dcd8c1d44d1 |
| E4 | `probe_qa737.py` C3 段（trace 字段 / .fail / 8 线程并发） | 档 2 trace 仅「打码后文本」；写失败落 `t.jsonl.fail` + stderr ALERT；并发 40 条全合法 JSON、0 交错 | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E3_E4_E5_probe.txt | 1798615664 | 7749 | 4701f49d6f4380b422ec2dcd8c1d44d1 |
| E5 | `probe_qa737.py` C4/C1 段（schema 突变 6 例 + 185 因子名单集合核对） | 6 例全部 `RouteConfigError`；catalog 185/185 集合相等；`ma_5`/`MA_5`/`Ma_5` 同判档 1 | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E3_E4_E5_probe.txt | 1798615664 | 7749 | 4701f49d6f4380b422ec2dcd8c1d44d1 |
| E6 | `interpreter_version_check.check_deliverable_text` + `queue_ticket._check_matrix` + §十三 逐字 diff | 解释器行 PASS（3.14.10）；matrix PASS（七列 + E1–E5 + 值校验）；§十三 914 字符/1,728B 与派单 MD5 同 `acad0625…`；heading/三必答/证据 5 件齐 | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E6_form.txt | 1798615664 | 1948 | 08d7b7f6da81b3f3c44c2cbb7f1f3853 |
| E7 | `grep` 网络依赖 + `md5sum` catalog + `git status data/` + 主仓 state 探测 | 网络依赖 0 处；catalog 主仓/worktree 同 `a456070f…`；`data/` 干净；主仓无 `outbound_trace.jsonl`；patch 仅 4 文件；未动台账/索引 | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E7_boundary.txt | 1798615664 | 1008 | f7784f4d059f5462cf9b49f33c104908 |
| E8 | patch 行数实算 + 交付件自述数字 grep | 609 新增/0 删除（patch 633 行）vs 自述 632 行；§十三 914 字符 vs 派单 915（口径差） | 虚拟团队/流转/_queue/outbox/DS-QA-372.1/evidence/E8_numbers.txt | 1798615664 | 1235 | 62ce306f3d1f024e30725795d12fb35d |
