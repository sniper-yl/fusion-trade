# 交付：DS-DE-283 · dsde122 月度抽查脚本缺陷修复（_proc_lock NameError）

> **单号**：DS-DE-283　**索引**：#580　**派单回合**：PM-1082　**承接**：数据工程
> **台账回合**：DE-293（取号自证见 §八）　**执行时点**：2026-12-06 18:15~18:24（主链窗 19:30~21:30 外）
> **结论分档**：**PASS**（§三-A 四项全过 / §三-B R1~R3 全守；一处抽查正常检出披露见 §五.1）

---

## §一 交付摘要

| 项 | 修复前 | 修复后 |
|---|---|---|
| `scripts/dsde122_monthly_spotcheck.py:348` | `_proc_lock.startup_guard(...)` **NameError**（`_proc_lock` 未定义） | **正常执行**（import 已补） |
| 手动复跑 | 崩溃（NameError） | **exit=0**（SKIP_DONE_MONTH 证明已过 L348） |
| 全量实跑（旁路月度标记+--ignore-trading-day） | — | **exit=0**，`RUN COMPARED=11 AUDIT=1 NOT_RUN=0 SKIP_NO_NEW=0` |
| systemd 单元 | auto-restart 循环，NRestarts=49，`status=1/FAILURE`，`Result=exit-code`（12-06 06:10 起持续失败） | `sudo systemctl restart` → **status=0/SUCCESS，Result=success**（journal「Deactivated successfully / Finished」） |

**根因**：L348 使用 `_proc_lock.startup_guard("dsde122_spotcheck")`，但脚本 import 区（L64-65）只 `import _disk_guard`，**缺 `import _proc_lock`**（模块 `scripts/_proc_lock.py` 在位、导出 `startup_guard`）。

**修复**：L65 后补 `import _proc_lock  # noqa: E402`。**git diff = 1 行（+1）**，业务逻辑/口径/锁语义零改动。

---

## §二 改动（仅一行）

```diff
 sys.path.insert(0, str(ROOT / "scripts"))
 import _disk_guard  # noqa: E402
+import _proc_lock  # noqa: E402  # DS-DE-283：L348 曾用 _proc_lock 但缺 import → NameError
```

`git diff scripts/dsde122_monthly_spotcheck.py` = **1 文件 1 行**（+1，R3 PASS）。`_proc_lock.py` 只读核对（导出 `acquire/is_locked/startup_guard`，与 L348 调用签名匹配），未改。

---

## §三 验收门槛 §三-A（四项全过，每项附真实命令 + 实际输出）

### ① git diff 仅新增 import 行 ✅

```
$ git diff scripts/dsde122_monthly_spotcheck.py
 scripts/dsde122_monthly_spotcheck.py | 1 +
 1 file changed, 1 insertion(+)
+import _proc_lock  # noqa: E402  # DS-DE-283：L348 曾用 _proc_lock 但缺 import → NameError
```

### ② 手动运行 exit=0（全量通过）✅

**复跑 1（按派单字面，月度标记在位）**：
```
$ python scripts/dsde122_monthly_spotcheck.py
SKIP_DONE_MONTH 本月 2026-12 已跑（标记 .../last_run_month.txt），exit 0（DS-DE-250 R-1）
EXIT_CODE=0
```
→ 脚本**越过 L348**（`_proc_lock.startup_guard` 不再 NameError），进入月度去重，exit 0。

**复跑 2（全量实跑，旁路月度标记 + --ignore-trading-day 验收用）**：
```
$ python scripts/dsde122_monthly_spotcheck.py --ignore-trading-day
RUN 落 run_20261206_181905.json  COMPARED=11 AUDIT=1 NOT_RUN=0 SKIP_NO_NEW=0
MARK 月度标记 2026-12 → .../last_run_month.txt (errors=0)
AUDIT 落 audit_20261206_181905.json（1 项，人工按留痕处理）
EXIT_CODE=0
```
→ **全路径通过**（交易所官方源拉取 + 选样 12 票 + 比对），`COMPARED=11/AUDIT=1/NOT_RUN=0`，无 NameError/无异常，exit 0。`compliance`：`mode_ro_only=True`、`single_source`、`no_fabrication`（R1/SL-214 R5 合规）。

