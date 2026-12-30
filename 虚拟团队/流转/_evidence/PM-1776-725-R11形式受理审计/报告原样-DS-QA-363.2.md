# 复核报告：DS-QA-363 · R11 独立复核 DS-DEV-725 SYS-9 模型健康熔断 · 测试质量（attempt 2）

> 结论：**PASS_WITH_CAVEAT**（C1–C9 全 PASS；1 项测试副作用观察不阻塞）
> 被复核单：DS-DEV-725（#740）｜交付 `_queue/outbox/DS-DEV-725.4/`（attempt 4，seal 2026-12-30T16:36:06+08:00）
> 施工 worktree `.worktrees/DS-DEV-725` @ `bfa37576`（R7 整改重交，基线 `bfa37576`）
> 复核人：测试质量（R11 独立复核，只读）｜日期 2026-12-30
> 证据：`_queue/outbox/DS-QA-363.2/E1~E7-*.log`（E1 指纹、E2 默认关沙箱、E3 C3/C4/C5/C6/C9 沙箱、E4 SYS-9 测试件、E5 全量回归、E6 越权、E7 测试副作用）

## 0. 结论

| 判据 | 结论 |
|---|---|
| C1 四件齐 + 取件指纹 | PASS（4/4 与派单 §一 一致） |
| C2 默认关闭零行为改动 | PASS（`enabled=false`、`would_poll` 两票照投、无 `_state/` 落盘） |
| C3 死亡判定与熔断（含 R7） | PASS（签名优先于认领；2 次死亡 → open + alarm） |
| C4 半开探活 | PASS（600s 后 half_open；认领 recover 复位；探活死亡重臂 open） |
| C5 手动复位 | PASS |
| C6 签名词表可配置 | PASS（yaml 新签名不改码即命中；env 开关有效） |
| C7 全量回归 | PASS（SYS-9 件 29 passed；全量 706 passed / 5 failed 均为 zcode 宿主环境既有失败） |
| C8 零越权 | PASS（仅 2 文件改动；无库写、无 data/ 触碰） |
| C9 告警格式兼容 | PASS（`at`/`task`/`reasons`/`role` 齐全） |
| 总体 | **PASS_WITH_CAVEAT**（测试件会向 tracked `orchestrator/v1/state/alarm.jsonl` 追加 4 行，已恢复） |

## 1. C1 取件指纹（E1）

| 文件 | size | mtime | MD5 |
|---|---|---|---|
| `.worktrees/DS-DEV-725/scripts/model_health.py` | 18179 | 2026-12-30 16:35:35 | `194b697a392608950cc4cd50da93aad1` |
| `.worktrees/DS-DEV-725/config/model_health.yaml` | 1126 | 2026-12-30 14:58:32 | `0a78a61db6354a31808e9bf51607e29b` |
| `.worktrees/DS-DEV-725/scripts/queue_monitor.py` | 56915 | 2026-12-30 14:58:32 | `0c19978a8b68a493622931f422b9968c` |
| `.worktrees/DS-DEV-725/orchestrator/v1/tests/test_sys9_model_health.py` | 17033 | 2026-12-30 16:35:35 | `42e43d6f7f1ee6ec054baa9a3eb8739b` |
| `_queue/outbox/DS-DEV-725.4/交付-…-开发.md` | 9942 | 2026-12-30 16:35:54 | `d9926d7ca3886f2862cf149da93da6cc` |
| `_queue/outbox/DS-DEV-725.4/DONE_DS-DEV-725.md` | 255 | 2026-12-30 16:36:06 | `d7f7af1ef6427b28553c746dc318c71c` |
| `粗评-DS-DEV-725-SYS9模型健康熔断-PM.md` | 2716 | 2026-12-30 17:05:03 | `1ec5a2c98ca6be9becc7e53001e9f65b` |

与派单 §一 表逐行一致；E1 实算见证据。

## 2. C2 默认关闭零行为改动（E2）

- 沙箱 `_queue`（`inbox/DS-DEV-999.md` + `inbox/DS-QA-999.md`，`spawn=True, dry_run=True`）跑 `run_round`：
  - `would_poll = [{'role':'de','inbox_count':1},{'role':'qa','inbox_count':1}]`（两票照投）；
  - `model_health = {"enabled": false, "deaths": [], "circuit_skipped": []}`；
  - `_state/` 不存在（零落盘）。
- `DEFAULTS["enabled"] is False`；yaml `enabled: false`。

## 3. C3 死亡判定与熔断（含 R7 整改，E3）

R7 重点（本轮整改对象）独立沙箱验证：

| 场景 | 结果 |
|---|---|
| 签名命中 + `claimed > ts`（已认领） | PASS：仍判 death，不出现 recover；marker 清除 |
| 无签名 + 已认领 | PASS：判 recover，deaths=0（不误杀） |
| 无签名 + 未认领超窗 | PASS：判 death，signature=`no_claim_within_window` |
| 同一次投递两次 sweep | PASS：只计 1 次（第二次无事件） |
| 连续 2 次签名死亡 | PASS：`state=open`，alarm.jsonl 落盘 |

## 4. C4 半开探活（E3）

- 2 次死亡后 `trip_status=open`；+600s 后 `half_open`；
- 半开窗口内认领 → `recover`，`deaths=0`（复位）；
- 半开窗口内再次签名死亡 → `deaths=3`、`state=open`（重新计时，符合「探活死亡重臂」）。

## 5. C5 手动复位（E3）

`reset(q,"de",now=t0)` 后 `trip_status=closed`，即时生效。

## 6. C6 签名词表可配置（E3）

