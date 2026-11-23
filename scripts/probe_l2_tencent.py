#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""DS-DEV-008 L2 腾讯分时真实抓取留证（只读，零写库）。

用途：验收①「腾讯 L2 分时抓取+解析真实可用（提供实测响应片段与点数）」。
同时跑 N-5 哨兵，记录当前墙钟下哨兵判定（收盘后应为 post_close 显式态）。

用法：
    python scripts/probe_l2_tencent.py > data/ds-dev008/l2_probe.json
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, _ROOT)

import requests

from src.data.realtime.minute import (
    L2FreshnessSentinel, TencentMinuteParser, TENCENT_MINUTE_URL,
    is_l2_supported, l2_scope_reason, normalize_code,
)

# 验收范围：沪主板 + 深主板（已实测）+ 创业/科创（应被判范围外）
PROBE_CODES = [
    "sh600000",   # 沪主板（ar037 实测 267 点）
    "sz000001",   # 深主板（ar037 实测 267 点）
    "sz300750",   # 创业板 → 应判范围外
    "sh688981",   # 科创板 → 应判范围外
]


def fetch(code: str) -> dict:
    url = TENCENT_MINUTE_URL.format(code=normalize_code(code))
    t0 = datetime.now()
    out = {"code": code, "normalized": normalize_code(code), "url": url,
           "probe_at": t0.strftime("%Y-%m-%d %H:%M:%S"),
           "l2_supported": is_l2_supported(code)}
    if not out["l2_supported"]:
        out["scope_reason"] = l2_scope_reason(code)
        out["action"] = "范围外，按 DS-AR-037 走盘后兜底（未发请求）"
        return out
    try:
        import time as _t
        s = _t.perf_counter()
        sess = requests.Session()
        sess.trust_env = False              # DS-AR-006 §1.3 铁律
        resp = sess.get(url, timeout=5)
        out["http"] = resp.status_code
        out["latency_ms"] = round((_t.perf_counter() - s) * 1000, 1)
        raw = resp.text
        out["raw_head"] = raw[:400]          # 实测响应片段（验收①要求）
        series = TencentMinuteParser.parse(raw, code)
        out["n_points"] = series.n_points
        out["date"] = series.date
        out["first"] = series.points[0].hhmm if series.points else None
        out["last"] = series.points[-1].hhmm if series.points else None
        out["parse_source"] = series.source
        out["degraded_reason"] = series.degraded_reason
        # N-5 哨兵（当前墙钟）
        sent = L2FreshnessSentinel().check(series, t0)
        out["sentinel"] = {
            "state": sent.state, "stalled": sent.stalled, "lag_ticks": sent.lag_ticks,
            "in_trading_session": sent.in_trading_session, "in_grace": sent.in_grace,
            "reason": sent.reason, "source_label": sent.source_label,
        }
    except Exception as e:                   # noqa: BLE001
        out["error"] = f"{type(e).__name__}: {e}"
    return out


def main():
    res = {
        "task": "DS-DEV-008 L2 腾讯分时真实抓取留证",
        "executed_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "trading_session": L2FreshnessSentinel.effective_trading_minute(datetime.now()) is not None,
        "single_source_note": "L2 仅腾讯单源，未经第二源交叉验证，禁称双源（PM-088 系统线口径）",
        "items": [fetch(c) for c in PROBE_CODES],
    }
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()