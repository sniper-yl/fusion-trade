# 粗评：DS-DEV-723 sign 回边白名单对齐回边表 + 回边同批写回 + SL 行机械迁移 · PM

> **单号** DS-DEV-723｜**索引** #735｜**粗评回合** PM-1692（2026-12-28，接 PM-1691 骨架证据退回）
> **结论**：**PASS（放行 R11 DS-QA-360 / #736 新派发）**

## 一、取件核对（attempt 2，queue accepted）

| 件 | size | mtime | MD5 |
|---|---:|---:|---|
| `_queue/outbox/DS-DEV-723.2/交付-DS-DEV-723-sign回边白名单与回边写回-开发.md` | 5806 | 1798467670 | `10db7c5372cee34ebe587bae50d5be37` |
| `patch-DS-DEV-723-sign回边白名单与回边写回-开发.patch` | 32667 | 1798467379 | `c97694b9111494efc9936c705c751f18` |
| `DONE_DS-DEV-723.md` | 251 | 1798467685 | `4abaa9942513d0c7749e0054a615af95` |

E1–E5 五件证据均实算指纹：`ec18cabd…/444B`、`99c88ad6…/1050B`、`5ebc4740…/1031B`、`6edd9c59…/1816B`、`ead33397…/349B`。attempt 1 全 TBD 骨架与不可 apply 的 58 行残 patch 已由本 attempt 2 覆盖；`pm_inbox/_accepted/DS-DEV-723.md` 现为 `stage=dev（attempt=2）`、`六项全过`、`+412/-45`。

## 二、粗评逐项

1. **施工基线锚定（流程倒置处置）**：代码已由 PM-1689/1690/1690b/1690d「先上车」提交入 HEAD（`eed25db`/`bab6212`/`d7d36bf`/`583fa85`），派单施工基线为 `b4d3848`。本单不修改 `scripts/queue_ticket.py`、不放宽 `_check_patch`/`_check_matrix`，以 `b4d3848` 分离 worktree `/tmp/qt723_anchor` 作 `--repo-root`；真 `b4d3848..HEAD` 618 行 patch 在锚定树上 `git apply --check rc=0`（E2/E5），解出 5 文件与主仓 HEAD `cmp` 全 IDENTICAL；`583fa85..HEAD` 本单 5 文件零后续改动。
2. **T23-1 白名单**：仅 `dev` 迁入、`pm-review`/`test`/`test-review` 迁出；表外 `check`/`test` 拒 `E001`、卡片零移动；`reason` 必填（E4 grep + E1 T1/T2/T8）。
3. **T23-2 同批写回**：回边分支调 `writeback.writeback_state`，状态格「执行中」、备注必写词、流水 +1 行、重复打回幂等、写回失败留卡 fail-closed（E4 grep + E1 T3/T4/T5）。
4. **T23-3 SL 行机械迁移**：`writeback.py` 入口/区块 SL 拒写已移除（E4 确认「SL 行拒绝」零命中），DS/SL 同走审计通道、跨线编号错配保护保留（E1 T7/T9）；`test_writeback.py` 断言按派单 T23-3 同步改写。
5. **T23-4 回归**：E1 聚焦 36 passed/8 subtests；E4 派单 §三-A 三套件 50 passed/6 subtests；E3 主仓全仓 `641 passed, 97 subtests, 0 failed`，与 PM-1691 同口径零新增 FAILED。
6. **越权边界与闸门**：K-1 实际目标路径零命中禁改域（正文 `SL-DEV-901` 仅告警）；七列矩阵 + 三必答齐；未接生产库、未改 `data/`/台账本体/纲领；代码入库属 PM-1689/1690 既有回合。

## 三、放行与后续

- **#735 执行中 → 待复核**；**#736 DS-QA-360 暂缓 → 已派发**（R11 独立复核，纯只读）。
- R11 须沿用锚定基线 `b4d3848` 与 `/tmp/qt723_anchor` 复核 patch 解出物；不得把「代码已在 HEAD」误判为「无交付」或「越权改动」；不得采信 attempt 1 骨架。
- §十锁定：PM 结案提交，代码已入库（PM-1689/1690），本单补交交付件/patch/粗评/R11 报告。

*PM · PM-1692 · 2026-12-28*
