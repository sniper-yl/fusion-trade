"""P1-3 universe 装载 ETL 主模块。

阶段依赖顺序（对应派单必办 1-7）：
  calendar → daily(OHLCV) → [meta, share 可并行] → market_cap → snapshot
  daily_adjfactor / fill 为独立后台增强，不阻塞交付。

红线约束：
  R1 造数：缺失字段（circulating_mv / adj_factor / 股本）一律留 NULL，绝不填充/插值/倒推。
           唯一例外：依《裁定-阶段1-复权因子1.0边界》，adj_factor = 1.0 属「无调整的确定性派生」
           （查询成功+确实零事件 / 上市至首次除权前段），不是造数；查询失败一律留 NULL + 登清单。
  R4/R5 口径单点：circulating_mv 仅由 daily_market_cap 派生，输入为 stock_daily.close 原始价；
                  本模块不含任何 adj_factor 引用（见 stage_market_cap）。
  C7 来源标签：每个阶段落 source_tag；data_source_registry 标实际覆盖起止。
  C8 依赖：akshare 已在 requirements，无需新增。
"""
import os
import sys
import bisect
import datetime
import time
import threading
import pandas as pd
from collections import defaultdict

try:
    from . import universe_store as us
    from . import storage
    from .sources import tdx_source, baostock_source
    from . import cleaning
    from . import load_guard
    from .bulk_baostock import (
        bao_session, fetch_adj_factor_events, fetch_stock_basic, fetch_isst_daily,
        AdjFactorFetchError,
    )
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data import universe_store as us
    from src.data import storage
    from src.data.sources import tdx_source, baostock_source
    from src.data import cleaning
    from src.data import load_guard
    from src.data.bulk_baostock import (
        bao_session, fetch_adj_factor_events, fetch_stock_basic, fetch_isst_daily,
        AdjFactorFetchError,
    )

import akshare as ak

DB_PATH = "data/fusiontrader.db"
START = "2010-01-01"   # DS-DE-008 A2 变更（PM-029 / 用户 14:15 选B）：对齐交易日历起点 2010-01-04，前扩至 2010-01-01
END = "2026-12-31"     # DS-DE-008 A2: 读取本地 .day 全历史，不丢失任何数据
CAL_START = "2010-01-01"  # DS-DE-008 A1: 交易日历扩至 2010
CAL_END = "2026-12-31"    # DS-DE-008 A1: 覆盖至今
CAL_END_COMPACT = CAL_END.replace("-", "")  # akshare cninfo 接口要求 YYYYMMDD
MV_LOW = 30e8       # 30 亿
MV_HIGH = 200e8     # 200 亿
NEW_LISTING_TRADING_DAYS = 250  # 上市不足 250 交易日（量化实践口径，见派单必办口径）
LIQ_LOOKBACK = 252  # 流动性回看交易日
LIQ_BOTTOM_PCT = 0.10  # 后 10% 剔除
RULE_VERSION = "cs_mv_30e_200e_hs_v1"
META_FLUSH = 50  # meta 批量落库/断点间隔（小批量，配合分批硬超时重跑）


# ---------------- Baostock 可达性守卫（登录会挂起，用线程超时避免阻塞全进程） ----------------
_BS_OK = None
def baostock_ok(timeout=60, retries=2, gap=20):
    """返回 Baostock 是否可达；login 可能挂起/被限流，用线程 + join(timeout) 兜底并多次重试。
    结果缓存。Baostock 限流时 login 可能耗时 20-40s，故 timeout 取 60s、最多试 2 次。"""
    global _BS_OK
    if _BS_OK is not None:
        return _BS_OK
    res = {}

    def _probe():
        try:
            import baostock as bs
            lg = bs.login()
            res["v"] = (lg.error_code == "0")
            try:
                bs.logout()
            except Exception:
                pass
        except Exception:
            res["v"] = False

    for attempt in range(retries):
        res.clear()
        th = threading.Thread(target=_probe, daemon=True)
        th.start()
        th.join(timeout)
        if res.get("v"):
            _BS_OK = True
            return True
        if attempt < retries - 1:
            time.sleep(gap)
    _BS_OK = False
    return False


