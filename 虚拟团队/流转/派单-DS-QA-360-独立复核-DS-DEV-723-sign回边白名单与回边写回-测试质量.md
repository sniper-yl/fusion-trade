# 派单 · DS-QA-360 · 独立复核 DS-DEV-723 sign 回边白名单与回边写回 · 测试质量

> **单号** DS-QA-360｜**索引** #736｜**派单回合** PM-1692（2026-12-28 22:24）
> **角色**：测试/质量（QA）｜**优先级** P1｜**性质**：R11 独立复核（纯只读：不写库、不改码、不 commit、不碰 `data/`）
> **被复核单**：DS-DEV-723（#735）attempt 2｜**施工基线** `b4d3848`｜**锚定 worktree** `/tmp/qt723_anchor`（detached at `b4d3848`）｜现 HEAD `36680a0`
> **前序**：PM-1691 判 attempt 1 全 TBD 骨架证据无效、退回补实；PM-1692 粗评 attempt 2 **PASS**，解锁本单。

---

## §一 取件自检五要素（开工前逐项确认，会话正文回一行）

1. **单号**：`DS-QA-360`（票 `_queue/inbox/DS-QA-360.1.md`，attempt=1）；
2. **被复核件**：`_queue/outbox/DS-DEV-723.2/交付-DS-DEV-723-sign回边白名单与回边写回-开发.md`（**5806 B / `10db7c5372cee34ebe587bae50d5be37`**）——先复算 MD5，不符即停手回报；**严禁采信 attempt 1 骨架**（855 B / `491dce98…`，E1–E5 全 TBD）；
3. **patch**：`_queue/outbox/DS-DEV-723.2/patch-DS-DEV-723-sign回边白名单与回边写回-开发.patch`（**32667 B / `c97694b9111494efc9936c705c751f18`**；618 行 +412/−45，5 文件 = `orchestrator/v1/orchestrator.py`、`sign_gate.py`、`writeback.py`、新测 `tests/test_dev723_back_to_whitelist.py`、改写 `tests/test_writeback.py`）；
4. **回执**：`_queue/outbox/DS-DEV-723.2/DONE_DS-DEV-723.md`（**251 B / `4abaa9942513d0c7749e0054a615af95`**，stage=dev / attempt=2）；
5. **证据**：`_queue/outbox/DS-DEV-723.2/证据-E1..E5-*.log` 5 件全实算指纹：
   E1 `ec18cabdbe873517259a4f49b5bbe05e`（444 B）／E2 `99c88ad6208eb4b4f579014da79fe2a8`（1050 B）／E3 `5ebc474096d5a440103d17fd26ecd20b`（1031 B）／E4 `6edd9c59b99b993facc3797c70383942`（1816 B）／E5 `ead333978fe947eeb666faf8f329fae3`（349 B）。

> 上述 5 项任一不符 → 判「复核错单」，停手回报，不按记忆或邻单件继续。

## §二 判据

| # | 判据 | 要求 |
|---|---|---|
| C1 | 四件齐 + 实算矩阵 | 交付件 / patch / DONE / E1–E5 五件齐全，§一 指纹复算一致；`_check_matrix` 对 attempt 2 交付件返回 True（前 3 列无占位、size/mtime>0、MD5 非零） |
| C2 | patch 解出物 | 在锚定树 `/tmp/qt723_anchor`（`b4d3848`）`git apply --numstat` = 派单 §五 4 文件 + `test_writeback.py`（T23-3 要求改写）；解出 5 文件与主仓 HEAD `cmp` 逐字节 IDENTICAL；无 `data/`、台账/索引本体、纲领 |
| C3 | 锚定基线独立 apply | `/tmp/qt723_anchor` `git apply --check --whitespace=nowarn <patch>` rc=0 → 临时副本 `git apply` rc=0 → 自跑 `test_dev723_back_to_whitelist.py` + `test_writeback.py`（预期 36 passed / 8 subtests）贴输出；并显式登记「代码已由 PM-1689/1690 先上车入 HEAD、patch 相对 HEAD 不可 apply」的基线锚定事实，不得误判越权 |
| C4 | T23-1/T23-2 行为 | 表外目标 `check`/`test`、表外来源、空 `reason` 均拒 `E001` 且卡片零移动；三迁出态合法打回写索引状态「执行中」+ 必写词 + 流水 +1 行；重复打回幂等；写回失败留卡 fail-closed；`test` 态仅 QA |
| C5 | T23-3/T23-4 兼容 | `writeback.py` 已无「SL 行拒绝」入口/区块拒写；DS/SL 同走审计通道、跨线编号错配保护保留；`close` 路径行为不变；`test_writeback.py` SL 拒写断言已同步改写 |
| C6 | 零写库与零越界 | 纯只读复核，不写生产库/`data/`、不改台账/索引/纲领/他单交付件；K-1 patch 目标路径零命中禁改域 |
| C7 | 回归 | 交付 E3 主仓口径 `641 passed, 97 subtests, 0 failed`，QA 自行复跑 patch 解出物聚焦三套件（`test_writeback`/`test_min_loop_contract`/`test_dev362_auto_issue`）无新增 FAILED |
| C8 | 报告格式 | 首行 `# 复核报告：DS-QA-360`；`## Evidence Matrix` 七列实值；结论写 `PASS` / `PASS_WITH_CAVEAT` / `FAIL`，并含产出会话声明 |
| C9 | 独立性 | 不采信交付件自述与 PM 粗评结论，须自行复现后判 |

## §三 输出要求

- 报告落 `_queue/outbox/DS-QA-360.1/复核报告-DS-QA-360-R11独立复核-DS-DEV-723-sign回边白名单与回边写回-测试质量.md`，随后 `seal --tid DS-QA-360 --role qa --repo-root /tmp/qt723_anchor --baseline b4d3848`。
- 纯只读；临时产物只放 `/tmp/qa360/`；锚定 worktree `/tmp/qt723_anchor` 只读使用，不得 reset/改写。
- 会话正文回报一行（结论 + 锚定树计数 + C2/C3 判定）。

## §十 Git 结案提交锁定（四字段）

- ① 归属线：协调线（结案人=PM；DS-* 系统线 + 验证层/闸门修复）
- ② 预取编号：PM-1371 起按取号规则（当前台账 `## 回合 PM-` 1370 条；漂移则重算），R11 结案后 PM 取号
- ③ 结案判据：C1–C9 全过或 PASS_WITH_CAVEAT 无非阻断遗留；代码已由 PM-1689/1690 入库，本单补交粗评/R11 报告/派单/索引/台账审计件
- ④ 交付物边界：`_queue/outbox/DS-QA-360.1/` 复核报告 + DONE；禁扩缩、禁 `git add .` / `git add -A`

*PM · 2026-12-28 · PM-1692 · 派单 DS-QA-360（R11）*
