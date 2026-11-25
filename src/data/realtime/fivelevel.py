"""L3 五档盘口采集适配器（DS-DE-136 承接 DS-AR-059 追加项A/B）。

主源优先级（AR-059 追加项B 裁定）：**腾讯 > 新浪 > 通达信本地**，东财仅兜底（一档，反爬不作主源）。

每源解析五档并填充 `src.data.realtime.quote.StockQuote`（权威数据结构，块A已扩五档）。
- 缺档（该源不提供/解析失败）→ 该档 price 填 0.0、volume 填 0（R1 不臆测补全）
- sanity 自检：bid 档序递减、ask 档序递增、bid1 <= ask1；不满足记异常不静默入库
- R5 来源可追溯：每条结果标 `source`，单源不冒充双源（PM-088 禁写"双源交叉验证通过"）
- 限速合规：调用方控制 QPS（腾讯~30/s、新浪~20/s 上限内留裕量），本模块单次请求不 sleep

三源实测（DS-DE-136 dry-run，浦发 600000 三源逐档一致）：
  腾讯 qt.gtimg.cn     88 字段，买五档 9/11/13/15/17 价 + 10/12/14/16/18 量；卖五档 19/21/23/25/27 价 + 20/22/24/26/28 量
  新浪 hq.sinajs.cn    34 字段 GBK，买五档 11/13/15/17/19 价 + 10/12/14/16/18 量；卖五档 21/23/25/27/29 价 + 20/22/24/26/28 量（量按股）
  通达信 tdx-connector BspInfo[] 每元素 {BuyP,BuyV,SellP,SellV}，按档位序映射（量按手）
量单位：腾讯/tdx 按手，新浪按股——本模块统一标注 `volume_unit`，不擅自换算（R1）。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from .quote import StockQuote


@dataclass
class FiveLevelResult:
    """单票五档采集结果（含来源与 sanity 状态，R5 可追溯）。"""
    quote: Optional[StockQuote] = None
    vendor: str = ""                       # tencent / sina / tdx / eastmoney
    ok: bool = False
    volume_unit: str = "hand"              # hand(手) / share(股)
    sanity_pass: bool = False
    sanity_violations: List[str] = field(default_factory=list)
    error: str = ""


# ----------------------------------------------------------------------
# sanity 自检（档序递减/递增 + bid1<=ask1）
# ----------------------------------------------------------------------
def check_five_level_sanity(q: StockQuote) -> Tuple[bool, List[str]]:
    """五档档序 sanity 断言。返回 (是否全部通过, 违规明细列表)。

    仅对 price>0 的档位参与档序比较（0 = 缺档，跳过，不参与、不算违规）。
    规则：
      买档价格递减：bid1 >= bid2 >= ... >= bid5（>0 的相邻档）
      卖档价格递增：ask1 <= ask2 <= ... <= ask5（>0 的相邻档）
      买一 <= 卖一：bid1 <= ask1（两者均 >0 时）
    """
    v: List[str] = []
    bids = [q.bid1_price, q.bid2_price, q.bid3_price, q.bid4_price, q.bid5_price]
    asks = [q.ask1_price, q.ask2_price, q.ask3_price, q.ask4_price, q.ask5_price]

    # 买档递减
    prev = 0.0
    for i, p in enumerate(bids, start=1):
        if p <= 0:
            continue
        if prev > 0 and p > prev + 1e-9:
            v.append(f"bid{i}={p} > bid{i-1}={prev}（买档应递减）")
        prev = p
    # 卖档递增
    prev = 0.0
    for i, p in enumerate(asks, start=1):
        if p <= 0:
            continue
        if prev > 0 and p < prev - 1e-9:
            v.append(f"ask{i}={p} < ask{i-1}={prev}（卖档应递增）")
        prev = p
    # bid1 <= ask1
    if q.bid1_price > 0 and q.ask1_price > 0 and q.bid1_price > q.ask1_price + 1e-9:
        v.append(f"bid1={q.bid1_price} > ask1={q.ask1_price}（买一应<=卖一）")

    return (len(v) == 0), v


# ----------------------------------------------------------------------
# 腾讯（主源，优先级 1）
# ----------------------------------------------------------------------
# 腾讯 qt.gtimg.cn 字段按 `~` 切分（88 字段），固定位置取——上游加列会静默错位，
# 故解析加边界校验 + 字段数下限断言（>=30 才视为有效五档响应）。
def parse_tencent_five_level(response_text: str, want_code: str = "") -> List[FiveLevelResult]:
    """解析腾讯 qt.gtimg.cn 五档。返回每票一个 FiveLevelResult。"""
    out: List[FiveLevelResult] = []
    for m in re.finditer(r'v_(?:sh|sz|bj)?(\w+)="([^"]+)"', response_text):
        raw_code, data = m.group(1), m.group(2)
        if want_code and raw_code not in want_code and want_code.split(".")[-1] not in raw_code:
            continue
        f = data.split("~")
        res = FiveLevelResult(vendor="tencent", volume_unit="hand")
        if len(f) < 30:
            res.error = f"腾讯字段数不足({len(f)}<30)，无法定位五档（防错位）"
            out.append(res)
            continue
        try:
            # 买五档：价 9/11/13/15/17，量 10/12/14/16/18
            # 卖五档：价 19/21/23/25/27，量 20/22/24/26/28
            def _p(i):
                return float(f[i]) if f[i] not in ("", "-") else 0.0

            def _v(i):
                return int(float(f[i])) if f[i] not in ("", "-") else 0

            q = StockQuote(
                code=raw_code,
                name=f[1] if len(f) > 1 else "",
                price=_p(3),
                open=_p(5),
                high=_p(33) if len(f) > 33 else 0.0,
                low=_p(34) if len(f) > 34 else 0.0,
                prev_close=_p(4),
                volume=_v(36) if len(f) > 36 else 0,
                amount=_p(37) if len(f) > 37 else 0.0,
                bid1_price=_p(9), bid1_volume=_v(10),
                bid2_price=_p(11), bid2_volume=_v(12),
                bid3_price=_p(13), bid3_volume=_v(14),
                bid4_price=_p(15), bid4_volume=_v(16),
                bid5_price=_p(17), bid5_volume=_v(18),
                ask1_price=_p(19), ask1_volume=_v(20),
                ask2_price=_p(21), ask2_volume=_v(22),
                ask3_price=_p(23), ask3_volume=_v(24),
                ask4_price=_p(25), ask4_volume=_v(26),
                ask5_price=_p(27), ask5_volume=_v(28),
                timestamp=f[30] if len(f) > 30 else "",
                source="realtime",
            )
            res.quote = q
            res.sanity_pass, res.sanity_violations = check_five_level_sanity(q)
            res.ok = True
        except (ValueError, IndexError) as e:
            res.error = f"腾讯解析异常: {e}"
        out.append(res)
    return out


# ----------------------------------------------------------------------
# 新浪（次源，优先级 2）
# ----------------------------------------------------------------------
def parse_sina_five_level(response_text: str, want_code: str = "") -> List[FiveLevelResult]:
    """解析新浪 hq.sinajs.cn 五档（GBK 已解码文本）。量按股（volume_unit=share）。"""
    out: List[FiveLevelResult] = []
    for m in re.finditer(r'hq_str_(?:sh|sz|bj)?(\w+)="([^"]+)"', response_text):
        raw_code, data = m.group(1), m.group(2)
        if want_code and want_code.split(".")[-1] not in raw_code:
            continue
        f = data.split(",")
        res = FiveLevelResult(vendor="sina", volume_unit="share")
        if len(f) < 32:
            res.error = f"新浪字段数不足({len(f)}<32)，无法定位五档"
            out.append(res)
            continue
        try:
            def _p(i):
                return float(f[i]) if f[i] not in ("", "-") else 0.0

            def _v(i):
                return int(float(f[i])) if f[i] not in ("", "-") else 0

            q = StockQuote(
                code=raw_code,
                name=f[0],
                price=_p(3),
                open=_p(1),
                high=_p(4),
                low=_p(5),
                prev_close=_p(2),
                volume=_v(8),
                amount=_p(9),
                bid1_price=_p(11), bid1_volume=_v(10),
                bid2_price=_p(13), bid2_volume=_v(12),
                bid3_price=_p(15), bid3_volume=_v(14),
                bid4_price=_p(17), bid4_volume=_v(16),
                bid5_price=_p(19), bid5_volume=_v(18),
                ask1_price=_p(21), ask1_volume=_v(20),
                ask2_price=_p(23), ask2_volume=_v(22),
                ask3_price=_p(25), ask3_volume=_v(24),
                ask4_price=_p(27), ask4_volume=_v(26),
                ask5_price=_p(29), ask5_volume=_v(28),
                timestamp=f"{f[30]} {f[31]}".strip(),
                source="realtime",
            )
            res.quote = q
            res.sanity_pass, res.sanity_violations = check_five_level_sanity(q)
            res.ok = True
        except (ValueError, IndexError) as e:
            res.error = f"新浪解析异常: {e}"
        out.append(res)
    return out


# ----------------------------------------------------------------------
# 通达信本地（第三源）
# ----------------------------------------------------------------------
def parse_tdx_five_level(tdx_payload: dict, code: str) -> FiveLevelResult:
    """解析通达信 tdx-connector tdx_quotes 的 BspInfo[] 五档。

    tdx_payload 形如：
      {"BaseInfo":{"Code":"600000","Name":"浦发银行",...},
       "BspInfo":[{"BuyP":10.86,"BuyV":"493","SellP":10.87,"SellV":"1439"}, ...共5档]}
    BspInfo 每元素同档的买/卖；按数组序即档位序（第0元素=一档）。量按手（volume_unit=hand）。
    """
    res = FiveLevelResult(vendor="tdx", volume_unit="hand")
    bsp = tdx_payload.get("BspInfo") or []
    if not bsp:
        res.error = "tdx BspInfo 为空（无盘口数据）"
        return res
    base = tdx_payload.get("BaseInfo") or {}
    hq = tdx_payload.get("HQInfo") or {}

    def _f(x, d=0.0):
        try:
            v = float(x)
            return v
        except (TypeError, ValueError):
            return d

    def _i(x, d=0):
        try:
            return int(float(x))
        except (TypeError, ValueError):
            return d

    # 前 5 档；不足 5 档的位补 0（R1 不臆测）
    lvl = []
    for i in range(5):
        lvl.append(bsp[i] if i < len(bsp) else None)
    q = StockQuote(
        code=code,
        name=base.get("Name", ""),
        price=_f(hq.get("Now")),
        open=_f(hq.get("Open")),
        high=_f(hq.get("MaxP")),
        low=_f(hq.get("MinP")),
        prev_close=_f(hq.get("Close")),  # tdx Close=昨收
        volume=_i(hq.get("Volume")),
        amount=_f(hq.get("Amount")),
        bid1_price=_f(lvl[0].get("BuyP")) if lvl[0] else 0.0,
        bid1_volume=_i(lvl[0].get("BuyV")) if lvl[0] else 0,
        bid2_price=_f(lvl[1].get("BuyP")) if lvl[1] else 0.0,
        bid2_volume=_i(lvl[1].get("BuyV")) if lvl[1] else 0,
        bid3_price=_f(lvl[2].get("BuyP")) if lvl[2] else 0.0,
        bid3_volume=_i(lvl[2].get("BuyV")) if lvl[2] else 0,
        bid4_price=_f(lvl[3].get("BuyP")) if lvl[3] else 0.0,
        bid4_volume=_i(lvl[3].get("BuyV")) if lvl[3] else 0,
        bid5_price=_f(lvl[4].get("BuyP")) if lvl[4] else 0.0,
        bid5_volume=_i(lvl[4].get("BuyV")) if lvl[4] else 0,
        ask1_price=_f(lvl[0].get("SellP")) if lvl[0] else 0.0,
        ask1_volume=_i(lvl[0].get("SellV")) if lvl[0] else 0,
        ask2_price=_f(lvl[1].get("SellP")) if lvl[1] else 0.0,
        ask2_volume=_i(lvl[1].get("SellV")) if lvl[1] else 0,
        ask3_price=_f(lvl[2].get("SellP")) if lvl[2] else 0.0,
        ask3_volume=_i(lvl[2].get("SellV")) if lvl[2] else 0,
        ask4_price=_f(lvl[3].get("SellP")) if lvl[3] else 0.0,
        ask4_volume=_i(lvl[3].get("SellV")) if lvl[3] else 0,
        ask5_price=_f(lvl[4].get("SellP")) if lvl[4] else 0.0,
        ask5_volume=_i(lvl[4].get("SellV")) if lvl[4] else 0,
        timestamp=f"{hq.get('HQDate','')} {hq.get('HQTime','')}".strip(),
        source="realtime",
    )
    res.quote = q
    res.sanity_pass, res.sanity_violations = check_five_level_sanity(q)
    res.ok = True
    return res


# ----------------------------------------------------------------------
# 采集入口：按主源优先级取首个可用源（腾讯 > 新浪 > 通达信）
# ----------------------------------------------------------------------
def fetch_five_level(codes: List[str], fetchers: dict) -> dict:
    """按主源优先级为每票取五档。

    fetchers: {"tencent": fn(codes)->(text, ok), "sina": fn(codes)->(text, ok), "tdx": fn(code)->(payload, ok)}
    返回 {code: FiveLevelResult}，记录实际命中的 vendor（R5 单源不冒充双源）。
    某源失败/解析空 → 降级到下一源；全部失败 → 该票 result.ok=False（N-5 降级，缺档填0由调用方处理）。
    """
    results: dict = {}

    # 腾讯（批量）
    if "tencent" in fetchers:
        try:
            text, ok = fetchers["tencent"](codes)
            if ok:
                for r in parse_tencent_five_level(text):
                    if r.quote:
                        results[r.quote.code] = r
        except Exception as e:  # noqa: BLE001
            pass

    # 新浪（批量）——补腾讯未命中的
    sina_need = [c for c in codes if c not in results]
    if sina_need and "sina" in fetchers:
        try:
            text, ok = fetchers["sina"](sina_need)
            if ok:
                for r in parse_sina_five_level(text):
                    if r.quote:
                        results[r.quote.code] = r
        except Exception:  # noqa: BLE001
            pass

    # 通达信（逐票）——补前两源未命中的
    tdx_need = [c for c in codes if c not in results]
    if tdx_need and "tdx" in fetchers:
        for c in tdx_need:
            try:
                payload, ok = fetchers["tdx"](c)
                if ok:
                    r = parse_tdx_five_level(payload, c)
                    if r.quote:
                        results[c] = r
            except Exception:  # noqa: BLE001
                pass

    # 未命中任何源的票 → 失败结果（N-5 降级，调用方决定填0或标记）
    for c in codes:
        if c not in results:
            results[c] = FiveLevelResult(vendor="", ok=False,
                                         error="三源均未取得五档（N-5 降级）")
    return results