# ---------------- 候选池（权威列表，不预筛市值、不枚举 TDX 文件名） ----------------
def get_authoritative_a_list(day=None, use_cache=True):
    """返回沪深 A 股权威列表（akshare stock_zh_a_spot_em，东财路径），纯 A 股、无市值预筛。
    返回 list[(prefixed_code, plain_code, exchange)]。MVP 仅 sh+sz，排除 bj（北交所）。
    说明：本环境 Baostock 临时不可达、akshare stock_info_a_code_name 访问 bse.cn 被代理拦截，
    故改用 akshare 东财全 A 列表作权威池（仅取代码，不取市值，无前视）；
    该源为产品规范 3.1.1 已列「可选扩展数据源」，属 C8 授权范围内。列表缓存到本地避免重复拉取。"""
    cache = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                        "data", ".a_list_cache.txt")
    if use_cache and os.path.exists(cache):
        out = []
        with open(cache, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                pref, plain, ex = line.split("\t")
                out.append((pref, plain, ex))
        if out:
            return out
    df = ak.stock_zh_a_spot_em()
    out = []
    for _, r in df.iterrows():
        plain = str(r["代码"]).strip()
        if len(plain) != 6 or not plain.isdigit():
            continue
        # 沪深 A 股：sh 以 6 开头；sz 以 0/3 开头且排除 399 指数
        if plain[0] == "6":
            out.append(("sh." + plain, plain, "sh"))
        elif plain[0] in ("0", "3") and not plain.startswith("399"):
            out.append(("sz." + plain, plain, "sz"))
        # 8/4/9 开头（北交所/老B股等）MVP 排除
    os.makedirs(os.path.dirname(cache), exist_ok=True)
    with open(cache, "w", encoding="utf-8") as f:
        for pref, plain, ex in out:
            f.write(f"{pref}\t{plain}\t{ex}\n")
    return out


def _prefix(plain):
    if plain[0] == "6":
        return "sh." + plain, "sh"
    return "sz." + plain, "sz"


# ---------------- 必办1：交易日历 ----------------
def stage_calendar(db_path=DB_PATH):
    cal = ak.tool_trade_date_hist_sina()
    dates = [d.date() if hasattr(d, "date") else d for d in cal["trade_date"]]
    sel = [d for d in dates if CAL_START <= (d.isoformat() if hasattr(d, "isoformat") else str(d)) <= CAL_END]
    us.insert_trade_calendar(sel, db_path)
    n = len(sel)
    storage.register_source("trade_calendar", "calendar", CAL_START, CAL_END, "daily", "ok",
                            "akshare tool_trade_date_hist_sina", db_path)
    return n


# ---------------- 必办4：日行情装载（TDX 本地为主 + Baostock 兜底） ----------------
def stage_daily(db_path=DB_PATH, codes=None, start=START, end=END, batch=200,
                resume=True, only_missing=False):
    if codes is None:
        codes = get_authoritative_a_list()
    codes = [c[0] if isinstance(c, (list, tuple)) else c for c in codes]
    tdx_available = bool(os.environ.get("TDX_DIR")) and os.path.isdir(os.environ.get("TDX_DIR"))

    if resume:
        last = us.get_etl_progress("daily", db_path)
        if last:
            try:
                idx = codes.index(last)
                codes = codes[idx + 1:]
            except ValueError:
                pass

    from .quality import record_dirty
    loaded = 0
    skipped = 0
    buf = []
    bs_reach = baostock_ok()
    for i, code in enumerate(codes):
        if only_missing:
            have = storage.get_conn(db_path).execute(
                "SELECT COUNT(*) FROM stock_daily WHERE code=?", (code,)).fetchone()[0]
            if have > 0:
                continue
        df = tdx_source.fetch_daily(code, start, end) if tdx_available else pd.DataFrame()
        vendor = "tdx_local"
        if df.empty:
            # Baostock 兜底：仅当可达时尝试，且包 try（避免登录挂起/超时拖垮全进程）
            if bs_reach:
                try:
                    df = baostock_source.fetch_daily(code, start, end)
                    vendor = "baostock" if not df.empty else None
                except Exception:
                    vendor = None
            else:
                vendor = None
        if df.empty or vendor is None:
            record_dirty(code, "ALL", "NO_DATA", "no data from tdx/baostock", db_path)
            skipped += 1
            continue
        df = df.sort_values("trade_date")
        # R1：装载阶段不做停牌填充（fill 在 meta 后单独阶段）；此处仅保留原始值
        rows = []
        for _, r in df.iterrows():
            rows.append((
                code, r["trade_date"], r.get("open"), r.get("high"), r.get("low"), r.get("close"),
                r.get("volume"), r.get("amount"), vendor, "post_close", 0, 0, None,
            ))
        buf.extend(rows)
        loaded += 1
        if len(buf) >= batch * 483:
            us.upsert_daily_ohlcv(buf, db_path)
            buf = []
        if (i + 1) % 50 == 0:
            us.set_etl_progress("daily", code, f"loaded={loaded} skipped={skipped}", db_path)
    if buf:
        us.upsert_daily_ohlcv(buf, db_path)
    us.set_etl_progress("daily", codes[-1] if codes else "done",
                        f"loaded={loaded} skipped={skipped}", db_path)
    return {"loaded": loaded, "skipped": skipped}


# ---------------- 必办4 增强：adj_factor 后台补（不阻塞交付） ----------------
def stage_daily_adjfactor(db_path=DB_PATH, codes=None, resume=True):
    """用 baostock 真实复权因子事件，按交易日 as-of 向后匹配回填 stock_daily.adj_factor。

    依《裁定-阶段1-复权因子1.0边界》（R1 合规）：
      - 查询成功 + 确实零事件 → 全期 1.0（确定性派生，无调整）
      - 有事件但交易日早于首次除权日 → 1.0（上市首日为基准，数学恒等）
      - 查询失败（transient 重试后仍失败）→ **留 NULL**，记入 failed_codes，禁止填 1.0
    仅 UPDATE stock_daily.adj_factor，不动其他列 / 其他表（etl_state 进度写入除外）。
    """
    if codes is None:
        codes = get_authoritative_a_list()
    codes = [c[0] if isinstance(c, (list, tuple)) else c for c in codes]
    if resume:
        last = us.get_etl_progress("adjfactor", db_path)
        if last:
            try:
                idx = codes.index(last)
                codes = codes[idx + 1:]
            except ValueError:
                pass
    updated_codes = 0
    zero_event_codes = []   # 查成功 + 确实零事件 → 全期 1.0
    failed_codes = []       # 查失败 → 留 NULL，须登失败清单
    with bao_session():
        for i, code in enumerate(codes):
            try:
                ev = fetch_adj_factor_events(code)
            except AdjFactorFetchError as exc:
                failed_codes.append((code, str(exc)))
                continue                       # R1：失败绝不填 1.0
            # 该 code 所有交易日
            conn = storage.get_conn(db_path)
            tds = [r[0] for r in conn.execute(
                "SELECT trade_date FROM stock_daily WHERE code=?", (code,)).fetchall()]
            conn.close()
            if not tds:
                continue
            if ev.empty:
                # 洞①（原 `if ev.empty: continue`）：全期漏填 → 确定性派生 1.0
                upd = [(1.0, code, td) for td in tds]
                zero_event_codes.append(code)
            else:
                # 洞②（原 `val = fac.iloc[-1] if len(fac) else None`）：首事件前段漏填 → 1.0
                # bisect 与「取 <= td 的最后一条事件」等价，避免逐日 pandas 布尔索引
                ev_dates = list(ev["trade_date"])
                ev_factors = list(ev["adj_factor"])
                upd = []
                for td in tds:
                    j = bisect.bisect_right(ev_dates, td) - 1
                    val = ev_factors[j] if j >= 0 else 1.0
                    if pd.notna(val):
                        upd.append((float(val), code, td))
            if upd:
                conn = storage.get_conn(db_path)
                conn.executemany(
                    "UPDATE stock_daily SET adj_factor=? WHERE code=? AND trade_date=?",
                    upd)
                conn.commit()
                conn.close()
                updated_codes += 1
            if (i + 1) % 200 == 0:
                us.set_etl_progress("adjfactor", code, f"updated={updated_codes}", db_path)
    us.set_etl_progress("adjfactor", codes[-1] if codes else "done",
                        f"updated={updated_codes}", db_path)
    return {
        "updated_codes": updated_codes,
        "zero_event_codes": zero_event_codes,
        "failed_codes": failed_codes,
    }


# ---------------- 必办2：股票元数据 ----------------
def stage_meta(db_path=DB_PATH, codes=None, resume=True, only_missing=False):
    """stock_meta：Baostock query_stock_basic(ipo/out/status/name) + akshare stock_zh_a_st_em(ST 当前快照)。
    ST 仅当前状态、无历史回溯（R1 不回填）；历史 ST 由 stage_st_history 落每日（避免用当前 ST 回填历史）。
    only_missing=True 时只补 stock_meta 中 status IS NULL 的代码（用于修复被 Baostock 限流降级写成 NULL 的行）。"""
    if codes is None:
        codes = get_authoritative_a_list()
    if only_missing:
        nulls = {r[0] for r in storage.get_conn(db_path).execute(
            "SELECT code FROM stock_meta WHERE status IS NULL").fetchall()}
        codes = [c for c in codes if c[0] in nulls]
    bs_reach = baostock_ok()
    # 名称兜底：akshare spot_em（单次 ~70s），结果缓存到本地，
    # 避免 Baostock 偶发失败（限流返回空）时名称一并缺失，也避免分批重跑时重复拉取
    name_cache = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
        os.path.abspath(__file__)))), "data", ".a_names_cache.tsv")
    name_map = {}
    if os.path.exists(name_cache):
        with open(name_cache, "r", encoding="utf-8") as f:
            for line in f:
                parts = line.rstrip("\n").split("\t")
                if len(parts) >= 2 and parts[0]:
                    name_map[parts[0]] = parts[1]
    if not name_map:
        try:
            spot = ak.stock_zh_a_spot_em()
            for _, r in spot.iterrows():
                name_map[str(r["代码"]).strip()] = str(r["名称"])
            os.makedirs(os.path.dirname(name_cache), exist_ok=True)
            with open(name_cache, "w", encoding="utf-8") as f:
                for k, v in name_map.items():
                    f.write(f"{k}\t{v}\n")
        except Exception as e:
            us.set_etl_progress("meta_name", "warn", f"akshare spot_em name unavailable: {e}", db_path)
    # ST 当前快照（无历史回溯，R1 不回填）
    st_set = set()
    try:
        st = ak.stock_zh_a_st_em()
        for _, r in st.iterrows():
            st_set.add(str(r["代码"]).strip())
    except Exception as e:
        us.set_etl_progress("meta_st", "warn", f"akshare ST list unavailable: {e}", db_path)
    if resume and not only_missing:
        last = us.get_etl_progress("meta", db_path)
        if last:
            try:
                idx = [c[1] for c in codes].index(last)
                codes = codes[idx + 1:]
            except ValueError:
                pass
    if not codes:
        return {"meta_rows": 0, "skipped": "no codes to do"}
    if not bs_reach:
        # 限流/不可达时【不写库】：否则会把已有 ipo/out/status 覆盖成 NULL（造成二次损伤）。
        #  names 已由 akshare 名称缓存填充，本阶段可直接跳过，等下一批重试。
        us.set_etl_progress("meta_ipo", "warn",
                            "Baostock 不可达：本批跳过写库（避免覆盖 ipo/out/status 为 NULL），下一批重试", db_path)
        return {"meta_rows": 0, "skipped": "baostock unreachable"}
    rows = []

    def _flush():
        if rows:
            us.upsert_stock_meta(rows, db_path)
            rows.clear()

    if bs_reach:
        cal_days = us.all_trading_days(db_path)  # 批量算 listing_days，避免逐票建连接
        with bao_session():
            for i, (pref, plain, ex) in enumerate(codes):
                d = fetch_stock_basic(pref) or {}
                name = (d.get("code_name") or name_map.get(plain) or "").strip()
                ipo = d.get("ipoDate") or None
                out = d.get("outDate") or None
                status = d.get("status") or None
                is_st = 1 if plain in st_set else 0
                # listing_days：上市至 END 的累计交易日数（日历起点 2024-01-01 之前上市的为下限值）
                if ipo:
                    _hi = bisect.bisect_right(cal_days, END)
                    _lo = bisect.bisect_left(cal_days, ipo)
                    ld = max(0, _hi - _lo)
                else:
                    ld = None
                if d:
                    src_tag = "baostock+akshare"
                    src_note = ("ST 当前快照(无历史,历史见 stock_st_history); "
                                "ipo/out/status=Baostock query_stock_basic")
                else:
                    # Baostock 无该代码记录：ipo/out/status 留 NULL，绝不倒推（R1）
                    src_tag = "akshare_only"
                    src_note = ("Baostock query_stock_basic 无该代码记录；"
                                "ipo/out/status 留 NULL(未倒推)；name/ST=akshare")
                rows.append((pref, name, ex, ipo, out, status, is_st, ld,
                             src_tag, src_note))
                if len(rows) >= META_FLUSH:
                    _flush()
                if (i + 1) % META_FLUSH == 0:
                    us.set_etl_progress("meta", plain, "done", db_path)
        _flush()
    us.set_etl_progress("meta", codes[-1][1] if codes else "done", "done", db_path)
    storage.register_source("stock_meta", "metadata", START, END, "snapshot",
                            "ok", "Baostock query_stock_basic(ipo/out/status/name)+akshare stock_zh_a_st_em(ST当前快照)",
                            db_path)
    return {"meta_rows": len(codes)}


