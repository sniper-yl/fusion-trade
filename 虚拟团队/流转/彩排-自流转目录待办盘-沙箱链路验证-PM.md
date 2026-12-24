# 彩排：自流转目录待办盘 · 沙箱链路验证 · PM

> **性质**：方案 A（协议 v1）落地后的**第一次真实链路彩排**，沙箱 `/tmp/qrtest`，未碰生产 `_queue`、未起任何会话（全程 `--no-spawn`）。
> **回合**：PM-1592｜**日期**：2026-12-24｜**工具**：`scripts/queue_ticket.py` / `scripts/queue_monitor.py`（DS-DEV-358 交付，commit `994accf`）

---

## §一 结论

链路**能走通**（发票 → 领票 → 盖章 → 收件体检 → PM 摘要 / 退回），机械体检的 8 项判据**逐项生效**、fail-closed 正确。但彩排暴露 **2 个必须修的真缺陷**（C-15、M5 复现），二者都会在生产 cron 下**误杀正常票**。

## §二 逐步实测

| # | 动作 | 命令 | 实测 |
|---|---|---|---|
| 1 | 建盘 | `queue_ticket.py init` | 六区目录建立 ✅ |
| 2 | 发票 | `issue --tid DS-TEST-9001 …` | **正确拒绝**：`单号第二段无法映射角色：'TEST'` ✅（单号即角色契约生效） |
| 3 | 发票 | `issue --tid DS-DEV-9001 --stage dev --role dev --priority P1 --pointer <派单>` | `inbox/DS-DEV-9001.1.md` ✅ |
| 4 | 领票 | `claim --role dev --claimant probe --json` | `claimed/dev/`，租约 `lease_until=+2h` ✅ |
| 5 | 盖章（空目录） | `seal --tid …` | ❌ fail-closed：`缺 outbox/DS-DEV-9001.1`，rc=1，不写 DONE ✅ |
| 6 | 盖章（23B 文件） | `seal --tid …` | ❌ 5 项不过：`>200B` / `Evidence Matrix 七列(E1–E5)` / `三必答声明三字段` / `patch` / 首行 ✅ |
| 7 | 盖章（合规件 + patch） | `seal --tid … --repo-root <repo>` | ✅ 8 项全过 → 写 `DONE_DS-DEV-9001.md`（254B） |
| 8 | 收件体检（**漏 `--repo-root`**） | `queue_monitor.py --no-spawn` | ⚠️ 判「不合格 `patch 可应用`」→ 票进 `bad/` + `report_pm` 退回 |
| 9 | 收件体检（带 `--repo-root`） | `queue_monitor.py --repo-root <repo> --no-spawn` | 已无可检项（票已进 `bad/`） |

流水 `_log` 逐条落盘正确：`claim` → `seal_fail`×2 → `seal` → `rejected` → `report_pm`。

## §三 彩排暴露的缺陷（均为生产风险）

### C-15 · `queue_monitor` 缺 `--repo-root` 时不 fail-fast，反而把好票判死（新登记）

- **现象**：`seal` 给了 `--repo-root` 判 patch `rc=0` 通过；同一份产物，`queue_monitor` 未给 `--repo-root` 就直接判「不合格」→ 票进 `bad/` + 发退回。
- **危害**：cron 配置只要漏一个参数，**所有票都会被判死**（印章已过也照杀），且票落 `bad/` 后不再自动重试 → 自流转整体静默停摆。
- **应改**：`repo_root is None` 时**拒绝运行并 exit≠0**（与 seal 同口径），或对「无法校验」的判据标 `skipped` 而非 `failed`。

### M5 / K-2 · `expire` 不看租约，刚领的票立刻被回盘（DS-DEV-359 原 M5，已实证）

- **现象**：`claim` 后租约 `15:48` 到期，13:48 立即 `expire --tid` → **直接回盘**且 attempt 累加；连做 2 次 → 逼近 `3 次 → bad`。
- **危害**：cron 里若跑 `expire --tid`（而非按租约批量），正在干活的票会被回盘 → 重复 spawn 分身。
- **应改**：`expire` 先读票头 `lease_until`，未到期 → 拒绝并 exit≠0。

### 观察项（不阻断）

1. `seal`/`monitor` 的 `--repo-root` 是「可选」参数，但**实际必填**——建议改为必填或从 config 兜底，二者取一。
2. 票进 `bad/` 后无 PM 取回命令（`return` 只服务 claimed 态）——是否需要 `bad` 取回，待协议 v1 迭代时定。
3. `issue` 的 attempt 编号与回盘后文件名（`inbox/…1.md` 固定 `.1`）在多次 attempt 下是否冲突，本次未覆盖，留待真单彩排观察。

## §四 处置

- C-15 与 M5 并入 **DS-DEV-360（#704）**（原 DS-DEV-359 的 M2–M6 批次），与 C-12/C-13/C-14 同批修。
- 沙箱 `/tmp/qrtest` 已删除，未留生产痕迹。

*PM · 2026-12-24 · PM-1592 · 彩排：目录待办盘沙箱链路*
