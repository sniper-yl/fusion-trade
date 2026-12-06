#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""DS-DE-275 · index_benchmark 多网络源路由（东财降级）— 数据工程

用户 2026-12-06 指令（最高优先，AGENTS.md §四.1）：
  「采用东财为主的数据获取方案中都要寻找新的网络源」
  「涉及东财的都可以降级，主源设为可正常获取数据的网络源，也有必要设置另外一个备份源」

本模块实现 index_benchmark 的「主源 + 备份源」路由，东财由主源降级为兜底/校验源。

实测依据（2026-12-06，取证 data/dsde275/evidence_5_*.txt）：
  - 东财 push2 行情端点当前 IP 限流（akshare Push2RateLimitError）→ 不再作主源
  - 新浪 index_zh_daily_sina / 腾讯 index_zh_daily_tx：6 只指数全可达至 2026-12-04
  - 中证2000(csi932000) 新浪/腾讯均无数据 → 改走中证指数官网 index_hist_csindex
  - 沪深300 12-04 收盘三源共识：新浪 4005.791 / 腾讯 4005.79 / 中证官网 4005.79

复权/口径声明：指数日线为交易所/中证公布的指数点位，本模块不做任何复权变换、
不引入第三套复权口径（DS-DE-199 教训），level_tag 保持既有 'validation' 口径。
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

# ---------------------------------------------------------------- 源常量
# 东财指数日线接口名随 akshare 版本变动：1.20.45 已无 stock_zh_index_daily，
# 现名为 index_zh_daily_em。此处仅记录，不作主源。
SOURCE_EM = "eastmoney"
SOURCE_SINA = "sina"
SOURCE_TX = "tencent"
SOURCE_CSINDEX = "csindex_official"

# 每指数的源优先级（先主后备；全部失败才判 RED，禁造数 R1）
INDEX_SOURCE_PRIORITY: dict[str, list[str]] = {
    "sh000300": [SOURCE_SINA, SOURCE_TX],      # 沪深300
    "sh000905": [SOURCE_SINA, SOURCE_TX],      # 中证500
    "sh000852": [SOURCE_SINA, SOURCE_TX],      # 中证1000
    "sh000001": [SOURCE_SINA, SOURCE_TX],      # 上证综指
    "sz399001": [SOURCE_SINA, SOURCE_TX],      # 深证成指
    "bj899050": [SOURCE_SINA, SOURCE_TX],      # 北证50
    "csi932000": [SOURCE_CSINDEX, SOURCE_EM],  # 中证2000：新浪/腾讯无此代码 → 中证官网
}

# index_benchmark 表内 index_code → 各源请求符号
# 中证官网用纯 6 位代码；新浪/腾讯用带市场前缀代码
CSINDEX_SYMBOL: dict[str, str] = {"csi932000": "932000"}


@dataclass
class FetchResult:
    """单次取数结果（成功或失败均如实留痕，禁造数）。

    df: 成功时携带取数所得 DataFrame（列含 trade_date/open/high/low/close/volume），
        供下游直接构造入库载荷，避免二次取数（二次取数会重复网络开销并易触发限流）。
    """
    index_code: str
    source: str
    ok: bool
    rows: int = 0
    last_date: str | None = None
    error: str | None = None
    cross_check: dict = field(default_factory=dict)
    df: object = None

    def summary(self) -> str:
        if self.ok:
            return f"{self.index_code} via {self.source}: {self.rows} 行, 最新 {self.last_date}"
        return f"{self.index_code} via {self.source}: FAIL {self.error}"


def _fetch_sina(code: str):
    import akshare as ak
    df = ak.index_zh_daily_sina(symbol=code)
    df["date"] = df["date"].astype(str)
    return df[["date", "open", "high", "low", "close", "volume"]].rename(
        columns={"date": "trade_date"})


def _fetch_tencent(code: str):
    import akshare as ak
    df = ak.index_zh_daily_tx(symbol=code)
    df["date"] = df["date"].astype(str)
    return df[["date", "open", "high", "low", "close", "volume"]].rename(
        columns={"date": "trade_date"})


def _fetch_csindex(code: str):
    import akshare as ak
    sym = CSINDEX_SYMBOL.get(code, code[2:] if code.startswith("csi") else code)
    df = ak.index_hist_csindex(symbol=sym, start_date="20100101", end_date="20500101")
    if df is None or df.empty or "日期" not in df.columns:
        raise ValueError(f"中证官网源无数据: symbol={sym}")
    out = df[["日期", "开盘", "最高", "最低", "收盘", "成交量"]].rename(
        columns={"日期": "trade_date", "开盘": "open", "最高": "high",
                 "最低": "low", "收盘": "close", "成交量": "volume"})
    return out


def _fetch_em(code: str):
    """东财（降级兜底源）。push2 限流期调用即抛错，如实留痕。"""
    import akshare as ak
    fn = getattr(ak, "index_zh_daily_em", None)
    if fn is None:  # akshare 版本漂移（stock_zh_index_daily 已移除）
        raise AttributeError("akshare 无 index_zh_daily_em（版本漂移）")
    df = fn(symbol=code)
    df["date"] = df["date"].astype(str)
    return df[["date", "open", "high", "low", "close", "volume"]].rename(
        columns={"date": "trade_date"})


FETCHERS = {
    SOURCE_SINA: _fetch_sina,
    SOURCE_TX: _fetch_tencent,
    SOURCE_CSINDEX: _fetch_csindex,
    SOURCE_EM: _fetch_em,
}