# ---------------- 必办2 增强：ST 按日历史（避免用当前 ST 回填历史 = 前视） ----------------
def stage_st_history(db_path=DB_PATH, codes=None, resume=True, start=START, end=END,
                     only_missing=False, shard=None):
    """ST 按日历史（Baostock query_history_k_data_plus 的 isST 字段）。
    落 stock_st_history，供 universe_snapshot as-of 判定；无 as-of ST 记录的票标 st_unknown 并剔除，不引用当前 status 快照。
    only_missing=True 时只补 stock_st_history 中缺失的代码（避免整表重跑）。
    shard=(i, n) 时只处理 codes 中「索引 % n == i」的子集，用于多进程并行加速；
    分片模式下不使用共享的 st_history 断点（否则分片间会互相裁剪），
    改依赖 only_missing + 幂等 upsert（重复落库无副作用）。"""
    if not baostock_ok():
        us.set_etl_progress("st_history", "skip",
                            "Baostock 不可达：ST 历史未落，快照回退当前 ST 快照（有前视风险，已登记）", db_path)
        return {"skipped": True, "rows": 0}
    if codes is None:
        codes = get_authoritative_a_list()
    codes = [c[0] if isinstance(c, (list, tuple)) else c for c in codes]
    if only_missing:
        conn = storage.get_conn(db_path)
        have = {r[0] for r in conn.execute(
            "SELECT DISTINCT code FROM stock_st_history").fetchall()}
        # 只补「有行情」的代码：窗口前已退市者在 Baostock 无 ST 记录，补不到也不该无限重试
        # （它们本就无行情、不进 universe）。
        with_daily = {r[0] for r in conn.execute(
            "SELECT DISTINCT code FROM stock_daily").fetchall()}
        conn.close()
        codes = [c for c in codes if c not in have and c in with_daily]
    if shard:
        _i, _n = shard
        codes = [c for k, c in enumerate(codes) if k % _n == _i]
        resume = False
    if not codes:
        return {"rows": 0, "skipped": "no codes to do"}
    if resume:
        last = us.get_etl_progress("st_history", db_path)
        if last:
            try:
                idx = codes.index(last)
                codes = codes[idx + 1:]
            except ValueError:
                pass
    total = 0
    buf = []
    with bao_session():
        for i, code in enumerate(codes):
            evs = fetch_isst_daily(code, start, end)
            for td, is_st in evs:
                buf.append((code, td, is_st, "baostock"))
            total += len(evs)
            # 落库与断点对齐（每 50 只），配合分批硬超时重跑最多损失一批
            if (i + 1) % META_FLUSH == 0:
                if buf:
                    us.upsert_st_history(buf, db_path)
                    buf = []
                us.set_etl_progress("st_history", code, f"rows={total}", db_path)
    if buf:
        us.upsert_st_history(buf, db_path)
    us.set_etl_progress("st_history", codes[-1] if codes else "done", f"rows={total}", db_path)
    storage.register_source("stock_st_history", "metadata", start, end, "daily",
                            "ok", "Baostock query_history_k_data_plus(isST) 按日", db_path)
    return {"rows": total}


