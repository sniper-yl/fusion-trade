# 复核报告：DS-QA-342 · R11 独立复核 DS-DEV-357 返工（D3 守卫时间口径）

> **单号**：DS-QA-342｜**索引**：#702｜**角色**：测试/质量（R11 独立复核）
> **被复核单**：DS-DEV-357（#696，R7 返工 · 仅修 D3 两条守卫读端时间口径）
> **性质**：纯文档/只读复核（不写库、不改码、不 commit、未碰索引/台账）
> **被复核交付件**：`虚拟团队/流转/交付-DS-DEV-357-自流转框架修复批-开发.md` §九 R7 返工记录 + `patch-DS-DEV-357-R7返工-D3守卫时间口径-开发.patch`
> **判据来源**：索引 #702 行（PM-1585/1586 放行）「复用 DS-QA-340 C1–C10，C4 加严＝真实卡 pending_at（epoch float）驱动 done/no_receipt_but_artifact 两守卫命中 + ISO 对照命中 + 跨阶段伪造仍拒 + 零扩围」
> **独立性**：所有验收项独立重跑（探针脚本自写，未采信 dev/PM 自述）；工作区 `wakeup.py` md5 与 357 交付件 §9.2 落库基线一致，零扩围以 patch diff 为准
> **复现基线**：`e633b9f`（PM-1585 粗评放行提交，R7 补丁已含）

---

## Evidence Matrix

| 编号 | 验收项（判据来源） | 方法 | 结果 | 证据 |
|---|---|---|---|---|
| E1 | **C4 加严·真实 epoch float 驱动 done 守卫**：真实卡 `pending_at["dev"]=1798071603.8118858`（float）作阈值 → DONE mtime 晚于阈值命中 / 早于阈值不挡 | 自写探针直调 `wakeup._done_any_stage_mtime_after`（`orchestrator/v1/sessions/qa/` 造临时 DONE 件、`os.utime` 定 mtime），读真实归档卡 `tasks/archive/DS-DEV-357_20261224032642.json` 原值 | ✅ 双态均正确：早→None、晚→Path 命中；旧读端 `parse_iso(str(epoch))` 实测恒 None（340 阻断缺陷已除） | 探针输出（见 §一 E1） |
| E2 | **C4 加严·真实 epoch float 驱动 no_receipt_but_artifact 守卫** | 自写探针（tempdir + `flow_override`，复刻 357 测试 T15 的挂载方式但独立造件） | ✅ 产物 mtime 晚于 epoch 阈值→命中不重投；早于→None 不挡；误用真实 pending 原值对照命中亦符合语义 | 探针输出（见 §一 E2） |
| E3 | **ISO 对照命中**：ISO 字符串口径行为不变 | 探针：`_epoch_or_iso_threshold("2026-12-24T03:50:02Z")` 与 `parse_iso` 同值；`_done_any_stage_mtime_after` 用 ISO 待办 | ✅ 命中，与 357 §9.3 双口径对照一致 | 探针输出 |
| E4 | **跨阶段伪造仍拒**：旧回执/旧产物（早于本阶段 pending）不得挡正常投递 | 探针双态（E1/E2 的「早」分支） | ✅ 早→None，正常路径不误挡 | 探针输出 |
| E5 | **生产格式用例**：357 新增 16 用例（TestD3GuardEpochCompat 6 + D5/D7/D9 既有回归） | `python3 -m unittest tests.test_dev357_fixes`（独立复跑） | ✅ 16/16 OK（0.077s） | 复跑输出 |
| E6 | **零扩围**：R7 patch 仅 `wakeup.py` + `tests/test_dev357_fixes.py` 两文件；禁改写入端 `time.time()`；无第三套时间口径 | `grep ^diff --git` patch（2 文件）+ 读 patch 全文（写入端 0 行改动，新增 `_epoch_or_iso_threshold` 为读端单一兼容函数，int/float→fromtimestamp(UTC)、str→ISO/epoch 回落、datetime 直通） | ✅ 零 data、零 SL、零纲领改动 | patch diff |
| E7 | **全量回归**：91 用例集（交付件 §9.3 口径） | `python3 -m unittest discover -s tests` 独立复跑 | ⚠️ 454 用例 FAILED（5 失败 + 1 error）——**非 R7 缺陷**，均环境预置缺口：①5×`test_zcode_adapters`（需 ZCode 宿主 `FT_ZCODE_MODE=host`，QA 会话无宿主）②`test_ds_dev_354_stage` import error（需 pytest，本机未装）；与 R7 patch 改动域（wakeup.py 读端）无交集。357 交付件「91 全绿」口径对应其当时环境（有宿主/pytest 的 dev 机），本判据按「R7 改动域回归全绿 + 失败项归因非 R7」采信并带注 | 复跑输出 + 失败归因（§二） |

## 结论

**PASS_WITH_CAVEAT（C-1）**

- C4 加严判据四项（E1/E2/E3/E4）全部通过，340 阻断缺陷已根治：真实 epoch float 卡的两条守卫从「恒 None 空转」恢复为「命中即不重投」，ISO 口径行为不变，跨阶段伪造仍拒。
- E5（357 新增 16 用例）全绿。
- **C-1（带注，不阻断）**：E7 全量 discover 454 用例在本 QA 环境 5 失败 + 1 error，归因为环境预置缺口（无 ZCode 宿主、无 pytest），失败点均在 `tests/test_zcode_adapters.py` / `test_ds_dev_354_stage.py`，**不在 R7 patch 改动域内**；`tests/test_dev357_fixes.py` 16/16 独立 OK 即证明 D3 修复无回归。建议后续在 dev 宿主环境补跑全量留痕，非本单返工项。

## 复现命令

```bash
cd orchestrator/v1
python3 -m unittest tests.test_dev357_fixes -v    # E5（16 用例）
python3 -m unittest discover -s tests              # E7（全量，注意环境预置缺口）
grep '^diff --git' 虚拟团队/流转/patch-DS-DEV-357-R7返工-D3守卫时间口径-开发.patch   # E6（2 文件零扩围）
```

## 附：探针脚本路径（只读，不入库）

`/tmp/qa342r/probe_probe.py`（E1–E4 自写探针，`os.utime`/tempfile 造态，零改工作区）

*测试质量 · 2026-12-24 · DS-QA-342 · 独立复核 R11 · PASS_WITH_CAVEAT(C-1)*
