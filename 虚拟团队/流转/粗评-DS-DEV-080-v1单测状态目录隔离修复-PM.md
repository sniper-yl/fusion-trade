# 粗评：DS-DEV-080 · v1 单测状态目录隔离修复（PASS）

> **评者**：项目经理（PM）　**回合**：PM-1146　**对象**：`交付-DS-DEV-080-v1单测状态目录隔离修复-开发.md` + 工作区代码（`test_done_guard.py` 99 行改动、`test_state_map.py` +14、`tests/test_080_isolation_guard.py` 3 测）+ 取证 `data/dsdev080/`

## 一、结论：PASS（进入 R11 派发 DS-QA-242）

**根因与修法核**：P0 根因（`TestCollectFlow.tearDown` 对实盘 `V1_ROOT` 子路径 rmtree）修法为 `tempfile.mkdtemp` 沙箱根 + monkeypatch `safeio.V1_ROOT` 与 `v1bridge.{V1_ROOT,SESSIONS,STATE,TASKS}`，tearDown 只删沙箱句柄——方向正确，实盘路径零触碰。

## 二、§三-A 判据 PM 独立复跑（/tmp 沙箱，遵 PM-1136 约定，实盘零改动）

| 判据 | PM 复跑结果 |
|---|---|
| J4 全量绿 | `tests/` discover **48 测 OK**（isolation 3 + routing 14 + 077 15 + 078 16）+ `test_done_guard` **12 OK** + `test_state_map` **16 OK**，与交付自述 80 测口径一致 |
| 隔离护栏 | `test_080_isolation_guard.py` 3 测 OK；沙箱内跑完全套后实盘 `state/receipts`(16)/`state/done_inbox`(15) 计数不变、`DONE_DS-DEV-078.md` md5 前 8 位 `67eac75a` 不变 |
| J5 负向自证 | 交付件取证 `data/dsdev080/prefix_run.log`/`post_run.log`：HEAD 版复现删目录、修复版 26/26 全在 md5 一致 |
| J1~J3 | `data/dsdev080/` status 前后差 0、receipts/inbox md5 逐份一致、目录 test -d 全 0（交付件 §二原样输出核过） |

## 三、反例确认

- 改坏隔离（去掉 monkeypatch）→ isolation guard 测应翻红：3 护栏测断言实盘路径不被触碰，具备双向性（交付件 §四自证 + PM 认可设计）
- 未发现为凑绿放松的断言；既有 77 测保留

## 四、零越权

改动面=派单授权面（test_done_guard.py/test_state_map.py/新增单测）；无台账/索引/justified_exceptions/他人代码写入；未 commit/push。

## 五、CAVEAT 登记（转 R11 复核单）

1. 沙箱复跑中 `test_three_read_077/078` 初跑报 FileNotFound（沙箱缺 `虚拟团队/05-台账.md`），补拷后全绿——属沙箱环境准备，非代码缺陷；R11 复核时注意同样准备
2. `test_state_map` 的 16 测含 safeio 路径推断用例，对仓库目录结构敏感，R11 请在等价位移沙箱复跑确认

*项目经理（PM） · 2026-12-08 · PM-1146 · DS-DEV-080 粗评 PASS*