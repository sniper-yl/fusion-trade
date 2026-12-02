# 交付：DS-DE-250 · 月度抽查遇非交易日自动顺延（防整月漏检）

> **单号**：DS-DE-250（索引 #524 / 派发回合 PM-867）　**线别**：系统线
> **执行**：数据工程（首轮 + 续令① D1/D2/D3 功能改动）＋ **PM 代办收尾文档**（10:5x，用户既定代办模式）
> **状态**：✅ 功能改动全部在位，文档收口完毕，待 R11（DS-QA-173）
> **重建声明**：DE 会话曾将本文件覆盖为「派单…续令①」文本，原版**未入库不可恢复**——本件由 PM 依据台账 DE-254/PM-874 与实况重建。

## §一 首轮交付（DE-254 范围，PM-874 粗评 E1~E7/C1~C3 成立部分）

- `scripts/dsde122_monthly_spotcheck.py`：月度幂等门（`<work>/last_run_month.txt` → 同月成功过则 SKIP_DONE_MONTH exit 0）；非交易日 skip 不写标记；`--ignore-trading-day` 强制实跑入口。
- timer 草案改多日窗口 + `Persistent=true`（初版 01..07，PM 认领窗口不足责任）。
- 取证 `data/dsde250/`：C1 skip / C2 run（16.5KB run json）/ C3 done_month + diff + acceptance_checks。

## §二 续令①（PM-874）三项补做——DE 实际完成，本表 PM 复验

| # | 缺陷 | 补做 | 复验（10:5x） |
|---|---|---|---|
| D1 | 国庆 01..07 全休 → 整月漏检 | timer `OnCalendar=*-*-01..15 17:40:00`（仓库版） | ✅ 亲验 L10；C4 语义：窗口内首个交易日 10-08 必跑，月标记防重跑 |
| D2 | 部分失败仍写月标记 | 标记条件 `if not all_net_fail and errors == 0:`（errors=NOT_RUN 计数，AUDIT 不算错允许次日重试的口径有注释） | ✅ 亲验 L512-516；C5 行为级注入验证移交 DS-QA-173 |
| D3 | monitor 对 dsde122 月任务误报 | dsde122 单元 gap **1000/1100h** | ✅ 亲验 yaml L77-80 |
| — | 不回退 251 | `SOURCE_RETIRED` 段在位（grep=1） | ✅ |

取证：`data/dsde250/continuation1_verification.txt`（D1~D3 行级证据+现网差异+库 md5）。

## §三 三必答

- **数据口径**：不涉清洗/指标；端点、阈值 0.1%、12 只三档、解析口径零改动（diff 仅顺延/标记/窗口逻辑）。
- **指标来源**：唯一源＝交易所官方（DS-DE-251 收口后），无新增。
- **未执行处理**：未装 timer、未 sudo、未写库（md5 `f292179a…` 全程一致）、未 git add（文档由 PM 提交）。

## §四 遗留与边界

1. **现网 timer 仍为旧版**（`OnCalendar=*-*-01`、Persistent=false——比 01..07 更旧，只能月初单日触发）：**待用户 sudo 部署** `sudo cp scripts/systemd/fusiontrader-dsde122-monthly.timer /etc/systemd/system/ && sudo systemctl daemon-reload`（命令随 After= 回执一并给）。
2. 代码/配置/删除件（dsde122 脚本、timer 仓库版、exchange_source.json、annotate、de138、schedule_config 注记、export_ifind_creds 删除）**统一入库锁定**＝DS-QA-172/173 复核通过后（PM-889 登记清单，防遗漏）。
3. 交付拷贝/覆盖失真本单为第 7 例，已入 PM-889 台账。

**台账**：本回合 **DE-258**（PM 代执行署名，落盘前 grep=0 自证）。

*数据工程职能（PM 代收尾）· 2026-12-02 · DE-258/PM-889 · DS-DE-250 续令① D1/D2/D3 复验在位 · 现网 timer 待部署 · 待 R11 DS-QA-173（#532·结案预取 PM-876）*