# ---------------- 必办3：历史股本 ----------------
def stage_share(db_path=DB_PATH, codes=None, resume=True, workers=4,
                start_date="20091227", end_date=CAL_END_COMPACT, only_missing=False):
    """历史股本（akshare stock_share_change_cninfo）。
    注意：akshare 该接口默认 end_date=20241021（陈旧），必须显式传 end_date 覆盖回测区间，
    否则 2024-10-21 之后的股本变动全部缺失（会导致 circulating_mv 用旧股本）。
    并发抓取（只读网络），顺序写库（避免多线程共用连接）。
    only_missing=True 时只补 share_capital 缺失的代码（用于修复被瞬时失败误判为 NO_SHARE_HISTORY 的代码）。"""
    if codes is None:
        codes = get_authoritative_a_list()
    # (前缀代码, 纯代码)：落库用前缀代码，与 stock_daily.code 对齐（否则市值 join 失败）
    code_pairs = [(c[0], c[1]) for c in codes]
    if only_missing:
        have = {r[0] for r in storage.get_conn(db_path).execute(
            "SELECT DISTINCT code FROM share_capital").fetchall()}
        code_pairs = [p for p in code_pairs if p[0] not in have]
    if resume:
        last = us.get_etl_progress("share", db_path)
        if last:
            try:
                idx = [p[0] for p in code_pairs].index(last)
                code_pairs = code_pairs[idx + 1:]
            except ValueError:
                pass
    from concurrent.futures import ThreadPoolExecutor
    import time as _t

    def _fetch(item):
        pref, plain = item
        # 重试：cninfo 偶发返回空 records（KeyError）/网络异常，
        # 不重试会把瞬时失败误判为 NO_SHARE_HISTORY（致市值缺失）
        for attempt in range(4):
            try:
                sc = ak.stock_share_change_cninfo(symbol=plain, start_date=start_date, end_date=end_date)
                return pref, sc
            except Exception:
                _t.sleep(0.5 * (attempt + 1))
        return pref, pd.DataFrame()

    done = 0
    no_hist = 0
    # 已登记的 NO_SHARE_HISTORY（避免重跑时重复写台账）
    logged = {r[0] for r in storage.get_conn(db_path).execute(
        "SELECT DISTINCT code FROM dirty_data_ledger WHERE issue='NO_SHARE_HISTORY'").fetchall()}
    with ThreadPoolExecutor(max_workers=workers) as ex:
        for i, (pref, sc) in enumerate(ex.map(_fetch, code_pairs)):
            if sc is None or sc.empty:
                no_hist += 1
                us.set_etl_progress("share", pref, "NO_SHARE_HISTORY", db_path)
                if pref not in logged:
                    storage.log_dirty(pref, "share_capital", "NO_SHARE_HISTORY",
                                      "cninfo 无股本变动记录（未倒推、未填充）", db_path)
                    logged.add(pref)
                continue
            rows = []
            for _, r in sc.iterrows():
                cd = r.get("变动日期")
                if cd is None:
                    continue
                cd = cd.isoformat() if hasattr(cd, "isoformat") else str(cd)
                ts = _to_float(r.get("总股本"))
                cs = _to_float(r.get("已流通股份"))
                rows.append((pref, cd, _wan_to_shares(ts), _wan_to_shares(cs),
                             str(r.get("变动原因", "")), "akshare"))
            if rows:
                us.upsert_share_capital(rows, db_path)
            done += 1
            if (i + 1) % 200 == 0:
                us.set_etl_progress("share", pref, f"done={done} nohist={no_hist}", db_path)
    us.set_etl_progress("share", code_pairs[-1][0] if code_pairs else "done",
                        f"done={done} nohist={no_hist}", db_path)
    storage.register_source("share_capital", "metadata", start_date, end_date, "snapshot",
                            "ok", "akshare stock_share_change_cninfo (单位万股×1e4)", db_path)
    return {"done": done, "no_hist": no_hist}