- 临时 yaml 新增 `quota exceeded`，`match_signature("Error: Quota Exceeded") == "quota exceeded"`，未改代码；
- 大小写不敏感（`HTTP 400` 命中）；正常日志（`all tests passed, 29 passed`）不命中；
- `FT_MODEL_HEALTH=on/off` 强制开关有效。

## 7. C7 全量回归（E4/E5）

- SYS-9 测试件：**29 passed in 2.27s**（E4）。
- 全量：`PYTHONPATH=scripts:orchestrator/v1:. pytest orchestrator/v1/tests -q` → **706 passed / 5 failed / 2 skipped / 97 subtests**（E5）。
- 5 项失败全部在 `test_zcode_adapters.py::TestZcodeApp`（`常驻宿主不可用（FT_ZCODE_MODE=host）`），已在主仓基线 `515862fc` 同法复现同 5 项（环境性既有失败，与本单 2 文件改动无关）。派单 §一 记「711 passed」为无该宿主环境变量的口径差异，非回归。

## 8. C8 零越权（E6）

- `git diff --name-status bfa37576`：仅 `M scripts/model_health.py`、`M orchestrator/v1/tests/test_sys9_model_health.py` 2 文件；`queue_monitor.py` 与 `config/model_health.yaml` 未改（接线沿用基线既有代码）。
- `scripts/model_health.py` 写操作仅限 `_state/`、poll 标记与 alarm 追加，无 `INSERT/UPDATE/DELETE`，无 `data/` 触碰。

## 9. C9 告警格式兼容（E3）

`append_alarm` 写入行含 `at`/`task`/`kind`/`role`/`signature`/`deaths`/`reasons`，既有 `at/task/reasons` 兼容。

## 10. 观察项（不阻塞，E7）

`test_cli_record_death_and_reset`（test 文件 L248）通过 CLI 调 `record-death` 两次，未隔离 `ALARM_PATH`，运行测试会向 tracked 文件 `orchestrator/v1/state/alarm.jsonl` 追加 4 行 `model_circuit_trip`。复核方已 `git checkout --` 恢复该文件，worktree 回到 2 文件改动。建议后续给该测试加 `monkeypatch.setattr(mh, "ALARM_PATH", tmp_path/"alarm.jsonl")` 或 CLI `--alarm-path`。

## 11. 三必答声明

- **数据口径声明**：本轮只读复核，未写任何生产库 / `data/`；沙箱均在 `/tmp` 临时目录（已删），未改任何数据。
- **指标来源声明**：所有数字（29 passed、706 passed/5 failed、指纹 size/mtime/MD5）均由复核方在 worktree `.worktrees/DS-DEV-725` 独立实算/实跑取得，见 E1–E7；不采信开发/PM 自述。
- **未成交·未执行记录声明**：本轮为只读 R11 复核，无下单、无成交、无执行交易动作；未修改被复核交付件、未 commit、未 push。

## Evidence Matrix

| E 项 | 命令 | 输出摘要 | 产物路径 | mtime | size | MD5 |
|---|---|---|---|---|---|---|
| 解释器 | `.venv/bin/python -V` | 3.14.10 | （无产物） | 0 | 0 | 00000000000000000000000000000000 |
| E1 | `stat -c '%s %y' + md5sum` 7 文件 | 4 件+3 文档指纹与派单一致 | `_queue/outbox/DS-QA-363.2/E1-C1-指纹实算.log` | 1798621947 | 869 | aecda56793bb67b58e0766ad02d7144e |
| E2 | 沙箱 `run_round(spawn=True, dry_run=True)` 两票 | enabled=false，would_poll 两角色，无 `_state/` | `_queue/outbox/DS-QA-363.2/E2-C2-默认关沙箱.log` | 1798621952 | 246 | f1c811012b121ac383e36214d621132d |
| E3 | 沙箱 verify 脚本（R7/C3/C4/C5/C6/C9） | 全项 true；open→half_open→recover/rearm | `_queue/outbox/DS-QA-363.2/E3-C3C4C5C6C9-沙箱验证.log` | 1798621952 | 806 | 099fdcfacc10855c88058558585aad69 |
| E4 | `pytest orchestrator/v1/tests/test_sys9_model_health.py -q` | 29 passed in 2.27s | `_queue/outbox/DS-QA-363.2/E4-C7-pytest-sys9.log` | 1798621955 | 152 | 35408913f2807b700c592d5f2060b186 |
| E5 | `PYTHONPATH=scripts:orchestrator/v1:. pytest orchestrator/v1/tests -q` | 706 passed / 5 failed（zcode 宿主环境既有）/ 2 skipped | `_queue/outbox/DS-QA-363.2/E5-C7-pytest-full.log` | 1798622040 | 5566 | 80428da1fefbf5b7978a795f19e1f973 |
| E6 | `git diff --name-status bfa37576` + grep 写操作 | 仅 2 文件改动；无库写 | `_queue/outbox/DS-QA-363.2/E6-C8-越权检查.log` | 1798622071 | 607 | 723c73561f8be6e3bf8a1461c17f9cab |
| E7 | 复跑 pytest 后 `git diff alarm.jsonl` | 测试追加 4 行，已恢复 | `_queue/outbox/DS-QA-363.2/E7-测试副作用发现.log` | 1798622071 | 609 | dfc6fc963219c04c9dfe777fc1a0fc45 |

## 12. 遗留与建议

1. 测试隔离（非阻塞）：`test_cli_record_death_and_reset` 应隔离 `ALARM_PATH`，避免污染 tracked 告警日志。
2. 全量回归口径差异（非阻塞）：`test_zcode_adapters` 5 项依赖宿主环境，基线已失败，不属本单回归。
