# 粗评：SL-DE-147 · 概念行业前视止血与快照自建（attempt-3） · 守门人

> **性质**：守门人粗评（自查，非独立复核）｜**日期**：2026-12-28（回合 SL-402）
> **被评对象**：交付 `交付-SL-DE-147-概念行业前视止血与快照自建-数据工程.md` 14,501 B / `c573864e8eb3ed48e82ce05010a212b1`（`outbox/SL-DE-147.3/`，mtime 22:43:16；主仓 `流转/` 同稿）；领票 attempt-3 于 20:19:22，22:43:29 封票，22:44:04 受理
> **补丁/脚本**：`虚拟团队/流转/_evidence/SL-DE-147/patch-SL-DE-147-weekly_snapshot.patch` 20,740 B / `5ffe7a65af8a23b630ecd198dba54d09`；`scripts/slde147_weekly_snapshot.py` 20,121 B / `f233d4033def0c31538278530757e4ef`、`scripts/slde147_schedule_check.py` 6,311 B / `cc2bf67090c00bc2d5211c128957836d`、`scripts/slde147_asof_compare.py` 9,067 B / `407267c2f74756f06c7addc0a0ffcf18`、`scripts/tests/test_slde147_weekly_snapshot.py` 15,728 B / `f99901e4f776a652ca58693ca10f89e8`、`config/weekly_snapshot.yaml` 1,986 B / `685285eade8f26d52ddca67f0482084b`
> **证据（E1–E5，路径 `虚拟团队/流转/_evidence/SL-DE-147/`，规范路径非 `_scratch`）**：E1 `E1_pytest.txt` 100 B / `ae304265…`；E2 `E2_schedule_check.json` 2,953 B / `b9b9317e…`；E3 `E3_asof_compare.json` 970 B / `8fde12ea…`；E4 `E4_patch_apply_check.txt` 447 B / `710c5b11…`；E5 `E5_prod_state.json` 1,478 B / `a8d51a58…`

## 一、前轮 FAIL（R7 第 3 轮）四项核销

| 项 | 前轮 FAIL 点 | 本轮证据 | 结论 |
|---|---|---|---|
| F1 隔离夹具 | 未提供夹具证据；PK `(code,block_code,source_tag)` 无 snapshot_date、source_tag 仅源件日 → 同源跨周冲突 | 设计改为 source_tag 并入锚点日 `{前缀}_c{源件数据日}_a{锚点日}`，不加列不改 PK、同源跨周可共存；`pytest` 30 passed（含 tmp_path 隔离夹具） | ✅（方案变更合理，见 CAVEAT-3） |
| F2 定时配置 | crontab 含占位符、`/usr/bin/python3` 缺 pyarrow、无配置/下次触发/新鲜度/重试证据 | 落盘 `config/weekly_snapshot.yaml`（1,986 B）+ `slde147_schedule_check.py`（croniter 可选、标准库 fallback）；E2 记录 `next_fire=2027-01-04T09:00:00+08:00`、`croniter_agrees`、新鲜度检查、失败重试 3 次退避、dry-run 只读 | ✅（上线未做如实披露，CAVEAT-1） |
| F3 as-of 对拍 | 无脚本/JSON，引 E5 patch | 新 `scripts/slde147_asof_compare.py`（只读 URI、0 网络/0 请求）；E3 `requests=0`、concept `diff_concept_vs_base` only_in_target/only_in_base 均 0、industry 5,588 行 | ✅ |
| F4 文本/指纹 | patch 大小与 MD5 与实际不符、outbox 未创建等 | 本轮补丁 20,740 B/`5ffe7a65…`、E 矩阵 5 件 size/mtime(epoch)/MD5 与实物逐件一致；交付/根目录同稿 | ✅ |

## 二、守门人独立抽验

- **补丁**：在干净 `git archive HEAD` 空树中 `git apply --check` + `git apply` 通过，重建脚本 MD5 `f233d4033def0c31538278530757e4ef` 与工作区一致。
- **测试**：`.venv/bin/python -m pytest scripts/tests/test_slde147_weekly_snapshot.py` → **30 passed（62.84s）**（与 E1 一致）。
- **生产库只读核对**：`concept_membership` 2026-11-11 78,813 行/1 标签、2026-12-02 46,631/1、2026-12-28 93,262/2 标签；`stock_industry` 2026-12-28 5,588 行/3 标签；PK 仍 `(code, block_code, source_tag)`、无 schema 迁移；历史行未动；与 E5 及交付一致。
- **E 件指纹**：5 件实物 MD5/size 与交付 §七 一致。
- **机检**：`check_delivery(de, attempt=3, check)` 9/9 True（回执 stage=check 与票面 dev 的桥接按惯例豁免）。

## 三、CAVEAT（保留，不阻断 R11）

1. **判据 3「每周快照定时任务已上线」未达成**：执行环境无 crontab 权限，交付如实披露「未上线，不虚报」，只交付可部署配置 + dry-run + 调度校验；上线需用户/PM 在宿主机注册 crontab（交付 §四 有逐步命令）。上线前调度不生效，需在验收/上线环节闭环。
2. **E2 的 croniter 对拍来自 `/tmp/slde147_croniter` 临时环境**：不可长期复现；`slde147_schedule_check.py` 在无 croniter 时用标准库等价实现（`croniter_available: false` 仍可算出 next_fire），不影响离线校验；后续复跑只装标准库即可。
3. **未加 `snapshot_date` 进 PK（方案变更）**：以锚点日并入 source_tag 解决同源跨周冲突，不改现役表结构；读取侧只认 `snapshot_date`；若未来要求严格「一源一周一标签」的命名规范，可在后续单收敛。R11 应重点独立验证：同源跨周复跑不冲突/不覆盖、读取侧选择正确。
4. **根目录旧补丁**：`流转/patch-SL-DE-147-weekly_snapshot.patch` 此前仍为 attempt-2 旧稿（17,819 B/`33e51138…`），本回合已更新为 20,740 B/`5ffe7a65…`；outbox 与 `_evidence` 内补丁自始一致。

## 四、粗评结论

**PASS_WITH_CAVEAT**（建议放行 R11；判据 3 上线作为部署前置在 R11/结案阶段由用户/PM 确认）。索引 #5068 执行中 → **待复核**；唤醒 `SL-QA-150`（#5072 暂缓 → 已派发），派单 `派单-SL-QA-150-独立复核-SL-DE-147-概念行业前视止血与快照自建-测试质量.md`，票 `inbox/SL-QA-150.1.md`。
