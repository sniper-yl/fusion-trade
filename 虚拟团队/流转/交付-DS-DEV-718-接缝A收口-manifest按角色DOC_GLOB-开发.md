# 交付：DS-DEV-718 · 接缝 A 收口：受理清单按角色 `DOC_GLOB` 收录 · 开发 · 第 1 次

> **单号** DS-DEV-718｜**索引** #723｜**票** `_queue/claimed/dev/DS-DEV-718.1.md`（attempt=1，stage=check）
> **承接角色** 开发（系统线）｜**优先级** P1｜**线**：系统线 DS
> **派单基线** `8b4ae60`；施工时 HEAD = `9cd2fd0`（PM-1663 临时落码 717 接缝 B；本 patch 已按该 HEAD 重新生成并 `git apply --check` 通过）
> **结论**：T18-1 / T18-2 / T18-3 全部满足；E1–E5 实值见 §四。

## §一 三必答三字段

- **数据口径声明**：本单不读写任何行情/财务数据；运行主库与分钟线库（路径见 AGENTS.md 第一节唯一路径约定）零访问。改动只在 `scripts/queue_ticket.py` 的 `_artifact_manifest`、`check_delivery` 受理清单分支及其唯一调用点 + 一个新增单测文件；无复权口径相关改动。
- **指标来源声明**：无业务指标。唯一"指标"是 pytest 用例结果（passed/failed 计数）与 `git apply --check` 返回码，来源均为本机实跑命令，命令与输出摘要见 §三/§四。
- **未成交·未执行记录声明**：无交易动作。未执行项：无。

## §二 改动清单

| # | 文件 | 改动 | 判据 |
|---|---|---|---|
| 1 | `scripts/queue_ticket.py` `_artifact_manifest` | 签名加 `role` 参数；主交付件按 `DOC_GLOB[role]` 收录（dev/de→`交付-`、qa→`复核报告-`、ar→`裁定-`）；`PATCH_ROLES`（dev/de）追加 `patch-<tid>-*.patch`；未知角色返回 `[]`（fail-safe，不回落 `交付-`）；按文件名去重 | T18-1 / T18-3 |
| 2 | `scripts/queue_ticket.py` `check_delivery` 调用点 | `_artifact_manifest(outbox_dir, tid)` → `_artifact_manifest(outbox_dir, tid, role)`，与 `_find_main_doc` 同一份 `DOC_GLOB`，消除第二套收录规则 | T18-1 |
| 3 | `scripts/queue_ticket.py` `check_delivery` 受理清单分支（T18-2） | 清单为空（`meta_list == []`）时追加失败项「受理清单为空（role=… 无匹配主交付件），拒绝冻结 []」并返回，**不写** `.accepted_manifest.json`，不再静默通过空清单 | T18-2 |
| 4 | `orchestrator/v1/tests/test_dev718_manifest_roles.py`（新建） | 7 条单测：沙箱四角色/未知角色/空转即拒/无关文件排除 + 真实 outbox 全目录×全角色对拍独立手工 glob + dev/qa 真实样本专项 | T18-1 / T18-2 / T18-3 |

## §三 验收命令与实测值

| # | 命令 | 实测结果 |
|---|---|---|
| T18-1 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/test_dev718_manifest_roles.py -v` | 7 passed in 0.16s（沙箱四角色断言 item 名与数量；真实 qa 样本 `DS-QA-353.1` 复核报告进清单、真实 dev 样本 `DS-DEV-717.1` 交付件+patch 同收） |
| T18-2 | 同 E1（`test_check_delivery_rejects_empty_manifest`）+ E2 存量回归 | 空转即拒用例 PASSED（`accepted_manifest` 项 ok=False、detail 含「受理清单为空」、未写清单文件）；存量 seal/体检 12 passed in 0.16s（`test_dev717_repo_root_done.py` + `test_dev716_seam_gates.py`） |
| T18-3 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/ -q` | 570 passed, 89 subtests passed in 84.53s（全量回归，零 `^FAILED`/`^ERROR`） |
| C8 双树 | 全仓（排除 `.git`/`data`）rsync 到 `/tmp` 第二树，同命令跑全量 | 第二树 570 passed, 89 subtests passed in 82.18s；两树 `^FAILED|^ERROR` 均为空 → diff 为空 |

