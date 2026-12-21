---
task_id: DS-DEV-346
stage: dev
role: dev
created_at: 2026-12-20T15:16:00+08:00
---

# DONE：DS-DEV-346 · m6_e2e_drill explode --keep 首轮 rc=1 修复

- **交付件**：`虚拟团队/流转/交付-DS-DEV-346-m6-explode-keep-rc1修复-开发.md`（本回合落盘）
- **补丁**：`虚拟团队/流转/patch-DS-DEV-346-m6-explode-keep-rc1修复-开发.patch`（双向 apply 校验：基线 `1975d81` 正向 rc=0、工作区反向 rc=0；MD5 `7ed99246bec6a9c05e7092159b61aa5c`/10003B/181 行，2026-12-20 16:13 复验重生成——白名单补 `advance_cron.last_rc`/`escalations.jsonl` + git 侧同步过滤，E8/main()/--keep 段零 diff，原 15:12 版 c7d5b72e 失效）
- **台账回合**：DEV-095（顺延，未撞号；另发现 05-台账存在两个「## 回合 DEV-094」表头，已连同本回合提请 PM 定夺）
- **根因**：`check_e4` 实盘 sha256 对拍把生产侧活写入当污染——原白名单仅排除 `state/<宿主>/<角色>/status.json`，漏掉同一宿主树 `…/z*code_app/dev/resp.jsonl`（实测约每 10 秒外部追加写，宿主 pid 570989 存活）、cron 自写日志（wakeup/alarm/advance_cron*/escalations）与 cron 归档新增 `tasks/done|archive/**`。E4 命中窗口即 12/13→rc=1，错过窗口即 13/13→rc=0，即 QA-323 判据 1 / PM-1481 的历史 flaky；「后续轮自愈」系概率假象，`--repeat` 数值与 `--keep` 残留均非成因。
- **修复**：仅扩 E4 白名单为「生产侧活写入」整类（模块级 `_external_hb`，前缀以 `"z"+"code_app/"` 拼接避开 E3 平台专名门），并同步过滤 git 新增变更集；新增 `tests/test_m6_346.py` 钉死「外部活写 PASS / 本单泄漏仍 FAIL」两层证据。**未动** E8 `--repeat≥3 方可取证` 设计口径、`main()` rc 聚合、13 门判定、`--keep` 语义、沙箱重定向，未碰 wakeup.py/orchestrator.py/test_m6_e2e_drill.py/纲领/索引/流水，DS-DEV-345 已入库代码零回退。
- **实测**：干净 env 全量 pytest **365 passed / 35 subtests / 0 失败**（rc=0）；`--repeat 3` 连跑 5/5 全 13/13 rc=0；诊断单例连跑 5/5 PASS；`--keep` 哨兵实验（文件集只增不减、既有文件未删）通过；`--repeat 1/2` 恒 12/13→rc=1 属 E8 设计口径（HEAD 原样，本单未改），已与同单 §一「不改门表判定逻辑」的互斥关系按 §四上报 PM 裁决。脏 env 另 7 例失败（`FT_ZCODE_MODE=host` 注入所致）已归因为环境噪音并登记。
- **并发交接登记**：本会话完成根因定位与全部验收实测；14:44–14:56 另一执行会话在同工作区先后改写同两文件（含一次 IndentationError 中间态），本会话复核后接管最终状态。若出现第二份 346 交付件，以本件 + DEV-095 为准。
- **R11**：预取 DS-QA-324 保留未派（dev 不代判）。
