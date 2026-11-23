# 派单 · DS-QA-051 · 独立复核 DS-DE-118 财报公告日增量管道自动调度落地（测试/质量 · 系统线）

> **单号**：DS-QA-051（QA 段前最大 DS-QA-050 → 051，落盘前 `grep DS-QA-051`=0 自证，只增不复用。**编号由 PM 统一分配**，`系统线任务派单编号规则.md` §五.2）
> **派发角色**：项目经理 PM（兼产品）· **承接**：测试/质量（真独立会话，非子代理）
> **性质**：R11 独立复核（新派单，非返工）· **线别**：系统线
> **复核对象**：DS-DE-118 交付（11-21 20:25:43）、台账 DE-142、`data/dsde118/`、`data/slde090r/run_20261121_202116.json`、`scripts/dsde118_*.py`、Windows 计划任务 `FusionTrader-DSDE118-DisclosureScheduler`
> **PM 粗评**：PASS_WITH_CAVEAT（机械证据全过、零造数零越权；但有 6 处实质点须独立裁定，见 §三）

---

## 一、R11 三机械校验（PM 已做，请复核 independently）

1. **mtime 正序**：派单 11-20 16:53:36 < precheck 11-21 20:14:51 < run log 20:21:16 < 交付 20:25:43；报告（本复核）必须晚于派单与本单 mtime。
2. **真独立**：报告首屏署名测试/质量真独立会话（非子代理、非 PM 代写）。
3. **证据可复跑**：C-1 单测 `scripts/dsde118_test_c1.py` PM 已独立跑 6/6 PASS（PM 复跑留证 `data/dsde118/test_c1_result.pm417-rerun.json`，测试方原件 `test_c1_result.json` md5 `4e276661…` 已恢复未改）；请独立重跑并另存自己的复跑件，**不要覆盖原件**。

## 二、常规验收六项（逐项给结论 + 依据）

1. §4.1 五项前置自检（precheck.json 全 GREEN，含项3/项5 的 mitigation/note）。
2. §3.1 七条裁定硬条款（as_of 动态 `now_as_of()` 秒级、无前视门 `≤as_of[:10]`、写库白名单 `assert TARGET_TABLE`/`assert_target_table`、不进 admitted、不触 OOS、S1~S4、告警留痕）。
3. §3.2 三关注点：C-1 覆盖+conflicts、C-2 引用改标 L29、C-3 全标的+东财兜底实接。
4. §3.3 调度挂载：任务实况、独立进程实跑、幂等（`--force` 绕过）。
5. 零越权：生产库仅目标表 `stock_disclosure_schedule` 变化、src/ 未改、registry/admission/gate/OOS/他人回合未动、未写复核报告、未起子代理。
6. S1~S4 自检门 + 指纹 `data/dsde118/fp_*.json` 变化表仅目标表。

## 三、PM 独立复跑发现的 6 处实质点（逐项给独立裁定，不得跳过）

> PM 判 PASS_WITH_CAVEAT 不判 FAIL：机械层无造假、无越权、证据链完整。但下列点涉及"自动跑是否真达标、披露日期是否被正确写入"，属实质验收，请逐项裁定并给影响范围与处置建议（订正/补证/返工）。

**S-1（核心·空更新）**：run log `updated=1` 对应主表唯一变更行 `sh.688613 / 20260930`：backup 中该行 `actual=NULL, as_of=11-19, change_count=0`，replica/生产库变为 `actual=NULL, as_of=11-21 20:19:49, change_count=1`。PM 验证 `not float('nan') = False`——东财/接口返回的 NaN 实际值**绕过** `do_upsert` 的 `if not actual: continue` 过滤，进入 UPDATE 分支把 NaN 写入 SQLite TEXT 列落为 NULL。结果：change_count+1、as_of 刷新，但**披露日期仍是空**，这句"更新"没有带来任何披露事实。S1 只查 source/source_tag/as_of/change_count 非空率，**不查 actual_disclosure_date 非空率**。请裁定：① 这是否构成"写入有效数据"的达标？② NaN 绕过过滤是缺陷还是可接受?③ S1 是否应增加 actual 非空门（口径归架构，PM 不自判，你只裁定事实与影响）？④ 该行是否需要回退/更正、由谁做？

