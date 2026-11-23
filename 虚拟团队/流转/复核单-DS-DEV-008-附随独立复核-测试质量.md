# 复核单 · DS-DEV-008 · L2（TR-002 实时分时）增强档回实时实装 · 附随独立复核（测试/质量）

> **承接角色**：测试/质量（真独立会话，非 PM/守门人/架构/开发自兼、非编排子代理）
> **对应派单**：`流转/派单-DS-DEV-008-L2实时分时实装-开发.md`（mtime 2026-11-17 17:15:27）
> **复核对象**：`流转/交付-DS-DEV-008-L2实时分时实装-开发.md`（开发，mtime 2026-11-17 17:27:22）
> **索引**：#209 ｜ **台账粗评回合**：PM-282
> **📌 提示词见会话正文，本文件只留占位注记；承接角色按会话正文提示词执行**
> **性质**：L2 增强档（非 S9 主链路、不阻断 S9）复核——验「六项验收真实、N-5 哨兵、降级链、单源标注、N-3/N-4、零越界」；**不重新设计、不判 gate**
> **R11**：本报告须由测试/质量真独立会话出具；报告未到账前不结案，PM 禁代写。

---

## 一、零越权前置

只读复核：不改交付件、不改 `src/`、不写任何库、不判 gate、不触样本外；允许运行测试套件（`FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q`）。若需盘中复测，先跑 `scripts/probe_realtime_source.py`（派单 §三）。

---

## 二、V1~V7 逐项复核（独立取证，非采信自述）

### V1 L2 抓取+解析真实可用（验收①）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 端点/解析模块 | `grep -n "TENCENT_MINUTE_URL\|class TencentMinuteParser" src/data/realtime/minute.py` | 非空，端点与 DS-AR-037 裁定 B 一致 |
| 真抓取留证 | 读 `data/ds-dev008/l2_probe.json`：sh600000 / sz000001 HTTP 200、点数、`raw_head` 原文 | 点数可信、`raw_head` 为腾讯原始响应片段（非编造） |
| 单源标注（PM-088） | `grep -n "single_source_note\|单源" src/data/realtime/minute.py` | 非空；全局检「双源验证通过」类虚假主张 **0 命中** |

### V2 N-5 单调时间戳哨兵（验收②，实装前置）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 可运行实现 | `grep -n "class L2FreshnessSentinel\|def .*stale\|L2_STALL_TICKS" src/data/realtime/minute.py` | 非空，落后 ≥2 tick 判停帧 |
| 停帧单测 | `pytest tests/test_ds_dev008_l2.py::test_stall_when_last_lags_two_ticks tests/test_ds_dev008_l2.py::test_ar037_stall_variant_intraday -v` | PASS，构造 last_min 落后墙钟的用例确实触发停帧→`post_close` + 告警 |
| 非交易时段/开盘宽容 | 检查午休、收盘后、开盘宽容期（09:30-09:33/13:00-13:03）分支 | 显式告知态，非静默 |

### V3 降级链三级 + 三态不混填（验收③）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 降级链 | 读 `service.py` / `minute.py`：腾讯 L2 → 盘后 post_close → L1 近似 | 三级完整，断流/停帧/范围外各路径可达 |
| 三态标记 | `pytest tests/test_ds_dev008_l2.py::test_three_state_labels_never_mixed -v`、`::test_l1_fallback_marks_approximation -v` | `source` ∈ {`realtime`,`realtime_degraded`,`post_close`} 不混填；L1 近似必标 `is_approximation=True` |

### V4 创/科创盘后兜底（验收④）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 白名单 fail-closed | `grep -n "L2_UNVERIFIED_PREFIXES\|is_l2_supported" src/data/realtime/minute.py` | 非空；`sz30`/`sh68` 落在未验证集 |
| 零请求 | `pytest tests/test_ds_dev008_l2.py::test_gem_star_goes_post_close_no_request -v` | PASS，范围外**不发请求**即判盘后（`called["n"]==0`） |

### V5 N-3 / N-4 修复（验收⑤）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| N-3 循环穷尽 | `pytest tests/test_ds_dev008_l2.py::test_exhausts_all_hosts_before_degrade -v`、`::test_stops_at_first_success -v` | 3 host 全试后才降级；首成功即停 |
| N-4 阈值实测校准 | 读 `src/data/realtime/calibration.py` 8 阈值 + 依据；`pytest tests/test_ds_dev008_l2.py::test_calibration_report_has_evidence -v`、`::test_calibrated_values_differ_from_framework_defaults -v` | 每阈值附可复跑依据（DS-DE-053 / DS-DE-007 等已结案留痕）；≥4 阈值偏离默认值；非凭猜 |

### V6 测试全绿 + 零越界（验收⑥）
| 核查项 | 独立取证 | 判定标准 |
|---|---|---|
| 全量套件 | `FT_TEST_DB=data/fusiontrader_slim.db bash scripts/run_tests.sh -q` | **339 passed / 0 failed**（PM 粗评已复跑：339，285 基线不回退 + 48 DEV-008 + 6 DEV-009）；采信前请自行复跑 |
| SQL 写零命中 | `grep -rnE "INSERT[[:space:]]+INTO\|UPDATE[[:space:]]\|DELETE[[:space:]]+FROM" src/data/realtime/*.py` | 空（PM 粗评已扫：0 命中） |
| indicators 零改 | `md5sum src/indicators/*.py` 与交付件 §七 快照比对 | 7 文件前 12 位一致（`18907718d365`/`e57097b735c5`/...） |
| 生产库 mtime | `stat` 生产库与交付件 mtime 比对 | 全程零写库 |

### V7 R11 三机械校验 + 零越权
| 校验项 | 实测 | 判定 |
|---|---|---|
| ① mtime 正序 | 派单 17:15:27 < 交付 17:27:22 < 本复核单 < 报告 | ✅ |
| ② 首屏署名 | 报告含「产出会话：测试/质量（真独立会话）」 | ✅ |
| ③ 可复跑证据 | 报告须列全部 grep/pytest/stat/md5 命令 | ✅ |

---

## 三、观察项（如实登记，非本单阻塞项）

| 项 | 说明 | 复核处置 |
|---|---|---|
| 留证为非交易时段（17:24 收盘后） | 证明抓取链路可用 + 哨兵「收盘后→post_close」正确；**盘中停帧告警路径仅单测构造覆盖**，未真实盘中触发 | 请核 V2 单测确实覆盖；如认为需盘中实测，作建议项移交，不改判本单 |
| `L2_OPENING_GRACE_MINUTES=3` | 工程实践值（吸收腾讯 13:00 首帧滞后 1~2 min），非产品规范阈值 | 请核是否如实标注、未冒充规范阈值 |
| L1 侧仍用新浪单 parser 分支 | N-3 只修「回退穷尽」，未扩多源适配 | 交付件 §六.5 已自陈；请核未宣称多源适配 |
| 腾讯 L2 单源无 SLA | 限频未文档化（DS-AR-006 §1.5）；已挂健康度监控 + 盘后兜底，非 S9 阻断 | 请核未宣称「双源」/「保障可用」 |

---

## 四、判定与产出

V1~V7 全 PASS → 建议 PM 结案；任一 FAIL → 退回开发。产出 `复核报告-DS-DEV-008-测试质量.md`（首屏署名真独立会话 + §可复跑证据清单）。**本单不判 gate、不触样本外、不改码、不写库。**
