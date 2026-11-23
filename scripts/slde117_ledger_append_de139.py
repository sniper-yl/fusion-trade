# -*- coding: utf-8 -*-
"""台账追加 DE-139（SL-DE-117 返工·复权因子自建根因+xdxr缺口上报）"""
import os, re

LEDGER = "虚拟团队/05-台账.md"

BLOCK = """## 回合 DE-139 · SL-DE-117 复权因子自建返工·根因查清+xdxr缺口上报（数据工程，2026-11-21）

> 数据工程段前最大 DE-138 → **DE-139**（落盘前 `grep '^## 回合 DE-139'`=0 自证）。追加写。

**触发**：守门人 19:36 核实 SL-DE-117 三项不合格不予签字，返工要求查清先验 flagged 超标根因（公式/配股/送转口径/基准归一化），修正后重跑 flagged≤5%，xdxr 缺口如实上报不强行交付。

**根因一（已修正）**：此前自算公式**遗漏除权参考价的现金红利价格比项 P/(P−cash)**，仅算 (1+b+cv) → 自算因子系统性偏小 → 先验 flagged 67.9%/96.15%/74.6% 全面超标。修正为完整公式 `因子=(1+b+cv)×P/(P−cash)`（配股项=0 已实测）。**公式验证决定性**：完整公式反算每除权日跳变与 local_tdx adj_factor 实际跳变逐事件对齐，中联重科 19/19、易事特 13/13、茅台 19/19 **全部 rel=0.00% 精确复现**。

**重跑 3 只先验**（`data/slde117/prior3_check_v2.json`）：中联重科 **0.00%**、易事特 **0.00%**（达标）；茅台 **22.88%**（未达标，rel_max 2.38%）。

**根因二（R1 缺口，不可自解）**：茅台残留超标非公式问题，系 `stock_xdxr_event` **缺失 2022-12-27、2023-12-20 两次年末特别分红**（tdx 有跳变 ×1.0127/×1.0115，xdxr ±5 日无事件；反推 21.91/19.11 元每股）。茅台 2022/2023 年各仅 1 条 6 月分红，而 2024 年 6月+12月两次齐全 → 同票年度间数据源不一致。**守 R1 禁造数：不插值/不补造/不改 local_tdx 迁就，如实上报缺口，不强行交付、不做全量、不写交付件**（派单 §五 先验>5% 不得交付）。

**结论**：公式已修正并验证正确；中联/易事特证明 xdxr 完整时自建可行；茅台 xdxr 缺口须上游补源后方可重跑达标。local_tdx adj_factor 经公式验证与 xdxr 完整口径一致（缺口在 stock_xdxr_event 非 local_tdx），自建暂缓期间 DA-CMN-02 仍以 local_tdx 为主源不受影响。补源方向（baostock/东财分红明细）归守门人/PM 另派，本单不自行扩权。

**零越权**：mode=ro（生产库 mtime 2026-11-20 14:17:57 未变）、未写业务表、未改 src/、未改 local_tdx 迁就、未造数/插值（R1）、未判 gate、未触 OOS、未起子代理、未创建复核报告（R11）、未写「双源交叉验证通过」（PM-088）。

**依据**：SL-211 §三项2/§五；SL-DE-117 派单 §五；返工单；`data/slde117/{prior3_check_v2.json,返工根因报告与缺口上报.md}`；R1/R5/R7/R11；PM-088。

---

"""

def main():
    with open(LEDGER, "rb") as f:
        text = f.read().decode("utf-8")
    if "## 回合 DE-139" in text:
        print("DE-139 already present, skip"); return
    assert len(re.findall(r"^## 回合 DE-139", text, re.M)) == 0, "DE-139 not free!"
    block = BLOCK.replace("\n", "\r\n")
    sep = "" if text.endswith("\r\n") else "\r\n"
    with open(LEDGER, "wb") as f:
        f.write((text + sep + block).encode("utf-8"))
    print("appended DE-139")

if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")
    main()
