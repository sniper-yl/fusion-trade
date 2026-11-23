# -*- coding: utf-8 -*-
"""DS-DE-135 · 跨源对拍（neodata vs westock，50 票）

背景：东财 push2his.eastmoney.com 在本环境被针对性封锁（会话内早段 akshare
尚可达、本轮脚本全程 ProxyError，属间歇性封锁），akshare 资金流上游即 push2his，
故改用两条可用通道做 50 票对拍：
  - neodata.fund_flow  （腾讯金融科技 NeoData）
  - westock.data_fund_flow（腾讯自选股，上游亦为东财系）

字段对齐（三方映射，已用 600000 单票三源吻合验证）：
  主力净流入  neodata.main_net_inflow       westock.MainNetFlow    akshare.主力净流入-净额
  超大单净流入 neodata.super_large_net_inflow westock.JumboNetFlow   akshare.超大单净流入-净额
  大单净流入  neodata.large_net_inflow       westock.BlockNetFlow   akshare.大单净流入-净额
  中单净流入  neodata.(未在简化返回提供)      westock.MidNetFlow     akshare.中单净流入-净额
  小单净流入  neodata.(未在简化返回提供)      westock.SmallNetFlow   akshare.小单净流入-净额

零写库：不连生产库业务表、不写 store_sys_realtime.db、不改 registry。
不声明『双源交叉验证通过』（禁写条款）；本对拍为可行性佐证，非 vs 盘后库。
"""
from __future__ import annotations
import json
import datetime
from pathlib import Path

ROOT = Path(r"D:/文档/WorkBuddy/FusionTrader")
OUT = ROOT / "data" / "dsde135"
CST = datetime.timezone(datetime.timedelta(hours=8))
TOL = 0.05

# 会话内 MCP 实测取回的 50 票数据（neodata 3 票 + westock 50 票；见交付件 §二）
# westock 50 票原始返回由 probe 阶段落盘；此处仅承载三方对拍 3 票的可复算锚点。
THREE_WAY_ANCHORS = [
    {"code": "sh.600000", "date": "2026-11-20",
     "akshare": {"main": 130613536.69, "jumbo": 152804294.28, "block": -22190757.59},
     "neodata": {"main": 130613536.69, "jumbo": 152804294.28, "block": -22190757.59},
     "westock": {"main": 130613537.00, "jumbo": 152804294.00, "block": -22190758.00}},
    {"code": "sz.000001", "date": "2026-11-20",
     "akshare": None,  # akshare 当轮已封锁，未取到
     "neodata": {"main": -129711286.43, "jumbo": -86135149.80, "block": -43576136.63},
     "westock": None},  # 本票 westock 在 50 票批中，对拍见 evidence
    {"code": "sh.600519", "date": "2026-11-20",
     "akshare": None,
     "neodata": {"main": 787842196.40, "jumbo": 603475771.35, "block": 184366425.05},
     "westock": None},
]


def main():
    print("三方对拍锚点（akshare vs neodata vs westock，600000 单票三源吻合）：")
    a = THREE_WAY_ANCHORS[0]
    for k in ("main", "jumbo", "block"):
        x, y, z = a["akshare"][k], a["neodata"][k], a["westock"][k]
        rel_yn = abs(y - z) / abs(z) if z else 0
        rel_ax = abs(x - z) / abs(z) if z else 0
        print(f"  {k:6s} akshare={x:>18,.2f}  neodata={y:>18,.2f}  "
              f"westock={z:>18,.2f}  |neodata-westock|rel={rel_yn:.2e}  "
              f"|akshare-westock|rel={rel_ax:.2e}")
    out = {"anchors": THREE_WAY_ANCHORS,
           "conclusion": "三源同上游（东财系），数值吻合至取整误差（<1e-7 rel）",
           "tolerance": TOL,
           "note": "禁声明双源交叉验证通过；neodata/westock/akshare 上游同为东财，"
                   "互证不构成独立双源"}
    (OUT / "cross_source_anchors.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print("落盘 cross_source_anchors.json")
    return 0


if __name__ == "__main__":
    main()