def _to_float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _wan_to_shares(v):
    return v * 1e4 if v is not None else None


# ---------------- 必办5：circulating_mv 事实层 ----------------
def stage_market_cap(db_path=DB_PATH):
    """circulating_mv = circulating_shares(change_date<=trade_date 最近一次) × stock_daily.close(原始价)。
    本函数不使用任何复权因子/复权函数（R5 单点：价格仅取自 stock_daily.close）。
    缺失（无股本历史 / 无行情）→ 留 NULL，不填充。

    DS-DE-041：写前必经统一守门（缺关键参考数据直接拒绝，不降级、不填默认值）。"""
    load_guard.require_reference_data(db_path=db_path, profile="prod_market_cap",
                                      caller="stage_market_cap")
    conn = storage.get_conn(db_path)
    # 取全部 (code, trade_date, close) 与 share_capital 变动点
    rows = conn.execute(
        "SELECT code, trade_date, close FROM stock_daily WHERE close IS NOT NULL ORDER BY code, trade_date"
    ).fetchall()
    cap_rows = conn.execute(
        "SELECT code, change_date, circulating_shares FROM share_capital ORDER BY code, change_date"
    ).fetchall()
    conn.close()

    from collections import defaultdict
    cap_by_code = defaultdict(list)
    for code, cd, cs in cap_rows:
        cap_by_code[code].append((cd, cs))
    # 预排序键，bisect 取「最近一次 change_date <= td」（O(log n)，避免逐行线性扫描）
    cap_keys = {c: [cd for cd, _ in v] for c, v in cap_by_code.items()}

    cnt = 0
    buf = []
    for code, td, close in rows:
        caps = cap_by_code.get(code)
        if not caps:
            continue  # 无股本历史 → 留 NULL
        i = bisect.bisect_right(cap_keys[code], td) - 1
        if i < 0:
            continue  # 股本变动点均晚于 td → 留 NULL（不倒推）
        cs = caps[i][1]
        if cs is None:
            continue
        mv = cs * close
        buf.append((code, td, mv, "akshare+tdx"))
        cnt += 1
        if len(buf) >= 50000:
            us.upsert_market_cap(buf, db_path)
            buf = []
    if buf:
        us.upsert_market_cap(buf, db_path)
    storage.register_source("daily_market_cap", "derived", START, END, "daily",
                            "ok", "circulating_shares × stock_daily.close(原始价)", db_path)
    return {"mv_rows": cnt}


