#!/usr/bin/env python
"""DS-DE-123 台账 DE-147 字节保真追加（承 DE-145/146 范式）。
只 append 到 05-台账.md 末尾，不改任何历史行。落盘前 grep 自检 DE-147 行首唯一。
"""
import re, io, os

LEDGER = "虚拟团队/05-台账.md"

ENTRY = """

## 回合 DE-147 · DS-DE-123 DS-QA-050/051/052 复核遗留订正与注记（数据工程·系统线，2026-11-22 03:3x）

> 承接 PM-423 §四第 2 步派单（任务性质＝新派单·遗留订正+勘误注记+触发式补证）。台账取号 **DE-147**（数据工程段前最大 DE-146，落盘前 `grep '^## 回合 DE-147'`=0 自检未撞号）。交付件：`流转/交付-DS-DE-123-DSQA050051052遗留订正与注记-数据工程.md`。

### 一、块A（必做·确认缺陷订正）：财报公告日空更新订正 + NaN 加固 + 单测
- **路径裁定=回退**：CNINFO 实证 sh.688613/20260930 Q3 报告期真实披露日为空（监管函告知无法按期披露，仅监管工作函/风险提示/半年度报告，无 Q3 财报），东财 NaN 经交叉证实为真实无披露而非抓取故障。生产库该行 as_of/cc 回退到 backup 值（as_of=2026-11-19 12:11:43、cc=0），actual 保持 NULL。
- **写库六步留痕**（单行版·承 DS-DE-008）：备份目标表快照（241314 行，不拷 4GB 全库）→副本干跑（影响=1）→主库单行 UPDATE（影响=1）→前后指纹（pre 755b33e9…→post abe873da…，行数恒 241314）→全表差异恰好 1 行其余零改动→新锚点 `data/dsde123/blockA_audit.json`。
- **代码加固**：`scripts/dsde118_disclosure_scheduler.py` do_upsert 第 266 行 `if not actual` 改为 `if not actual or isinstance(actual, float) or not isinstance(actual, str) or actual.strip()==''`，同时拦截 NaN/None/非字符串/空串。
- **单测补证**：`data/dsde123/test_blockA_nan_upsert.py` 16 项断言全 PASS（V1 空表+NaN skip、V2 已存在行+NaN 不空更新（关键回归）、V3 正常路径不破坏、V4 各种假值全 skip）。
- S1 门补 actual 非空率（QA-051 S-1③）属口径→归 DS-AR-054 Q3，本块不做。

### 二、块B（必做·纯文档 R7 注记）：四处事实表述更正
- QA-051 S-2：`交付-DS-DE-118` §二.5 「11-21 周五」→实为周六（--force 绕周末，不充当自动跑证据，待 11-23 16:00）。
- QA-051 S-6：`交付-DS-DE-118` §二.2 「mtime 14:17:57 未变」仅 precheck(20:14:51) 时点成立；备份 mtime=20:21:14 系 copy2 继承、真实看 ctime=20:44:02。
- QA-052 S-3：`交付-DS-DE-117` §五 三处 sh600000/sh600519/sz000001 无点→库真值带点 sh.600000/sh.600519/sz.000001。
- QA-052 S-4：`交付-DS-DE-117` §四 备份/副本 mtime 系 copy2 继承、真实看文件名 ts/ctime(20:44:02)。
- 四处原文保留、注记四要素齐、无其他文档改动。

### 三、块C（必做·纯文档）：annotate_report.json 字段语义订正
- QA-050 C-2：`pending_arch_ruling_ids` 原 31 项=29 待裁定+2 豁免(DA-CMN-15/16) 语义混叠。
- 订正（拆字段）：新增独立 `exempt_ids`(DA-CMN-15/16，与 missing_from_ANN 同指)；`pending_arch_ruling_ids` 保留 29 项纯待裁定；加 `field_note` 说明拆分依据。其余字段原值未动、JSON 合法、无缺失无重复。

### 四、块D（触发式·本轮不实施）
- 触发条件=11-23(周一)首次交易日自动跑后。当前 11-22 不触发、未预造证据。
- 触发后：①核查 source='cninfo' 真实覆盖行数；②构造东财≠CNINFO 端到端实跑验证一手优先覆盖真落库；③构造 conflicts>0 实跑/单测验证 conflicts_*.json 落盘可读。
- conflicts 必须落盘独立文件(Q4)/11-23 放行前置(Q5) 归架构 DS-AR-054，待裁定后由 PM 另立单。

### 五、硬边界
R7 只增不改；未写生产库业务表(块A仅目标单行、mode=ro 读他表)；未改 src/(仅 do_upsert 过滤一处)；未改计划任务；未改 DS-AR-053/054 裁定原文；未改任何复核报告原文(R11)；未判 gate(0/23)；未触 OOS；未升 admission；未起子代理；未改索引主表(DE 段自取、索引归 PM)；2 项 AUDIT(sh.688237/sz.002881) 抽查口径归守门人不在本单。

**依据**：`复核报告-DS-QA-051` S-1/S-2/S-6/S-3/S-4①；`复核报告-DS-QA-052` S-3/S-4；`复核报告-DS-QA-050` C-2；`交付-DS-DE-118`/`交付-DS-DE-117`；`scripts/dsde118_disclosure_scheduler.py`；`data/dsde120/annotate_report.json`；`backup_dsde118_20261121_201949.db`；`data/dsde123/`(blockA_target/audit/snapshot/test)；台账 PM-423；索引 #311/#313/#317/#320/#322；`01-红线与约束.md` R1/R5/R7/R11。
"""


def main():
    with io.open(LEDGER, "r", encoding="utf-8-sig") as f:
        before = f.read()

    # 落盘前自检：DE-147 行首必须唯一（正文若引用自检字符串会致裸 grep=2，必须行首锚定）
    n_title = len(re.findall(r"^## 回合 DE-147", before, re.MULTILINE))
    assert n_title == 0, f"DE-147 行首标题已存在 {n_title} 处，撞号，停止"

    # 追加（\n 统一为 \r\n 保持 CRLF 一致）
    entry_crlf = ENTRY.replace("\n", "\r\n")
    with io.open(LEDGER, "a", encoding="utf-8") as f:
        f.write(entry_crlf)

    with io.open(LEDGER, "r", encoding="utf-8-sig") as f:
        after = f.read()

    n_title2 = len(re.findall(r"^## 回合 DE-147", after, re.MULTILINE))
    assert n_title2 == 1, f"落盘后 DE-147 行首标题={n_title2}，应为 1"
    print(f"OK DE-147 已字节保真追加，行首标题唯一性=1，新增 {len(entry_crlf)} 字节")


if __name__ == "__main__":
    main()
