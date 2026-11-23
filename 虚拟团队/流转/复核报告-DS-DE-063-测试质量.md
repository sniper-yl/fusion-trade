# 复核报告 · DS-DE-063 de060 补数产物 SSE 段 rqye 填 0 更正 · 独立只读核验（测试/质量）

> **产出会话**：测试/质量（独立复核，非 PM/守门人自兼、非编排子代理）
> **对应交付件**：`虚拟团队/流转/交付-DS-DE-063-de060补数产物SSE段rqye填0更正-数据工程.md`（数据工程，mtime 2026-11-15 18:08）
> **对应复核单**：`虚拟团队/流转/复核单-DS-DE-063-附随独立复核-测试质量.md`（2026-11-15 18:33）
> **对应派单**：`虚拟团队/流转/派单-DS-DE-063-de060原始产物rqye更正-数据工程.md`（mtime 2026-11-15 18:02）
> **报告时点**：2026-11-15 18:5x
> **性质**：独立只读核验，不改任何交付原文，不写任何文件，不判准入/ gate，不触样本外，不占 DS-QA-### 编号
> **边界**：不碰生产库 `fusiontrader.db`（DS-DE-062 已独立处理，本单只改 parquet 产物）；不改 `src/`；不改注册表；不触样本外

---

## 一、零越权取证（复核前置）

本复核**只读**：未改交付件、未改 parquet 产物、未改任何留痕文件、不写任何文件。核验脚本 `data/slqa063/qa_sl063_readonly.py` 以 pandas `read_parquet` 只读 `data/de060/margin_15days_exchange.parquet` 与备份 `data/backup_de063/margin_15days_exchange_backup_de063.parquet`，产物仅落 `data/slqa063/`，不覆盖开发产物。

---

## 二、逐项直查复核（只读 parquet，对交付件 §3 预期）

| # | 复核项 | 预期 | 独立实测 | 判定 |
|---|---|---|---|---|
| 1 | SSE 段 `rqye` 全为 NULL | 7,865 | 7,865 | ✅ |
| 2 | SSE 段 `rqye = 0` 行数（自证假值消除，新增核查项） | 0 | 0 | ✅ |
| 3 | SZSE 段 `rqye = 0` 零不动 | 989 | 989 | ✅ |
| 4 | 总行数不变 | 14,258 | 14,258 | ✅ |
| 5 | 排除对拍字段实际落库值为 NULL（无盲区） | SSE 段全为 NULL | SSE 段 `isna().all()=True` | ✅ |
| 6 | 备份 parquet 为改前原始状态（SSE rqye=0 全行） | SSE rqye=0=7865，null=0，总行 14,258 | 实测一致 | ✅ |
| 7 | 列完整性与其他字段不动 | 10 列集合一致 | 10 列集合一致 | ✅ |

**小结**：7/7 全通过。

---

## 三、新增核查项：排除对拍字段实际落库值核查

落实监督者 §F-1 裁决「排除≠未写」。交付中被排除对拍的字段 `SSE 段 rqye`，已补查其实际落库值：

| 检查项 | 独立实测 | 预期 | 说明 |
|---|---|---|---|
| SSE 段 `rqye IS NULL` | 7,865 | 7,865 | SSE 段 rqye 全为缺失，非填 0 |
| SSE 段 `rqye = 0` | 0 | 0 | 原硬编码 0 已全部置 NULL，不存在「排除对拍却仍留 0」盲区 |
| SSE 段 `rqye` 非 NULL 且非 0 | 0 | — | SSE 段 rqye 不存在真实非零值，落库语义干净 |
| SZSE 段 `rqye = 0` | 989 | 989 | SZSE 段零不动，语义正确 |

**结论**：排除对拍字段 `rqye` 的实际落库值与「SSE 段恒 NULL」口径一致，**不存在「排除≠未写」盲区**。

---

## 四、六步留痕与备份 parquet 核对

| 留痕项 | 路径 | 独立核对结果 | 判定 |
|---|---|---|---|
| 改前指纹 | `data/de063/fingerprint_before_de063.json` | as_of 18:07:03，SSE rqye_zero=7865/null=0，SZSE rqye_zero=989，总行 14,258 | ✅ 存在 |
| 改后指纹 | `data/fingerprint_after_de063.json` | as_of 18:07:31，db_md5=`d90ed4f0…`（与当前主库 parquet 一致），SSE rqye_null=7865/zero=0，SZSE rqye_zero=989 | ✅ 存在 |
| 差异报告 | `data/de063/fingerprint_diff_de063.json` | 仅 exchange_sse 段 rqye 变化（0→NULL，7865 行），unchanged_count=1 | ✅ 与直查一致 |
| 副本验证 | `data/de063/replica_validation_de063.json` | all_pass=true，改后 NULL=7865/rqye=0=0/SZSE 989 | ✅ 与直查一致 |
| 主库校验 | `data/de063/main_validation_de063.json` | 同上，直接主库验证 | ✅ 与直查一致 |
| 备份清单 | `data/backup_de063/backup_manifest_de063.json` | clean=true，src/dst md5 相等（`0053d9d5…`），与改前主库 parquet md5 一致 | ✅ |
| 备份产物 | `data/backup_de063/margin_15days_exchange_backup_de063.parquet` | mtime 08:20:03（早于执行时点 18:07），SSE rqye_zero=7865/null=0，总行 14,258——内容为改前原始状态 | ✅ |