**S-2（事实错误·日期与星期）**：`precheck.json` 的 `trade_calendar_anomaly` 与交付件 §二.5 写"2026-11-21（周五）"，但 2026-11-21 实为**周六**（`date -d` 验证 Saturday），且 `trade_calendar` 无该行是周末自然缺失。run log 自报 `trading_day=false, reason="周末 weekday=5"`，本次实跑靠 `--force` 绕过交易日门成功。请裁定：① 交付件"周五"陈述是否属事实性错误（倾向：是，与 DS-DE-108 链上"11-21 补跑"同源错误，PM 已在 DS-AR-052 A4 提请过架构）；② `--force` 绕周末跑出的 run log 能否充当"交易日自动跑成功"的证据？③ 是否须追加更正注记（R7，不改写原文）？

**S-3（CNINFO 覆盖未真实落库验证）**：run log `cninfo_requests=5, cninfo_hits=9`，但生产库 `source='cninfo'` 仅 1 行且是**上一轮 V3 的 `sh.600519/20260630`（as_of 11-20 13:38:59）**，非本单写入；本单唯一落库行 `sh.688613` 的 source 是 eastmoney（见 S-1）。请在副本库独立重跑 `--limit 5 --force`，逐一核对 9 条 CNINFO 命中是否真覆盖东财对应主键、有无落库、source_tag 是否正确；裁定"CNINFO 一手优先覆盖"在生产路径是否得到实证，还是仅有内存单测（`test_c1_result.json`）证明函数逻辑。

**S-4（conflicts 落痕未真实触发）**：`do_upsert` 的 conflicts 在 `if conf:` 时写 `data/dsde118/conflicts/conflicts_*.json`，但本次 `conflicts=0`，目录下无文件。单测只在**临时库内存返回**里检查 conflicts 字典、未验落盘路径。请裁定：① 冲突留痕机制是否经真实验证过、还是只验证函数返回值？② 是否须补一次"构造冲突→落盘→读回"的端到端证据？

**S-5（全标的未实测）**：`cninfo_requests=5` 是 `--limit 5` 的结果；交付件称全量 5222 只约 31min/2h 限额内，但无全量实跑证据。请裁定 C-3①"扩展全标的循环"是代码路径存在即可达标，还是须全量实跑一次；给出对生产首次自动跑（11-23 16:00）的风险判断。

**S-6（mtime 因果链澄清）**：PM 在 11-21 20:2x 发现生产库 mtime 从 `11-20 14:17:57` 变为 `20:21:14`，当时不知来源（记为 PM-414-a 更正）；本轮核实该时点正对应本单独立进程实跑（20:19:49 as_of → 20:21:16 run log → 目标表 UPSERT）。请在报告中独立确认此因果：① mtime 变化是否由本单授权写入目标表造成、非其他会话越权；② 此前 DS-QA-049 取证脚本把 mtime 硬编码为判据导致 PM 复跑 V7=false 的虚惊，是否与本单 20:21 写库同一根因；③ 交付件 §二.2 写"mtime 14:17:57 未变"仅在 precheck 20:14 时点成立、交付时点已不成立，是否须追加时点注记（只追加不改原文）。

## 四、边界与交付

- **不改索引主表、不改任何角色产出、不改交付件/脚本、不写库、不改计划任务、不判 gate（仍 0/23）、不触 OOS、不起子代理、不写资产台账、不升 admission**。
- 复核报告落 `虚拟团队/流转/复核报告-DS-QA-051-....md`，QA 段回合号自取、落盘前 grep 自检；结论三档 PASS / PASS_WITH_CAVEAT / FAIL，§三 S-1~S-6 逐项给明确裁定 + 依据 + 影响范围。
- **复核放行 ≠ 注册启用完成 ≠ PM-342 §四第 4 步闭环 ≠ 财报公告日数据实质达标 ≠ R5 死线闭环 ≠ DS-DE-108 结案**；裁定口径（阈值/S1 门）归架构，PM 不自判。
- 复跑脚本若会刷新证据时间戳，先备份原件、跑完恢复、自己的复跑结果另存（R7 不改他人产出）。

## 五、依据

派单-DS-DE-118；交付-DS-DE-118；台账 DE-142 / PM-405 / PM-414 / PM-414-a / PM-417；索引 #311 / #320；`data/dsde118/`（precheck / test_c1_result / fp_*.json / 任务导出 / 备份副本）、`data/slde090r/run_20261121_202116.json`、`scripts/dsde118_*.py`；裁定 DS-AR-051 §四 10 条；`01-红线与约束.md` L29 / R1/R4/R5/R7/R11。

> 📌 提示词见会话正文，本文件只留占位注记。