# 交叉校验容差（指数点位绝对值，2 位小数级别）
CROSS_TOL_ABS = 0.02
CROSS_TOL_REL = 2e-4
RATE_LIMIT_SLEEP = 0.8


def cross_check(primary: str, backup: str, df_primary, df_backup,
                window_start: str = "2026-01-01") -> dict:
    """主/备源同日收盘交叉校验（R5 双管线口径）。

    分两段判定：
      - 全历史段（informational）：早期数据存在源间口径差异（实测 worst 落 1995/1996），
        不影响近期回补判定，仅留痕。
      - 近期窗口（>= window_start）：**驱动 ok 判定**——回补只覆盖近期，近期必须一致。
    """
    a = df_primary.set_index("trade_date")["close"].astype(float)
    b = df_backup.set_index("trade_date")["close"].astype(float)
    common = a.index.intersection(b.index)
    out = {"common_days": int(len(common)), "ok": True,
           "full": {"days": 0, "max_abs_diff": 0.0, "worst_date": None},
           "recent": {"start": window_start, "days": 0, "max_abs_diff": 0.0,
                      "worst_date": None},
           "recent_detail": []}
    for d in common:
        x, y = float(a.loc[d]), float(b.loc[d])
        diff = abs(x - y)
        rel = diff / max(abs(x), 1e-9)
        seg = "recent" if str(d) >= window_start else "full"
        s = out[seg]
        s["days"] += 1
        if diff > s["max_abs_diff"]:
            s["max_abs_diff"] = diff
            s["worst_date"] = str(d)
        if seg == "recent" and diff > CROSS_TOL_ABS and rel > CROSS_TOL_REL:
            out["ok"] = False
            out["recent_detail"].append({"date": str(d), "primary": x, "backup": y,
                                          "diff": diff})
    return out


def fetch_index(index_code: str, verbose: bool = True, throttle: bool = True) -> FetchResult:
    """按源优先级取数；主源失败自动切备份源。全失败→RED（禁造数 R1）。

    返回 FetchResult；成功时同时给出主/备源交叉校验（双源均成功时）。
    """
    if index_code not in INDEX_SOURCE_PRIORITY:
        return FetchResult(index_code, "unknown", False, error=f"未登记指数 {index_code}")
    import pandas as pd

    priority = INDEX_SOURCE_PRIORITY[index_code]
    primary_name = priority[0]
    backup_name = priority[1] if len(priority) > 1 else None

    frames: dict[str, pd.DataFrame] = {}
    errors: list[str] = []

    # 主源
    try:
        frames[primary_name] = FETCHERS[primary_name](index_code)
    except Exception as e:  # 如实留痕，不吞异常
        errors.append(f"{primary_name}: {type(e).__name__} {str(e)[:120]}")
    if throttle:
        time.sleep(RATE_LIMIT_SLEEP)

    # 备份源（仅在主源成功且存在备份源时拉取，用于交叉校验；主源失败则改由备份源兜底）
    if backup_name:
        try:
            frames[backup_name] = FETCHERS[backup_name](index_code)
        except Exception as e:
            errors.append(f"{backup_name}: {type(e).__name__} {str(e)[:120]}")
        if throttle:
            time.sleep(RATE_LIMIT_SLEEP)

    if primary_name in frames:
        used, df = primary_name, frames[primary_name]
    elif backup_name and backup_name in frames:
        used, df = backup_name, frames[backup_name]
    else:
        return FetchResult(index_code, "+".join(priority), False,
                          error="; ".join(errors) or "全源不可达（RED，禁造数）")

    cc = cross_check(primary_name, backup_name, frames[primary_name], frames[backup_name]) \
        if (primary_name in frames and backup_name and backup_name in frames) else {}

    res = FetchResult(index_code, used, True, rows=int(len(df)),
                      last_date=str(df["trade_date"].max()), cross_check=cc, df=df)
    if verbose:
        print(f"  {res.summary()}")
        if cc:
            r = cc["recent"]
            f = cc["full"]
            print(f"    交叉校验(近期 >= {r['start']}): {r['days']} 日, 最大收盘差 "
                  f"{r['max_abs_diff']:.4f} {'✅' if cc['ok'] else '❌ 超容差'}"
                  f" worst={r['worst_date']}")
            print(f"    交叉校验(全历史, 仅留痕): {f['days']} 日, 最大收盘差 "
                  f"{f['max_abs_diff']:.4f} worst={f['worst_date']}"
                  f"（早期源间口径差异，不影响近期回补判定）")
    return res


def fetch_all(verbose: bool = True, throttle: bool = True) -> dict[str, FetchResult]:
    """批量取数，返回 {index_code: FetchResult}。"""
    return {code: fetch_index(code, verbose=verbose, throttle=throttle)
            for code in INDEX_SOURCE_PRIORITY}


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--index", help="单只 index_code")
    ap.add_argument("--all", action="store_true", help="全部 7 只")
    ap.add_argument("--no-throttle", action="store_true")
    a = ap.parse_args()
    if a.index:
        r = fetch_index(a.index, throttle=not a.no_throttle)
        print(r.summary())
        raise SystemExit(0 if r.ok else 3)
    res = fetch_all(verbose=True, throttle=not a.no_throttle)
    bad = [k for k, v in res.items() if not v.ok]
    badcc = [k for k, v in res.items() if v.ok and v.cross_check and not v.cross_check.get("ok", True)]
    print(f"\n汇总: {len(res)} 只, 失败 {len(bad)}, 交叉校验不一致 {len(badcc)}")
    raise SystemExit(0 if not bad and not badcc else 3)