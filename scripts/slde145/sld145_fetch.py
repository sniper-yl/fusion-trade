#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""龙虎榜席位历史回补 · 取数 + 解析 + rank 定序（批次 C-1 单）。

派单 §四 规格逐条：
  1. 按日整市场取买/卖两榜全页；并发 ≤3、每 worker 逐请求间隔 ≥0.25s；遇限流（success=false 且
     message 含 limit）立即转为串行并登记 throttled。
  2. 静默空响应不得当合法：success=true 但 result 为空 → 有界重试（3 次退避）；
     有界重试仍空 → 抛 FetchError，交上层登记缺口日，**禁止**写成 0 行「对账通过」。
     （attempt-1 2026-01-05 即因此被判缺口：接口实际有数据却返回空页，0==0 被误判 reconcile_ok。）
  3. 分组定 rank 按 (code, reason, direction) 分组，组内金额降序、NULL 沉底，取前 5；同组 >5 计 rank_overflow。
  4. 伪码：码 0 为机构专用聚合 → S0/institution 保留；已知伪码集内码 → uid=NULL 但行保留；
     新发现伪码由上层登记后处理，这里只上报、不丢行。
"""
from __future__ import annotations

import json
import re
import threading
import time
from datetime import date, timedelta
from pathlib import Path

import requests

from sld145_common import (INST_AGG_CODE, NORTHBOUND_NAMES, PSEUDO_CODES,
                           SEAT_HISTORY)

API_URL = "https://datacenter-web.eastmoney.com/api/data/v1/get"
HEADERS = {
    "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
                  "(KHTML, like Gecko) Chrome/126.0 Safari/537.36",
    "Referer": "https://data.eastmoney.com/",
    "Accept": "application/json, text/plain, */*",
}
REPORT = {
    "buy": "RPT_BILLBOARD_DAILYDETAILSBUY",
    "sell": "RPT_BILLBOARD_DAILYDETAILSSELL",
}
PAGE_SIZE = 500
SPACING = 0.25            # 每请求最小间隔（秒）
EMPTY_RETRIES = 3         # 静默空响应的有界重试次数
BACKOFF = (5, 15, 45)     # 失败退避（派单 §四.4）

CODE_RE = re.compile(r"^(sh\.(60\d{4}|68[89]\d{3})|sz\.(00\d{4}|30\d{4}))$")


class FetchError(RuntimeError):
    pass


class Fetcher:
    """带节流、限流降级、静默空响应有界重试的取数器。"""

    def __init__(self):
        self._lock = threading.Lock()
        self._last = 0.0
        self.requests = 0
        self.throttled = 0
        self.empty_retries = 0
        self.serial = False       # 触发限流后转串行

    def _throttle(self):
        with self._lock:
            wait = SPACING - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def _get(self, params: dict) -> dict:
        self._throttle()
        r = requests.get(API_URL, params=params, headers=HEADERS, timeout=30)
        with self._lock:
            self.requests += 1
        if r.status_code != 200:
            raise FetchError(f"http{r.status_code}")
        j = r.json()
        if j.get("success") is False and "limit" in str(j.get("message", "")).lower():
            with self._lock:
                self.throttled += 1
                self.serial = True
            raise FetchError("rate_limited")
        return j

    def _get_with_retry(self, params: dict) -> dict:
        last = None
        for attempt in range(3):
            try:
                return self._get(params)
            except FetchError as e:
                last = e
                if "rate_limited" in str(e):
                    raise
                time.sleep(1.0 * (attempt + 1))
        raise FetchError(str(last))

    def fetch_day(self, trade_date: str, direction: str) -> tuple[list[dict], dict]:
        """取一方向全部页。返回 (原始记录列表, 本方向元数据)。

        元数据记请求数/页数/接口自报 count，供批末与一手证据对拍。
        """
        out: list[dict] = []
        pages_n = 0
        api_count = None
        page = 1
        while True:
            params = {"reportName": REPORT[direction], "columns": "ALL",
                      "filter": f"(TRADE_DATE='{trade_date}')", "pageNumber": page,
                      "pageSize": PAGE_SIZE, "source": "WEB", "client": "WEB"}
            j = self._get_with_retry(params)
            res = j.get("result") or {}
            data = res.get("data") or []
            pages_n = res.get("pages") or pages_n
            api_count = res.get("count", api_count)
            if not data and j.get("success") is not False:
                # 静默空页：有界重试；仍空则失败（交缺口清单），不得当合法的 0 行
                for k in range(EMPTY_RETRIES):
                    time.sleep(BACKOFF[min(k, len(BACKOFF) - 1)])
                    j = self._get_with_retry(params)
                    res = j.get("result") or {}
                    data = res.get("data") or []
                    with self._lock:
                        self.empty_retries += 1
                    if data:
                        break
                if not data:
                    raise FetchError(f"silent_empty {trade_date} {direction} p{page}")
            out.extend(data)
            if page >= (pages_n or 1):
                break
            page += 1
        return out, {"requests_pages": page, "pages": pages_n, "api_count": api_count,
                     "rows": len(out)}


def em_code_to_std(secucode: str | None, code: str | None) -> str | None:
    """东财 SECUCODE（如 600xxx.SH）/SECURITY_CODE → 标准码 sh.600xxx / sz.000xxx。"""
    sc = (secucode or "").upper()
    m = re.match(r"^(\d{6})\.(SH|SZ)$", sc)
    if m:
        std = ("sh." if m.group(2) == "SH" else "sz.") + m.group(1)
        return std if CODE_RE.match(std) else None
    c = str(code or "")
    if re.match(r"^(60\d{4}|68[89]\d{3})$", c):
        return "sh." + c
    if re.match(r"^(00\d{4}|30\d{4})$", c):
        return "sz." + c
    return None


def seat_uid_of(dept: str, pseudo: set[str] = PSEUDO_CODES) -> tuple[str | None, str]:
    """CAVEAT-1 首段无后缀：S<code>，机构聚合码 0 → S0。返回 (uid, 分类)。"""
    if dept == INST_AGG_CODE:
        return "S0", "agg"
    if not dept:
        return None, "empty"
    if dept in pseudo:
        return None, "pseudo"
    return "S" + dept, "normal"


def seat_type_of(seat_name: str, dept: str, uid: str | None) -> str:
    if uid == "S0":
        return "institution"
    if seat_name in NORTHBOUND_NAMES:
        return "northbound"
    if "证券" in seat_name and ("营业部" in seat_name or "分公司" in seat_name
                                or seat_name.endswith("总部")):
        return "brokerage"
    return "other"


def as_of_for(trade_date: str, calendar: list[str]) -> str:
    """as_of = 次一交易日（纯日历推演，无未来行情值参与；最新日以日历 +1 天兜底）。"""
    i = calendar.index(trade_date) if trade_date in calendar else -1
    if i >= 0 and i + 1 < len(calendar):
        return calendar[i + 1]
    return (date.fromisoformat(trade_date) + timedelta(days=1)).isoformat()


def build_rows(trade_date: str, as_of: str, raw_by_dir: dict[str, list[dict]],
               counters: dict, unseen_pseudo: dict) -> list[tuple]:
    """按 (code, reason, direction) 分组定 rank，产出 seat_history 行元组（列序对齐 COLS）。"""
    rows: list[tuple] = []
    for direction in ("buy", "sell"):
        recs = raw_by_dir.get(direction, [])
        counters["raw_" + direction] += len(recs)
        groups: dict[tuple[str, str], list[dict]] = {}
        for rec in recs:
            std = em_code_to_std(rec.get("SECUCODE"), rec.get("SECURITY_CODE"))
            if not std:
                counters["out_domain"] += 1
                continue
            reason = (rec.get("EXPLANATION") or "").strip()
            if not reason:
                counters["no_reason"] += 1
                continue
            groups.setdefault((std, reason), []).append(rec)
        amt_key = "BUY" if direction == "buy" else "SELL"
        for (code, reason), members in groups.items():
            members.sort(key=lambda r: (r.get(amt_key) is None, -(r.get(amt_key) or 0.0)))
            for idx, rec in enumerate(members, 1):
                if idx > 5:
                    counters["rank_overflow"] += 1
                    continue
                seat_name = (rec.get("OPERATEDEPT_NAME") or "").strip()
                if not seat_name:
                    counters["empty_seat_name"] += 1
                    continue
                dept = str(rec.get("OPERATEDEPT_CODE") or "").strip()
                uid, cls = seat_uid_of(dept)
                counters["uid_" + cls] += 1
                if cls == "pseudo":
                    unseen_pseudo[dept] = unseen_pseudo.get(dept, 0) + 1
                stype = seat_type_of(seat_name, dept, uid)
                counters["type_" + stype] += 1
                buy, sell = rec.get("BUY"), rec.get("SELL")
                net = rec.get("NET")
                if net is None:
                    net = (buy or 0.0) - (sell or 0.0)
                rows.append((code, trade_date, reason, direction, idx, seat_name,
                             dept or None, uid, stype, buy, sell, net, None, None, as_of,
                             "eastmoney", "post_close", "single_source_official", "advice"))
    return rows


def upsert_sql(cols: list[str]) -> str:
    """幂等 upsert：逐列 SET col=excluded.col（CAVEAT-3，禁 excluded.* 简写）。"""
    pk = ["code", "trade_date", "reason", "direction", "rank"]
    set_clause = ", ".join(f"{c}=excluded.{c}" for c in cols if c not in pk)
    return (f"INSERT INTO {SEAT_HISTORY} ({', '.join(cols)}) "
            f"VALUES ({', '.join('?' * len(cols))}) "
            f"ON CONFLICT(code, trade_date, reason, direction, rank) DO UPDATE SET {set_clause}")


def dump_jsonl(path: Path, rec: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")