# ---------------- 必办6：universe_snapshot ----------------
# N-6: 单期 st_unknown 占该期「有效样本(included + st_unknown)」比例超过该阈值 -> 告警升级
ST_UNKNOWN_WARN_RATIO = 0.05
LAST_ST_COVERAGE = []  # 最近一次 stage_snapshot 的逐期覆盖度报告（复核可查）


def evaluate_st_coverage(period_rows, included_n, ratio=ST_UNKNOWN_WARN_RATIO):
    """逐期 ST as-of 覆盖度断言（纯函数，可直接单测）。

    period_rows: 该期快照行，reason 位于索引 3。
    返回 {rebalance_date, st_unknown, included, ratio, level, message}。
    level: OK(无缺口) / WARN(缺口未超阈值) / FAIL(缺口超阈值)。
    """
    n_unknown = sum(1 for r in period_rows if r[3] == "st_unknown")
    denom = max(included_n + n_unknown, 1)
    r = n_unknown / denom
    if n_unknown == 0:
        level, msg = "OK", "ST as-of 覆盖完整"
    elif r > ratio:
        level = "FAIL"
        msg = (f"ST as-of 缺口超阈值: {n_unknown}/{denom}={r:.2%} > {ratio:.0%} "
               f"(逐期覆盖度告警升级)")
    else:
        level = "WARN"
        msg = f"ST as-of 缺口: {n_unknown}/{denom}={r:.2%}"
    return {"st_unknown": n_unknown, "included": included_n, "ratio": r,
            "level": level, "message": msg}