> 说明：首次按派单字面运行命中 `SKIP_DONE_MONTH`（本月 2026-12 已于 12-02 17:40 跑过，标记在位），**未真正执行抽查路径**；故按验收语义旁路月度标记 + `--ignore-trading-day`（非交易日 12-06 周六，验收用）强制全量实跑，证明完整路径 exit=0。全程只读生产库（mode=ro）、只写 `data/dsde122/` 留痕，未写生产库。

### ③ systemctl 重启验证：单元健康、无 failure ✅

```
$ echo '<sudo密码>' | sudo -S systemctl restart fusiontrader-dsde122-monthly.service
（18:23:32）
$ systemctl status fusiontrader-dsde122-monthly.service
   Active: inactive (dead) since 18:23:32   ← oneshot 一次性执行后退出，正常完成态
   Process: 188239 ... (code=exited, status=0/SUCCESS)   ← 改前 status=1/FAILURE
$ systemctl show ... -p Result -p ActiveState
   Result=success   ← 改前 Result=exit-code
$ journalctl -u ... | tail
   Deactivated successfully / Finished（18:23:32）   ← 改前 17:40/18:10「Failed with result exit-code」
```

**修复前**（journal 实据）：12-06 06:10 起持续失败，NRestarts=49，`Restart=on-failure RestartUSec=30min StartLimitBurst=3/10s`（撞 3 次/10s 上限后循环停摆，下次定时触发 12-07 17:40）。

**修复后**：重启成功，进程 **status=0/SUCCESS**、**Result=success**、journal「Deactivated successfully / Finished」——单元正常执行，**无 failure**（R2 PASS）。单元为 `Type=oneshot`（跑完即 inactive/dead），`inactive (dead)+Result=success` = 正常完成态，非失败。

### ④ 取证 `data/dsde283/` 全非零 + 三必答 ✅

`git_diff.txt` 759 B / `manual_run.log` 145 B / `full_run.log` 75 B / `full_run_forced.log` 258 B / `systemd_restart.txt` 515 B / `last_run_month.txt.bak` 7 B。三必答见 §四。

---

## §四 反例门槛 §三-B（三项全守）

| # | 约束 | 实测 |
|---|---|---|
| R1 | 修复后手动运行仍 NameError/其他报错 → FAIL | 手动复跑 exit=0 + 全量实跑 exit=0，无 NameError/无异常 ✓ |
| R2 | 单元重启后仍持续失败 → FAIL | restart 后 `status=0/SUCCESS`、`Result=success`、journal「Finished」，无 failure ✓ |
| R3 | 顺手改抽查业务逻辑/口径 → FAIL | git diff **仅 1 行**（import）；业务逻辑/口径/锁语义零改动；`_proc_lock.py` 未改 ✓ |

---

## §五 三必答

**① 改了什么**
`scripts/dsde122_monthly_spotcheck.py` import 区补 **1 行** `import _proc_lock  # noqa: E402`（L65 后）。业务逻辑、抽查口径、锁层语义、其他脚本零改动。取证 `data/dsde283/`。

**② 为什么这么改**
L348 调用 `_proc_lock.startup_guard("dsde122_spotcheck")` 但脚本缺 import（`_disk_guard` 已导入，`_proc_lock` 漏了）→ **NameError**，致定时任务 dsde122-monthly 自 12-06 06:10 起持续失败（重启计数 49）。`scripts/_proc_lock.py` 模块在位（DE-275 锁层公共模块，导出 `startup_guard` 与调用签名匹配）——纯机械性缺 import。补 import 恢复锁层守卫（锁语义未绕过：仍先拿锁、被占则 exit 0 跳过）。