> 环境注记：本会话默认带 `FT_ZCODE_MODE=host`，该模式下 `tests/test_zcode_adapters.py` 有 5 条常驻宿主用例失败（`常驻宿主不可用`），属会话环境注入、与本次改动无关；`env -u FT_ZCODE_MODE` 后同文件 34 passed、全量 570 passed。E1–E3 证据按干净环境采集。

## §四 Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/test_dev718_manifest_roles.py -v` | 7 passed in 0.16s | 虚拟团队/流转/_evidence/DS-DEV-718/E1-T18-1.txt | 1798371182 | 1140 | 98559e20b8ef714b1c6b8e368ff93e8c |
| E2 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/test_dev717_repo_root_done.py tests/test_dev716_seam_gates.py -q` | 12 passed in 0.16s | 虚拟团队/流转/_evidence/DS-DEV-718/E2-T18-2.txt | 1798371188 | 226 | 4da8751eafbc1941b62bab469048c29d |
| E3 | `cd orchestrator/v1 && env -u FT_ZCODE_MODE ../../.venv/bin/python -m pytest tests/ -q` | 570 passed, 89 subtests passed in 84.53s | 虚拟团队/流转/_evidence/DS-DEV-718/E3-full-suite.txt | 1798371276 | 812 | 7b19c9aaed17b0b3c24a50d760f3d4fb |
| E4 | `git archive HEAD \| tar -x -C <tmp> && git -C <tmp> apply --check --whitespace=nowarn <patch>`（HEAD=`9cd2fd0`） | rc=0（patch 可干净应用） | 虚拟团队/流转/_evidence/DS-DEV-718/E4-patch-apply.txt | 1798371187 | 183 | 30d184bf955536fb8d4e29730f2328f8 |
| E5 | `ls -1 <outbox>/` + `stat` patch + `test -s` 交付件 | 交付件 + patch 两件在位（patch 12617B，交付件非空） | 虚拟团队/流转/_evidence/DS-DEV-718/E5-outbox.txt | 1798371407 | 576 | 5749182e0bd29dea17c3286499d40eb1 |

## §五 遗留与交接

1. **不 commit（按派单 §三）**：本单交付物为 outbox 交付件 + patch + `_evidence/DS-DEV-718/` 证据，均留在工作区待 PM 受理；未提交 git、未 push。
2. **双会话并发注记（已在案）**：施工期间 HEAD 由 `f2e68bb` 前移到 `9cd2fd0`（PM-1663 用 `git apply --cached` 只落 DS-DEV-717 的 hunk）。首次生成的 patch 因此夹带 717 的 `cmd_seal` hunk、对干净 HEAD 应用失败（rc=1）；已按新 HEAD 重新生成，现 patch 仅含本单 `queue_ticket.py` + 新增单测两个文件，E4 rc=0。后续 PM 落本单时请按 patch 或点名文件提交，勿整文件 `git add` 夹带他单改动。
3. **未做项**：未改 `_find_main_doc`（其未知角色仍保留 `交付-` 回落，供 seal/体检主件定位；本单只收口受理清单 `_artifact_manifest` 与 `check_delivery` 受理分支，两者共用 `DOC_GLOB` 常量，语义不再分叉）。未动 `queue_monitor.py`（717 已收口）。
4. **复核提示**：R11 重点看 ① `_artifact_manifest` 未知角色 fail-safe；② `check_delivery` 空清单拒绝分支（`test_check_delivery_rejects_empty_manifest`）；③ 真实 outbox 对拍用例（`test_real_outbox_matches_reference` 覆盖现存全部 outbox 目录 × 四角色 + 未知角色）。