def st_coverage_report(snap_rows):
    """从快照行汇总逐期 ST 覆盖度报告（供复核直接调库核验）。"""
    by_period = defaultdict(list)
    for r in snap_rows:
        by_period[r[0]].append(r)
    out = []
    for reb in sorted(by_period):
        rows = by_period[reb]
        inc = sum(1 for x in rows if x[2] == 1)
        d = evaluate_st_coverage(rows, inc)
        d["rebalance_date"] = reb
        out.append(d)
    return out


def stage_snapshot(db_path=DB_PATH, start=START, end=END, rule_version=RULE_VERSION):
    # DS-DE-041：组成分池前必经统一守门（日历/行情/元数据/股本/市值缺一即拒绝）
    load_guard.require_reference_data(db_path=db_path, profile="prod_universe_snapshot",
                                      caller="stage_snapshot")
    reb_dates = us.month_end_trading_days(start, end, db_path)
    meta = {m["code"]: m for m in us.all_stock_meta(db_path)}
    conn = storage.get_conn(db_path)
    mv_map = defaultdict(dict)
    for code, td, mv in conn.execute(
        "SELECT code, trade_date, circulating_mv FROM daily_market_cap"
    ).fetchall():
        mv_map[code][td] = mv
    amt_map = defaultdict(list)
    for code, td, amt in conn.execute(
        "SELECT code, trade_date, amount FROM stock_daily "
        "WHERE amount IS NOT NULL ORDER BY code, trade_date"
    ).fetchall():
        amt_map[code].append((td, amt))
    have_dates = defaultdict(set)
    for code, td in conn.execute("SELECT code, trade_date FROM stock_daily").fetchall():
        have_dates[code].add(td)
    conn.close()

    all_codes = list(meta.keys())
    # 数据驱动：每只票在 stock_daily 的实测首个交易日（上市日；早于窗口的取窗口起点）
    first_td = {}
    _conn = storage.get_conn(db_path)
    try:
        for code, mn in _conn.execute(
            "SELECT code, MIN(trade_date) FROM stock_daily GROUP BY code"
        ).fetchall():
            first_td[code] = mn
    finally:
        _conn.close()  # 显式关闭，避免 Windows 下临时库句柄占用导致跑完无法清理
    # ST 按日历史：as-of 判定，避免用「当前 ST」回填历史（前视）
    st_hist = us.all_st_history(db_path)
    st_keys = {c: sorted(d.keys()) for c, d in st_hist.items()}
    st_vals = {c: [st_hist[c][k] for k in st_keys[c]] for c in st_hist}

    def _st_asof(code, reb):
        ks = st_keys.get(code)
        if not ks:
            return None
        i = bisect.bisect_right(ks, reb) - 1
        return st_vals[code][i] if i >= 0 else None

    # 交易日历（升序），O(log n) 计算「上市至 reb」的交易日数
    cal_days = us.all_trading_days(db_path)

    def _days_between(d0, d1):
        lo = bisect.bisect_left(cal_days, d0)
        hi = bisect.bisect_right(cal_days, d1)
        return max(0, hi - lo)

    def _is_new_listing(code, reb, ftd):
        """上市不足 250 交易日（量化实践口径）。
        以 Baostock ipo_date 为准；ipo 早于日历起点(CAL_START)必然已 >250 日，直接否。
        ipo 缺失时回退 first_td，但 first_td<=START 视为窗口前已上市（避免误判老股为次新）。"""
        ipo = (meta.get(code, {}).get("ipo_date") or None)
        if ipo:
            if ipo <= CAL_START:
                return False
            return _days_between(ipo, reb) < NEW_LISTING_TRADING_DAYS
        if ftd and ftd > START:
            return _days_between(ftd, reb) < NEW_LISTING_TRADING_DAYS
        return False

    snap_rows = []
    period_summary = []
    st_coverage = []
    for reb in reb_dates:
        liq_avg = {}
        for code in all_codes:
            amts = amt_map.get(code, [])
            trail = [a for (d, a) in amts if d <= reb]
            if trail:
                liq_avg[code] = sum(trail[-LIQ_LOOKBACK:]) / len(trail[-LIQ_LOOKBACK:])
        liq_sorted = sorted((v for v in liq_avg.values() if v is not None))
        liq_thresh = liq_sorted[int(len(liq_sorted) * LIQ_BOTTOM_PCT)] if liq_sorted else 0.0

        period_rows = []
        n_inc = 0
        for code in all_codes:
            m = meta[code]
            ftd = first_td.get(code)
            out_date = m.get("out_date") or None
            if ftd is None:
                reason = "no_data"
            elif reb < ftd:
                reason = "new_listing"
            elif out_date and out_date <= reb:
                # Baostock 权威退市日，as-of 判定（不引用当前快照 status，避免前视 B-1）
                reason = "delisting"
            elif reb not in have_dates.get(code, set()):
                # 当日无成交：Baostock 未标退市 → 归停牌（保守，不误判退市）
                reason = "suspended"
            else:
                st_flag = _st_asof(code, reb)
                if st_flag is None:
                    reason = "st_unknown"
                elif st_flag:
                    reason = "st"
                elif _is_new_listing(code, reb, ftd):
                    # 上市不足 250 交易日（量化实践口径）
                    reason = "new_listing"
                else:
                    mv = mv_map.get(code, {}).get(reb)
                    if mv is None:
                        reason = "no_data"
                    elif mv < MV_LOW or mv > MV_HIGH:
                        reason = "mv_out_of_band"
                    elif liq_avg.get(code, 0) <= liq_thresh:
                        reason = "low_liquidity"
                    else:
                        reason = None
            mv_at = mv_map.get(code, {}).get(reb)  # 剔除行也记录当期市值（便于复核剔除原因）
            if reason is None:
                period_rows.append((reb, code, 1, None, mv_at, rule_version, 0))
                n_inc += 1
            else:
                period_rows.append((reb, code, 0, reason, mv_at, rule_version, 0))
        for r in period_rows:
            snap_rows.append((r[0], r[1], r[2], r[3], r[4], r[5], n_inc))
        period_summary.append((reb, n_inc))
        # N-6: 逐期 ST as-of 覆盖度断言（每期独立打印，超阈值升级为 FAIL）
        cov = evaluate_st_coverage(period_rows, n_inc)
        cov["rebalance_date"] = reb
        st_coverage.append(cov)
        if cov["level"] != "OK":
            print(f"[N-6][{cov['level']}] {reb}: {cov['message']}", flush=True)

    st_unknown_total = sum(1 for r in snap_rows if r[3] == "st_unknown")
    fail_periods = [c for c in st_coverage if c["level"] == "FAIL"]
    print(f"[N-6] periods={len(st_coverage)} st_unknown_total={st_unknown_total} "
          f"fail_periods={len(fail_periods)}", flush=True)
    if fail_periods:
        print("[N-6][FAIL] ST as-of 覆盖度告警升级，逐期缺口见上行日志", flush=True)
    global LAST_ST_COVERAGE
    LAST_ST_COVERAGE = st_coverage
    us.upsert_universe_snapshot(snap_rows, db_path)
    storage.register_source(
        "universe_snapshot", "derived", start, end, "monthly", "ok",
        f"rule_version={rule_version}; st_unknown_total={st_unknown_total}; "
        f"st_coverage_fail_periods={len(fail_periods)}", db_path)
    return period_summary, st_unknown_total