**③ 如何验证**
双验证（派单 §二 硬化）：(a) **手动复跑**——按派单字面 exit=0（SKIP_DONE_MONTH 证明已过 L348）；再旁路月度标记 + `--ignore-trading-day` 强制**全量实跑** exit=0（`COMPARED=11/AUDIT=1/NOT_RUN=0`，交易所官方源 + 选样 12 票 + 比对全路径通过，mode_ro_only/单一源/禁造数合规）；(b) **systemd 重启**——`sudo systemctl restart` 后 `status=0/SUCCESS`、`Result=success`、journal「Deactivated successfully / Finished」（改前 `status=1/FAILURE`、`Result=exit-code`），单元健康无 failure。git diff 仅 1 行（R3）。

---

## §六 遗留与说明（如实登记）

1. **抽查检出 AUDIT=1（正常留痕，非修复失败）**：全量实跑检出 `sh.688513` 差异（`local=176,532,256` vs `exchange=176,274,800`，`rel=0.00146>0.1%` 阈值，local_as_of=2026-09-03，data_date=2026-12-04），落 `data/dsde122/audit_20261206_181905.json`。属月度抽查**正常检出**（其职责即发现本地与交易所流通股本差异），按留痕转人工复核（SL-214 R4 / DS-AR-065 §七.4），本作业不自动改库内值、不裁决。**建议 PM 登记该差异项另行核查**（非本单范围）。
2. **月度标记恢复**：全量实跑以 `--ignore-trading-day` 强制，旁路了月度标记（临时移除 + 备份 `data/dsde283/last_run_month.txt.bak`），跑完由脚本重设 `2026-12`（== 原值 12-02 设置），状态复原。
3. **sudo 密码使用**：systemd 重启需 root，经用户提供 sudo 密码（仅用于本次 `systemctl restart`，经 stdin 传递、未落盘、未写入任何文件）。**建议用户知悉该密码曾用于本会话命令（若安全顾虑可轮换）**。
4. **单元为系统级**（`/etc/systemd/system/`），非 user 级；oneshot 一次性服务，跑完 `inactive (dead)` 为正常态。派单 §三-A③「单元 active」措辞据此理解为「健康非失败态」（`Result=success`），如实披露。
5. **零副作用**：未写生产库（手动/全量实跑均 mode=ro 只读，仅写 `data/dsde122/` 留痕）；未碰分钟库；未改其他脚本。

---

## §七 越权边界声明

- 白名单内：`scripts/dsde122_monthly_spotcheck.py`（仅 import 1 行）、`scripts/_proc_lock.py`（只读核对）、`data/dsde283/`。
- 禁碰项全部遵守：**未改业务逻辑/口径**（git diff 1 行）；未绕过锁机制（锁语义原样）；未动其他脚本；未写生产库；未碰分钟库；未 `git add`/未自行提交。
- **未自行 git 提交**（等 PM 结案，R11 预取 **DS-QA-227**）。

---

## §八 台账取号自证（DE-293，落盘前 grep）

```
$ grep -nE '^## 回合 DE-[0-9]+' 虚拟团队/05-台账.md | tail -3
95120:## 回合 DE-289 · 2026-12-06 · DS-DE-279 交付（stock_gdhq_change 源表回补：+32 行，MAX=12-04）
95239:## 回合 DE-291 · 2026-12-06 · DS-DE-281 交付（监控 min_bar 指向修正：归档库→实时库）
95253:## 回合 DE-292 · 2026-12-06 · DS-DE-282 交付（sh.92→bj.92 北交所码前缀修正：4 表 4,873 行）
```

- DE 段最新回合 = **DE-292**（L95253）→ 本单顺延 **DE-293**。
- 落盘前复核 `grep -c '^## 回合 DE-293' 虚拟团队/05-台账.md` = 0（尚未落盘，只增不复用）。

---

*数据工程 · DS-DE-283 · 2026-12-06 · dsde122 _proc_lock NameError 修复（补 import 1 行，手动复跑 exit=0 + systemd 重启 status=0/SUCCESS，PASS）*
