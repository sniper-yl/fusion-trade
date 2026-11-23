# -*- coding: utf-8 -*-
"""台账追加 DE-136（SL-DE-118 DA-CMN-06 流通市值自建）"""
import os, re

LEDGER = "虚拟团队/05-台账.md"

BLOCK = """## 回合 DE-136 · DA-CMN-06 流通市值自建（SL-DE-118，数据工程，2026-11-21）

> 数据工程段前最大 DE-135 → **DE-136**（落盘前 `grep '^## 回合 DE-136'`=0 自证）。追加写。

**任务**：守门人 SL-211 §四 派发 SL-DE-118，采 `share_capital.circulating_shares`（≤trade_date 最近 change_date 时点对齐）× `stock_daily.close` 自算流通市值，与东财 `daily_market_cap` 验证一致性（阈值 0.1%）。派单文件 `派单-SL-DE-118-...md` 在流转目录**不存在**，以用户提示词正文技术路线为任务正文执行（如实记录）。

**验证结果（数值达标）**：三只先验（002881/688237 已知差异票 + 600519）rel 恒 0；全量 **5,498 票 / 14,201,969 交易日 flagged=0（0.0000%）**、rel 中位=p999=max=0.0。证据 `data/slde118/{prior3_check,full_verify}.json`。

**⚠️ 关键实质发现（同源恒等，非独立双源）**：实测东财 `daily_market_cap.circulating_mv ÷ close` **精确等于** `share_capital.circulating_shares`（diff=+0.0000%，两表 source_tag 同 akshare），即 **daily_market_cap 本身由 circulating_shares×close 生产**。故本验证为**单源复现生产口径**（自算可 100% 复现东财、数据自主可控），**非两个独立源互验**，按 PM-088 **不写「双源交叉验证通过」**；无法证明 circulating_shares 相对独立来源绝对正确。

**与 SL-DE-116 澄清（互证非推翻）**：SL-DE-116 的「002881 股本差 18%」是本地 vs **腾讯**限售扣除口径分歧；本单本地 vs **东财**=0 差异，因对比同源东财，印证「本地=东财（宽）≠腾讯（严）」，不解决该分歧。

**零越权**：mode=ro 读（生产库 mtime 2026-11-20 14:17:57 未变）；未写业务表；未改 src/；未判 gate；未触 OOS；未起子代理；未创建复核报告（R11）；无造数（R1，时点缺口如实计 0）；未写「双源交叉验证通过」。是否入库/替换东财现值归守门人/PM。

**依据**：SL-211 §三项1/§五；`交付-SL-DE-118-DA-CMN-06流通股本自建-数据工程.md`；`data/slde118/`；`交付-SL-DE-116` §抽查表；R1/R5/R7/R11；PM-088。

---

"""

def main():
    with open(LEDGER, "rb") as f:
        text = f.read().decode("utf-8")
    if "## 回合 DE-136" in text:
        print("DE-136 already present, skip"); return
    assert len(re.findall(r"^## 回合 DE-136", text, re.M)) == 0, "DE-136 not free!"
    block = BLOCK.replace("\n", "\r\n")
    sep = "" if text.endswith("\r\n") else "\r\n"
    with open(LEDGER, "wb") as f:
        f.write((text + sep + block).encode("utf-8"))
    print("appended DE-136")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