**独立确认备份 parquet mtime**：`2026-11-15 08:20:03`，早于本单执行时点（18:07~18:08），内容比对核实确为改前 SSE 段 rqye=0 全行原始状态。**通过。**

---

## 五、瑕疵登记（文档措辞偏差，不阻塞）

| 瑕疵项 | 说明 | 处置建议 |
|---|---|---|
| 交付件 §六 ⑦ 声明「日志/新锚点在 data/de063/」 | data/de063/ 实际只有 4 个文件（前指纹/差异报告/副本验证/主库校验），**无独立日志文件**；改后锚点在 data/根目录（`data/fingerprint_after_de063.json`），非 data/de063/ | 交付件 §六 ⑦ 措辞与实际留痕目录不符，属文档措辞偏差；实际留痕链（前指纹+差异报告+副本验证+主库校验+新锚点+备份清单+备份产物）完整，**不影响完整性判定**，不阻塞。建议数据工程后续更正措辞为「留痕在 data/de063/ 与 data/ 根目录」 |

---

## 六、R11 时序与纪律

| 项 | 时点 | 判定 |
|---|---|---|
| 派单 | 2026-11-15 18:02 | — |
| 交付件 | 2026-11-15 18:08 | — |
| 复核单 | 2026-11-15 18:33 | — |
| 本复核报告 | 2026-11-15 18:5x | ✅ 报告 mtime 晚于交付件与复核单 |

---

## 七、最终判定

### ✅ 放行

**理由**：
1. 7 项直查复核全达成（SSE 段 rqye 全 NULL 7,865 行、rqye=0 归 0、SZSE 零不动、总行不变、列完整）；
2. 新增核查项「排除对拍字段实际落库值核查」通过——SSE 段 rqye 实际落库值为 NULL，不存在盲区；
3. 六步留痕齐全且与 parquet 直查逐项一致；
4. 备份 parquet mtime 08:20:03 早于执行时点，内容确为改前原始 SSE rqye=0 状态；
5. 零越权（只读 parquet、不改任何交付原文、不写文件、不碰生产库、不判准入/ gate、不触样本外）；
6. R11 时序链完整（派单 18:02 → 交付 18:08 → 复核单 18:33 → 报告 18:5x）。

**DS-DE-063 通过独立只读核验，可交 PM 做结案前三问机械校验后回写索引（与 DS-DE-062 闭环独立）。**

---

## 八、移交项（边界外，归属明确）

| 移交项 | 归属 | 说明 |
|---|---|---|
| 结案前三问机械校验 + 索引回写 | PM | R11 机械校验：mtime 正序 / 独立署名 / 可复跑证据 |
| 交付件 §六 ⑦ 留痕措辞更正 | 数据工程（顺手更正，非阻塞） | 见 §五 瑕疵登记，实际留痕完整，仅措辞与目录不符 |
| 下游对 `rzrqye = rzye + rqye` 恒等式的 SSE 段 NULL 安全处理 | 数据工程（后续单） | 交付件 §5 口径声明已登记，本单不改下游代码 |

> 以上移交项均**边界外**，本复核不越界代决。本单不判准入、不判 gate、不触样本外、不改 R6 计数。

---

## 九、可复跑证据（供第三方独立复核）

| 证据 | 复跑命令/方法 |
|---|---|
| 独立只读核验脚本 | `C:\Users\Administrator\AppData\Local\Python\pythoncore-3.14-64\python.exe data/slqa063/qa_sl063_readonly.py` → `data/slqa063/qa_report.json`（all_pass=true，7 项 check 全 true） |
| 只读 parquet 直查 | Python 片段：<br>`df = pd.read_parquet('data/de060/margin_15days_exchange.parquet')`<br>`sse = df[df.source_tag=='exchange_sse']; szse = df[df.source_tag=='exchange_szse']`<br>断言：`sse.rqye.isna().sum()==7865`、`(sse.rqye==0).sum()==0`、`(szse.rqye==0).sum()==989`、`len(df)==14258` |
| 备份内容比对 | `df_bak = pd.read_parquet('data/backup_de063/margin_15days_exchange_backup_de063.parquet')`<br>`bak_sse = df_bak[df_bak.source_tag=='exchange_sse']`：`(bak_sse.rqye==0).sum()==7865`、`bak_sse.rqye.isna().sum()==0`、`len(df_bak)==14258` |
| 六步留痕直查 | 读 `data/de063/fingerprint_before_de063.json`、`fingerprint_diff_de063.json`、`replica_validation_de063.json`、`main_validation_de063.json`、`fingerprint_after_de063.json`、`backup_de063/backup_manifest_de063.json` |
| 时序 | `stat -c '%y %n'` 比对 派单/交付/复核单/报告 mtime |

---

*测试/质量独立复核会话出具 · 2026-11-15 18:5x · DS-DE-063 de060 补数产物 SSE 段 rqye 填 0 更正独立只读核验 · 只读零越权、不判准入、不判 gate、不触样本外、不占 DS-QA-### 编号*
