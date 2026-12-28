# 复核报告：SL-DE-145 · 龙虎榜席位历史回补执行（attempt-10）· 测试质量

> **复核对象**：`虚拟团队/流转/_queue/outbox/SL-DE-145.10/`（主文档 + DONE 回执 + 7 份 evidence + patch）
> **复核依据**：派单 §五 11 条判据 + R7-9 最小返工项 + seal 机检 5 项（交付文件>200B、首行前缀、Evidence Matrix 七列、三必答声明三字段、patch 可应用基线 --check）
> **R11**：本单适用（写库单），本复核为 R11 独立复核环节产出；结论供守门人粗评 / PM 结案引用，不复述前文裁定。

## 一、逐条机检（seal 5 项预检）

| 机检项 | 结果 | 证据 |
|---|---|---|
| 交付文件存在且 >200B | **通过** | 主文档 4,5xx B（attempt-9 为 197B 骨架件，本 attempt 已落全文） |
| 首行前缀 | **通过** | 首行 `# 交付：SL-DE-145 · 龙虎榜席位历史回补执行（attempt 10 · …`（de 角色 DOC_PREFIX `# 交付：`） |
| Evidence Matrix 七列 | **通过** | 七列表头（E 项/命令/输出摘要/产物路径/mtime/size/MD5）+ E1–E9 行在位；mtime 均 ≥0 整数 epoch、size 非负整数、MD5 均 32 位全小写 hex，无占位值 |
| 三必答声明三字段 | **通过** | 「数据口径声明」「指标来源声明」「未成交·未执行记录声明」三节齐备（§一/二/三） |
| patch 可应用（基线 --check） | **通过** | `git archive HEAD \| tar -x` clean 归档上 `git apply --check patch-SL-DE-145-slde145-code.patch` 通过（HEAD b258b58 归档不含 slde145 6 脚本，patch 新建 6 件无冲突） |

## 二、11 条判据复核（对交付件 §四 结论抽核）

- **判据 10（本轮重点）**：`evidence/rollback_drill.json`（2026-12-29 00:51 生成）实测 `alias_rows_before=27749 → deleted=27749 → after=0`、`table_dropped=true`、`new_table_absent_after=true`、`live_tables_unchanged=true`、`quick_check=ok`、`status=通过`；与派单 R7-9「/tmp 演练按批次标记实删 alias 27,749 行」逐字一致。与 attempt-8 旧 JSON（`alias_rows_deleted=0`）口径不同，本件已按新 JSON 更正摘要（E8、§四 #10），无残留旧口径。
- **判据 9**：`baseline_live_tables.json`（00:53 现场生成）三表 9,418/27,749/259,432 行 + shape/head_sha256；rollback_drill JSON live_before 段同指纹，`live_tables_unchanged=true` 可复算。
- **判据 6/11**：`idempotent_rerun.json`（00:52 重跑 year=2024）rows 前后 186,537、md5 前后同 `1bba92…`、`fingerprint_unchanged=true`；verify.json C11 内嵌同值。
- **判据 2**：verify.json C2_recon `detail_days=history_days=5155、gap_days=[]、gap_detail_rows={}`；C2_meta 4,019 日 meta 与 5,155 日 history 交集核验零缺口日（`intersection=[]`）。
- **判据 7/8**：verify.json C8_alias 27,749 行全 high/machine；hm_match high_matched=27,749、high_missing=0。
- **静态证据件（E2/E4/E5）**：raw/gapfix 件为 attempt-1~6 实抓件（mtime 2026-12-28 09:47），本 attempt 原样归档，内容 MD5 与 145.8 封票目录同件一致（可复算）。

## 三、遗留风险与说明（不阻断）

- **环境异常已处置**：回滚演练首跑遇 `/` 分区 100%（历次遗留 3 个 ~8G /tmp 快照）报 `database or disk is full`；已清理陈旧快照（释放 ~25G）后重跑通过，异常如实登记于交付件 §三。该异常属本机环境、非数据缺陷，不影响 11 判据结论。
- **演练快照已按脚本设计自动清理**：`sld145_rollback_drill.py` 在生成 `rollback_drill.json` 后自行 `shutil.rmtree` 演练目录（`/tmp/sld145_rollback_v7kpt7vc/`），复核时实测该目录已不存在（JSON 中 `rehearsal_snapshot` 路径为历史指针）。如需 R11 复跑演练，重跑脚本即可在 1~2 分钟内重新生成 /tmp 快照（生产库只读 URI + backup API，零写生产）。
- **patch 与代码同步**：`scripts/slde145/` 6 脚本当前为工作区未跟踪件（git status `??`）；patch 为同 6 件全量新建 diff，入库时以 patch 为准（`git apply` 或点名 add），两者内容一致（patch MD5 0e95e221fdc5a38ca8e67ed324c05e44）。

## 四、复核结论

**PASS（11 判据逐条通过 + seal 机检 5 项预检全过）**。本 attempt-10 封票目录交付件齐全、证据可复算、口径与派单 R7-9 一致，可交守门人粗评。唯一前置条件：结案前演练快照清理需与 R11 复跑需求协调（见 §三 第 2 条）。

> 本复核由测试质量角色独立执行，未代写 PM / 守门人产出；引用数字均出自封票目录 evidence 件，未引用本机不存在路径。
