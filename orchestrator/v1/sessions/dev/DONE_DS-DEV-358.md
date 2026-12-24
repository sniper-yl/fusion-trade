---
task_id: DS-DEV-358
stage: check
role: dev
status: done
created_at: 2026-12-24T07:40:00+08:00
done_at: 2026-12-24T07:40:00+08:00
---

# DONE · DS-DEV-358 · 自流转目录待办盘实现（值班员 + 票 + 收件盘）

> **单号**：DS-DEV-358　**索引**：#699　**台账回合**：DEV-109（PM-1576 预取）
> **承接角色**：开发（本会话）　**基线**：`7561162`　**R11**：另单 DS-QA-341（#700，dev 不代判）
> **交付件**：`虚拟团队/流转/交付-DS-DEV-358-自流转目录待办盘实现-开发.md`
> **patch**：`虚拟团队/流转/patch-DS-DEV-358-自流转目录待办盘实现-开发.patch`（6 文件，基线 `7561162`，`git apply --check` rc=0）

## 交付物

| # | 文件 | 内容 |
|---|---|---|
| T1 | `scripts/queue_ticket.py` | init / issue / claim（同盘 os.replace + 租约 2h）/ seal（fail-closed）/ return（attempt+1）/ expire（3 次进 bad）/ status |
| T2 | `scripts/queue_monitor.py` | 值班员四件事 + 并发上限 dev1/qa2/de1/ar1 + P0插队/FIFO/防饿死 + 机械体检 → pm_inbox/bad |
| T3 | `scripts/role_prompt.py` | 启动词 + 领活提醒（**不带单号**） |
| T4 | `.gitignore` / `scripts/dispatch_template.md` / `orchestrator/v1/config/cron_queue_monitor.sh.example` | 运行态 ignore / 发票三步 / 每分钟 cron 示例（不改现网） |

## 验收（E1–E9 全 PASS）

沙箱 `/tmp/queue358/`（harness.py 自检脚本），9 项全 PASS：
E1 全链 issue→claim→seal→return→claim(2)→seal；E2 抢票仅一成功；E3 3 次过期进 bad；
E4 六种缺陷 seal 全失败且不产 DONE；E5 pm_inbox 六字段齐；E6 P0插队/FIFO/并发1/防饿死；
E7 dry-run 零写 + `_queue` 被 ignore；E8 假 bin 验 setsid+timeout+prompt（另真 zcode 最小 prompt rc=0 response=OK）；
E9 `orchestrator/v1` unittest **Ran 91 OK** + 禁改域零改动。

## 三必答声明

1. **数据口径声明**：`data/` 零写入；沙箱仅 `/tmp/queue358/`；未触碰复权/`adj_factor`/`level_tag`。
2. **指标来源声明**：E1–E9 命令与真实输出见交付件 Evidence Matrix（mtime/size/MD5）。
3. **未成交·未执行记录声明**：无任何交易；未在真实 `_queue` 投生产票；未起真实任务会话（仅假 `ZCODE_BIN` 沙箱 + 一次中性 cwd 最小 prompt）。

## 边界

旁路 sidecar，**不改现有 orchestrator 代码**（`git status` 代码域零改动）；patch 仅 6 文件；不含 `data/`、不含策略线 SL-*。