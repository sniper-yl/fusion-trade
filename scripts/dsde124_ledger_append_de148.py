#!/usr/bin/env python
"""DS-DE-124 台账 DE-148 字节保真追加（承 DE-145/146/147 范式）。
只 append 到 05-台账.md 末尾，不改任何历史行。落盘前 grep 自检 DE-148 行首唯一。
"""
import re, io

LEDGER = "虚拟团队/05-台账.md"

ENTRY = """

## 回合 DE-148 · DS-DE-124 DS-AR-053 澄清落地：因子表 ALTER + de038 双条件过滤改造（数据工程·系统线，2026-11-21 23:5x）

> 承接 PM-424 §三派单（任务性质＝架构澄清落地实施·新派单，承接 AR-053/AR-054 §三「ALTER 施工/de038 改造→PM 派数据工程」）。台账取号 **DE-148**（数据工程段前最大 DE-147，落盘前 `grep '^## 回合 DE-148'`=0 自检未撞号）。交付件：`流转/交付-DS-DE-124-AR053澄清落地ALTER与de038改造-数据工程.md`。

### 一、块A（必做·表结构 ALTER）：post_close_daily_factors 加 caliber_version + 两列改名 + 唯一索引
- **改库=实时库** `data/store_sys_realtime.db`（非生产库）。基线：2728 行、9 列、source_tag 全 post_close_pipeline_raw、price_caliber 全 raw、SQLite 3.50.4。
- 按 AR-053 Q1-2 DDL 原文照抄 4 条（ADD COLUMN caliber_version DEFAULT 1 / RENAME source_tag→factor_source / RENAME note→audit_note / CREATE UNIQUE INDEX ux_post_close_daily_factors_pk(code,trade_date,caliber_version)）；**不执行 B1 CHECK**（SQLite ALTER 不支持+架构放弃 B1）；schema rebuild 归块C 本轮不做。
- **写库六步留痕**：备份 backup_dsde124_*.db（可回滚）→副本干跑（ALTER 4 条成功、2728 行 cv=1、值保留、索引建成）→主库执行→前后指纹（pre 8a6813c2→post fb7dcad8、行数恒 2728）→全表差异 2728 行零丢失 cv 全 1 factor_source 全 raw→自证 10 列+唯一索引（blockA_audit.json）。
- **连带改造 dsde115_post_close_factors.py**（md5 654ba71e→7910ee0c）：L142~161 两处 INSERT/UPSERT 列名 source_tag→factor_source、note→audit_note、加 caliber_version（VALUES 10 占位符+excluded.* 同步）；DDL+CALIBER_VERSION=1 常量+写入断言（raw/v1）；run log 键 source_tag→factor_source（选同步改名、与表列名一致避免歧义）+加 caliber_version 键。
- **dry-run 双路径自证**：已 ALTER 库上新行 INSERT+同键 upsert 均无 no such column（影响各 1、事务回滚、实时库 2728 行零改动，blockA_dryrun.json）。

### 二、块B（必做·de038 改造）：双条件过滤 + 撤回绝对差
- 改 de038_parity_check.py（md5 bc6a564f→6df45d69）：b_factors L233~ SELECT 加 caliber_version、过滤扩为 `price_caliber='raw' AND caliber_version=1`（AR-053 Q1-5）+保留防御逻辑；L281 描述 source_tag→factor_source。
- **阈值 0.001 与分母算法 L119 逐字不动**（撤回 A2 绝对差 0.02＝不改阈值不改分母，macd 与其余 20 因子统一相对差 0.001、不分层不豁免）。
- **PM 实质把关发现坐实**：AR-053 Q2-3「分母下限 1e-6 与现行 L119 一致」不实——现行 L119 实为 `den=abs(avf) if abs(avf)>1e-12 else (abs(bvf) if abs(bvf)>1e-12 else 0.0)`（1e-12 双侧回退），本单**未引入任何 1e-6**、未改分母算法（判断无需改、未停手报 PM）。
- **单测 9/9 PASS**（test_blockB_double_filter.py）：cv=2 行排除/hfq 行排除/raw v1 正常/阈值 0.001 在位/分母 1e-12 逐字未改/未引入 1e-6/双条件 SQL 在位/无 cv 列优雅降级 {}。
- **第 2 项数据路径跑通**：双条件 SQL 在 2026-11-19 命中 2728 行、前 50 行 factor_json 可解析。

### 三、块C（触发式·本轮不实施）
schema rebuild 加 CHECK 归未来 hfq 回填前、由 PM 另立单。本轮未预造 DDL、未改表约束。

### 四、既有缺陷如实上报（不在本单范围）
de038 main 全量跑在**第 4 项（信号方向）L360** 处停：查 `signals.direction`，但生产库 signals 表实列 `signal_type`（无 direction 列）→ 既有 `no such column: direction` 缺陷，与本单改的第 2 项 b_factors 无关，不擅修（硬边界只改第 2 项+L281）。建议 PM 评估另立单。

### 五、硬边界
R7 只增不改；未写生产库业务表（mode=ro）；未跑 de038 真实补跑（11-23 T+1 链条）；未改 data/de038/ 11-20 旧报告原文；未改 AR-052/053 裁定原文；未改抽查源四常量/PM-088/gate/计划任务/admission/OOS；未判 gate（0/23）；未触 OOS；未升 admission；未起子代理；未改索引主表（DE 段自取 DE-148）。本单≠R5 闭环≠de038 出实测≠DS-DE-108 结案≠升 admission。

**依据**：`裁定-DS-AR-053` §一/§二 Q1-2/Q1-5/Q2-3/§三；`裁定-DS-AR-052` §一 A2/B1/B3/C1/C3；台账 AR-054/PM-424；实测 store_sys_realtime.db（9→10 列·2728 行·SQLite 3.50.4）；`scripts/de038_parity_check.py` bc6a564f→6df45d69/L35~42/L119/L230~283；`scripts/dsde115_post_close_factors.py` 654ba71e→7910ee0c；`data/dsde124/`（backup/blockA_fp/blockA_audit/blockA_dryrun/test_blockB_double_filter）；`01-红线与约束.md` R1/R5/R7/R11。
"""


def main():
    with io.open(LEDGER, "r", encoding="utf-8-sig") as f:
        before = f.read()
    n = len(re.findall(r"^## 回合 DE-148", before, re.MULTILINE))
    assert n == 0, f"DE-148 行首标题已存在 {n} 处，撞号，停止"
    entry_crlf = ENTRY.replace("\n", "\r\n")
    with io.open(LEDGER, "a", encoding="utf-8") as f:
        f.write(entry_crlf)
    with io.open(LEDGER, "r", encoding="utf-8-sig") as f:
        after = f.read()
    n2 = len(re.findall(r"^## 回合 DE-148", after, re.MULTILINE))
    assert n2 == 1, f"落盘后 DE-148 行首标题={n2}，应为 1"
    print(f"OK DE-148 已字节保真追加，行首标题唯一性=1，新增 {len(entry_crlf)} 字节")


if __name__ == "__main__":
    main()
