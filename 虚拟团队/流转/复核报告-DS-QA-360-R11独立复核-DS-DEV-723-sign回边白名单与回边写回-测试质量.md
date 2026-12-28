# 复核报告：DS-QA-360

> 单号 DS-QA-360｜角色 测试/质量（QA）｜性质 R11 独立复核（纯只读）｜被复核单 DS-DEV-723（#735）attempt 2
> 施工基线 `b4d3848`｜锚定 worktree `/tmp/qt723_anchor`（只读）｜现 HEAD `36680a0`｜结论：**PASS**

## §一 取件自检五要素

1. 单号 `DS-QA-360`，票 attempt=1，指针指向 `虚拟团队/流转/派单-DS-QA-360-独立复核-DS-DEV-723-sign回边白名单与回边写回-测试质量.md`；
2. 交付件 `_queue/outbox/DS-DEV-723.2/交付-DS-DEV-723-sign回边白名单与回边写回-开发.md`：5806 B / `10db7c5372cee34ebe587bae50d5be37` —— 与派单一致；严禁采信的 attempt 1 骨架未使用；
3. patch `_queue/outbox/DS-DEV-723.2/patch-DS-DEV-723-sign回边白名单与回边写回-开发.patch`：32667 B / `c97694b9111494efc9936c705c751f18` —— 与派单一致；
4. 回执 `_queue/outbox/DS-DEV-723.2/DONE_DS-DEV-723.md`：251 B / `4abaa9942513d0c7749e0054a615af95`（stage=dev / attempt=2）—— 与派单一致；
5. 证据 E1–E5 五件：E1 `ec18cabdbe873517259a4f49b5bbe05e`（444 B）、E2 `99c88ad6208eb4b4f579014da79fe2a8`（1050 B）、E3 `5ebc474096d5a440103d17fd26ecd20b`（1031 B）、E4 `6edd9c59b99b993facc3797c70383942`（1816 B）、E5 `ead333978fe947eeb666faf8f329fae3`（349 B）—— 全部实算一致。

五项一致，无「复核错单」；`_check_matrix` 对 attempt 2 交付件返回 `True`（七列 + E1–E5 在位 + 值校验通过）。

## §二 判据核验（C1–C9）

| # | 判据 | 实查 | 结论 |
|---|---|---|---|
| C1 | 四件齐 + 实算矩阵 | §一 五项 MD5/size 全一致；`_check_matrix`=True | PASS |
| C2 | patch 解出物 | `git apply --numstat` = 5 文件（orchestrator.py / sign_gate.py / writeback.py / test_dev723_back_to_whitelist.py / test_writeback.py，412+/45−）；解出 5 文件与主仓 HEAD 逐字节 `cmp` 全 IDENTICAL；禁改域（data/、台账/索引本体、纲领）零命中 | PASS |
| C3 | 锚定基线独立 apply | `/tmp/qt723_anchor` HEAD=`b4d38486df807aa201243b17ff7b582323c26efb`，`apply --check --whitespace=nowarn` rc=0；干净归档树 `/tmp/qa360/tree1` 独立 apply rc=0；聚焦 36 passed / 8 subtests passed | PASS |
| C4 | T23-1/T23-2 行为 | `sign_gate.BACK_TO_STATES=("pm-review","test","test-review")`、回边目标仅 `dev`；`cmd_sign` 回边分支跳过子步解析并同批 `writeback.writeback_state`，写索引状态「执行中」+ 必写词 + 流水 +1 行、幂等、fail-closed；`test` 态仅 QA；`test_dev723_back_to_whitelist.py` 全绿 | PASS |
| C5 | T23-3/T23-4 兼容 | `writeback.py` 已无「SL 行拒绝」入口/区块拒写（保留 `_SL_TID` 仅用于跨线编号错配保护），DS/SL 同走审计通道；`close` 路径不变；`test_writeback.py` E6 断言改为 SL 打通成功 + 跨线冲突保留，全绿 | PASS |
| C6 | 零写库与零越界 | 本复核纯只读：未写生产库/`data/`、未改台账/索引/纲领/他单交付件；锚定树未 reset/改写；K-1 patch 禁改域零命中 | PASS |
| C7 | 回归 | 交付 E3 主仓口径 `641 passed, 97 subtests, 0 failed`；QA 在 patch 解出物复跑聚焦二套件 `36 passed, 8 subtests`、三套件 `50 passed, 6 subtests, 0 failed` | PASS |
| C8 | 报告格式 | 首行 `# 复核报告：DS-QA-360`；`## Evidence Matrix` 七列实值；结论 `PASS`；含三项声明与产出会话声明 | PASS |
| C9 | 独立性 | 不采信交付件自述与 PM 粗评结论，全部经实算 MD5、锚定树独立 apply/cmp、独立 pytest 复跑与源码检视后判 | PASS |

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| E1 | `md5sum` + `wc -c` + `queue_ticket._check_matrix` | §一 五项 MD5/size 全一致；`_check_matrix=True` | `/tmp/qa360/E1.log` | 1798470093 | 1850 | 02d7cd0bc4c7816583b17b710ed6f0e5 |
| E2 | `git -C /tmp/qt723_anchor apply --numstat` + 禁域 grep + 5 文件 `cmp` | 5 文件 412+/45−；禁域 NONE；5 文件 IDENTICAL | `/tmp/qa360/E2.log` | 1798470093 | 620 | f633a13653bb3e8fbaebda9f88645402 |
| E3 | `git -C /tmp/qt723_anchor apply --check` + 临时树 apply + MD5 对拍 | anchor=`b4d3848`，check rc=0；5 文件 MD5 全同 HEAD | `/tmp/qa360/E3.log` | 1798470103 | 953 | ea753b6bfab7a411ddf3300b5d0463e0 |
| E4 | `pytest test_dev723_back_to_whitelist.py test_writeback.py -q -p no:randomly -p no:cacheprovider`（`/tmp/qa360/tree1`） | `36 passed, 8 subtests passed in 1.40s` | `/tmp/qa360/E4.log` | 1798470095 | 323 | 4401a5a7e4dc7b24cbe901aed7b49027 |
| E5 | `pytest test_writeback.py test_min_loop_contract.py test_dev362_auto_issue.py -q -p no:randomly -p no:cacheprovider`（`/tmp/qa360/tree1`） | `50 passed, 6 subtests passed in 2.73s` | `/tmp/qa360/E5.log` | 1798470098 | 341 | 7b06cb80ea33e83828994215c5fc469c |

## §三 三项声明与产出会话声明

- **数据口径声明**：本单为纯只读代码与测试契约复核，未读写任何行情库、`data/` 或复权因子，未引入或变更数据口径。
- **指标来源声明**：无指标计算与来源变更；判定依据为派单指针、实算 MD5、锚定树 patch apply/cmp 与 pytest 实跑输出，不采信交付件自述。
- **未成交·未执行记录声明**：无交易执行，无模拟下单、无未成交记录。
- **产出会话声明**：本报告由测试/质量（QA）会话独立产出，仅落 `_queue/outbox/DS-QA-360.1/` 复核报告与 DONE 回执，随后以 `seal --tid DS-QA-360 --role qa --repo-root /tmp/qt723_anchor --baseline b4d3848` 盖章；临时产物仅存 `/tmp/qa360/`，纯只读复核不 commit、不改他单件。

*测试/质量（QA） · 2026-12-28 · DS-QA-360 · R11 独立复核结论 PASS*