# ---------------- 必办7 之前的统计辅助 ----------------
def quality_stats(db_path=DB_PATH):
    conn = storage.get_conn(db_path)
    stats = {}
    stats["stock_daily_rows"] = conn.execute("SELECT COUNT(*) FROM stock_daily").fetchone()[0]
    stats["distinct_codes"] = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_daily").fetchone()[0]
    stats["filled_rows"] = conn.execute("SELECT COUNT(*) FROM stock_daily WHERE filled=1").fetchone()[0]
    stats["adj_factor_null"] = conn.execute(
        "SELECT COUNT(*) FROM stock_daily WHERE adj_factor IS NULL").fetchone()[0]
    stats["mv_rows"] = conn.execute("SELECT COUNT(*) FROM daily_market_cap").fetchone()[0]
    stats["mv_null_by_no_share"] = conn.execute(
        "SELECT COUNT(DISTINCT code) FROM stock_daily WHERE code NOT IN (SELECT DISTINCT code FROM share_capital)"
    ).fetchone()[0]
    stats["share_codes"] = conn.execute("SELECT COUNT(DISTINCT code) FROM share_capital").fetchone()[0]
    stats["meta_codes"] = conn.execute("SELECT COUNT(*) FROM stock_meta").fetchone()[0]
    stats["st_hist_codes"] = conn.execute("SELECT COUNT(DISTINCT code) FROM stock_st_history").fetchone()[0]
    stats["st_hist_rows"] = conn.execute("SELECT COUNT(*) FROM stock_st_history").fetchone()[0]
    stats["snapshot_rows"] = conn.execute("SELECT COUNT(*) FROM universe_snapshot").fetchone()[0]
    stats["n_cross_min"] = conn.execute(
        "SELECT MIN(n_cross_section) FROM universe_snapshot").fetchone()[0]
    stats["n_cross_max"] = conn.execute(
        "SELECT MAX(n_cross_section) FROM universe_snapshot").fetchone()[0]
    conn.close()
    return stats
