"""统一加载守门（DS-DE-041）：关键参考数据缺失 → 拒绝加载，不降级、不填默认值。

设计依据
--------
- `开发流程规范` 阶段 0 checklist：「关键参考数据缺失时系统拒绝加载，不静默填充」
- `01-红线与约束.md` R1（无源即造数）、C7（来源标签）
- 业界对照：pandera `DataFrameSchema.validate` / Great Expectations checkpoint（fail-fast 抛错）、
  Kafka Schema Registry（不合规即拒绝写入而非丢弃或转换）

语义
----
1. **fail-fast**：不齐备一律抛 `ReferenceDataMissing`，无「先跑一半」「用默认值补」分支。
2. **不吞异常**：本模块内**没有** try/except 包裹校验逻辑；查询失败（表不存在/库损坏）本身
   就作为 missing 上报，其它异常一律向上冒泡。
3. **留痕**：每次校验（无论通过与拒绝）追加一行 JSON 到 `data/load_guard/guard_log.jsonl`，
   内容含 `ok / missing[] / impacts[] / checked_at / caller / profile / db`。
4. **可独立调用**：`python -m src.data.load_guard --db <path> --profile <name>`，
   退出码 0=通过、2=拒绝（供 CI / 脚本前置使用）。

口径边界
--------
- 本模块只判「齐不齐、够不够起算」，**不判数据可用性/质量好坏**（可用性归守门人/架构按线归属）。
- **不做新鲜度判定**：数据滞后属监控项（`scripts/data_asset_health.py`），不在此处误判为「缺失」。
"""
from __future__ import annotations

import json
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

DB_DEFAULT = "data/fusiontrader.db"
LOG_DIR = Path(os.environ.get("FT_GUARD_DIR", "data/load_guard"))
LOG_PATH = LOG_DIR / "guard_log.jsonl"
LAST_PATH = LOG_DIR / "last_check.json"

# ---------------------------------------------------------------- 关键参考数据清单
# min_start：该表必须覆盖到的最早日期（早于它 = 历史不足，拒绝）
# impacts：缺失时受影响的下游产物（写进留痕，便于判断波及面）
CRITICAL = {
    "trade_calendar": {
        "columns": ["trade_date", "is_open"],
        "date_col": "trade_date",
        "min_rows": 200,
        "min_start": "2010-01-04",  # 库基线起点（与 stock_daily 同起点；registry 声明 2010-01-01 为源覆盖）
        "impacts": ["universe_snapshot（月末调仓日）", "任意按交易日对齐的 ETL/因子", "backtest 持有期计数"],
    },
    "stock_daily": {
        "columns": ["code", "trade_date", "open", "high", "low", "close", "volume", "amount"],
        "date_col": "trade_date",
        "min_rows": 500,
        "min_start": "2010-01-04",
        "impacts": ["daily_market_cap（市值=流通股本×收盘）", "universe_snapshot（流动性/市值筛选）", "全部价量因子"],
    },
    "stock_meta": {
        "columns": ["code", "name", "ipo_date", "status"],
        "date_col": "ipo_date",
        "min_rows": 100,
        "min_start": None,
        "impacts": ["universe_snapshot（次新剔除/上市天数）", "退市与停牌判定"],
    },
    "share_capital": {
        "columns": ["code", "change_date", "total_shares", "circulating_shares"],
        "date_col": "change_date",
        "min_rows": 500,
        "min_start": None,
        "impacts": ["daily_market_cap（派生源，缺则市值不可算）", "universe_snapshot（30-200 亿筛选）"],
    },
    "daily_market_cap": {
        "columns": ["code", "trade_date", "circulating_mv"],
        "date_col": "trade_date",
        "min_rows": 500,
        "min_start": "2010-01-04",
        "impacts": ["universe_snapshot（市值区间筛选）"],
    },
    "universe_snapshot": {
        "columns": ["rebalance_date", "code", "included", "rule_version"],
        "date_col": "rebalance_date",
        "min_rows": 100,
        "min_start": None,
        "impacts": ["gate1 截面 IC", "选股/回测的票池来源"],
    },
}

# 校验档位：prod_* 为生产写入路径（含 registry 覆盖起止强校验）；lite_read 仅结构校验
PROFILES = {
    "prod_market_cap": {"tables": ["trade_calendar", "stock_daily", "share_capital"], "require_registry_cover": True},
    "prod_universe_snapshot": {"tables": ["trade_calendar", "stock_daily", "stock_meta", "share_capital",
                                          "daily_market_cap"], "require_registry_cover": True},
    "prod_cross_section": {"tables": ["trade_calendar", "stock_daily", "universe_snapshot"],
                           "require_registry_cover": True},
    "prod_all": {"tables": list(CRITICAL), "require_registry_cover": True},
    # lite_read 仅用于只读读取器与测试夹具：只校验表/列/行数，不校验历史起点与 registry 覆盖。
    # 生产写入路径**不得**使用该档位。
    "lite_read": {"tables": ["universe_snapshot"], "require_registry_cover": False, "skip_span": True},
}


class ReferenceDataMissing(RuntimeError):
    """关键参考数据不齐备 → 拒绝加载。payload 为结构化结果（可直接落库/打日志）。"""

    def __init__(self, result: dict):
        self.result = result
        miss = ", ".join("%s(%s)" % (m["table"], m["kind"]) for m in result.get("missing", []))
        super().__init__("参考数据不齐备，拒绝加载：%s" % miss)


def _ro(db_path: str) -> sqlite3.Connection:
    p = str(Path(db_path).resolve()).replace("\\", "/")
    conn = sqlite3.connect("file:%s?mode=ro" % p, uri=True)
    conn.execute("PRAGMA query_only=1")
    return conn


def _tables(conn) -> set:
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def _columns(conn, table: str) -> set:
    return {r[1] for r in conn.execute('PRAGMA table_info("%s")' % table)}


def _registry_cover(conn, names: list) -> dict:
    """读 data_source_registry 的 cover_start/cover_end（缺行或空值均视为不齐备）。"""
    if "data_source_registry" not in _tables(conn):
        return {n: {"cover_start": None, "cover_end": None, "registered": False} for n in names}
    rows = {r[0]: (r[1], r[2]) for r in conn.execute(
        "SELECT name, cover_start, cover_end FROM data_source_registry")}
    return {n: {"cover_start": rows.get(n, (None, None))[0], "cover_end": rows.get(n, (None, None))[1],
                "registered": n in rows} for n in names}


def check_reference_data(db_path: str = None, profile: str = "prod_all",
                         as_of: str = None, caller: str = None) -> dict:
    """只校验不抛错，返回结构化结果 {ok, missing[], checked[], impacts[], checked_at}。"""
    if profile not in PROFILES:
        raise ValueError("未知 profile：%s（可用：%s）" % (profile, sorted(PROFILES)))
    db_path = db_path or os.environ.get("FT_DB", DB_DEFAULT)
    prof = PROFILES[profile]
    checked_at = datetime.now().strftime("%Y-%m-%dT%H:%M:%S")
    missing, checked, impacts = [], [], []

    conn = _ro(db_path)
    try:
        have = _tables(conn)
        for t in prof["tables"]:
            spec = CRITICAL[t]
            # 1) 表存在
            if t not in have:
                missing.append({"table": t, "kind": "table_missing",
                                "detail": "库内无此表", "impacts": spec["impacts"]})
                impacts += spec["impacts"]
                checked.append({"table": t, "ok": False})
                continue
            # 2) 必备字段
            cols = _columns(conn, t)
            lack = [c for c in spec["columns"] if c not in cols]
            if lack:
                missing.append({"table": t, "kind": "column_missing",
                                "detail": "缺列：%s" % ",".join(lack), "impacts": spec["impacts"]})
                impacts += spec["impacts"]
                checked.append({"table": t, "ok": False, "rows": None})
                continue
            # 3) 行数下限
            n = conn.execute('SELECT COUNT(*) FROM "%s"' % t).fetchone()[0]
            if n < spec["min_rows"]:
                missing.append({"table": t, "kind": "rows_below_min",
                                "detail": "实测 %d 行 < 下限 %d" % (n, spec["min_rows"]),
                                "impacts": spec["impacts"]})
                impacts += spec["impacts"]
                checked.append({"table": t, "ok": False, "rows": n})
                continue
            # 4) 历史起点（lite_read 跳过）
            first = None
            if not prof.get("skip_span") and spec.get("min_start"):
                first = conn.execute('SELECT MIN("%s") FROM "%s"' % (spec["date_col"], t)).fetchone()[0]
                if first is None or first > spec["min_start"]:
                    missing.append({"table": t, "kind": "span_short",
                                    "detail": "首条 %s > 必备起点 %s" % (first, spec["min_start"]),
                                    "impacts": spec["impacts"]})
                    impacts += spec["impacts"]
                    checked.append({"table": t, "ok": False, "rows": n, "first": first})
                    continue
            checked.append({"table": t, "ok": True, "rows": n, "first": first})

        # 5) registry 覆盖起止（本项目特有风险：覆盖起止未标 = 视为不齐备）
        cover = {}
        if prof.get("require_registry_cover"):
            cover = _registry_cover(conn, prof["tables"])
            for t in prof["tables"]:
                c = cover[t]
                if not c["registered"]:
                    missing.append({"table": "data_source_registry", "kind": "registry_row_missing",
                                    "detail": "族 %s 未在 registry 登记" % t,
                                    "impacts": ["覆盖起止不可核查（无法区分『本来没有』与『该有没有』）"]})
                    impacts += ["覆盖起止不可核查"]
                elif not c["cover_start"] or not c["cover_end"]:
                    missing.append({"table": "data_source_registry", "kind": "registry_cover_null",
                                    "detail": "族 %s 的 cover_start/cover_end 为空（未实测即视为不齐备）" % t,
                                    "impacts": ["覆盖起止不可核查"]})
                    impacts += ["覆盖起止不可核查"]
    finally:
        conn.close()

    res = {"ok": not missing, "profile": profile, "db": str(Path(db_path).resolve()),
           "as_of": as_of or datetime.now().strftime("%Y-%m-%d"),
           "checked_at": checked_at, "caller": caller or _caller(),
           "checked": checked, "missing": missing,
           "impacts": sorted(set(impacts)), "cover": cover}
    _log(res)
    return res


def require_reference_data(db_path: str = None, profile: str = "prod_all",
                          as_of: str = None, caller: str = None) -> dict:
    """统一入口：不齐备直接抛 ReferenceDataMissing（调用方不得 try/except 后继续跑）。"""
    res = check_reference_data(db_path=db_path, profile=profile, as_of=as_of, caller=caller)
    if not res["ok"]:
        raise ReferenceDataMissing(res)
    return res


def _caller() -> str:
    try:
        frame = sys._getframe(2)
        return "%s:%d:%s" % (Path(frame.f_code.co_filename).name, frame.f_lineno, frame.f_code.co_name)
    except Exception:  # 仅用于留痕标注，取不到就写 unknown；不影响校验本身
        return "unknown"


def _guard_dir() -> Path:
    """留痕目录（可用 FT_GUARD_DIR 覆盖；测试指到临时目录，避免污染仓库）。"""
    return Path(os.environ.get("FT_GUARD_DIR", "data/load_guard"))


def _log(res: dict) -> None:
    d = _guard_dir()
    d.mkdir(parents=True, exist_ok=True)
    line = json.dumps(res, ensure_ascii=False, sort_keys=True)
    with open(d / "guard_log.jsonl", "a", encoding="utf-8") as f:
        f.write(line + "\n")
    (d / "last_check.json").write_text(json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True),
                                      encoding="utf-8")


def _memo_key(db_path: str, profile: str):
    p = Path(db_path)
    try:
        st = p.stat()
        return (str(p.resolve()), profile, st.st_mtime_ns, st.st_size)
    except OSError:
        return (str(p.resolve()), profile, None, None)


_MEMO: dict = {}


def require_cached(db_path: str = None, profile: str = "lite_read", ttl_s: int = 300) -> dict:
    """带缓存的入口：同一 (库文件 mtime/size, profile) 在进程内只校验一次。

    缓存键包含库文件 mtime+sze，库被改写后自动重校验；缓存命中**不代表**跳过留痕
    （首次校验已落日志）。用于逐期循环内调用（如 load_universe），避免 N×SQL 放大。
    """
    db_path = db_path or os.environ.get("FT_DB", DB_DEFAULT)
    key = _memo_key(db_path, profile)
    hit = _MEMO.get(key)
    if hit and (time.time() - hit["_ts"]) <= ttl_s:
        return hit
    res = require_reference_data(db_path=db_path, profile=profile, caller=profile + ":cached")
    res["_ts"] = time.time()
    _MEMO[key] = res
    return res


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser(description="统一加载守门（DS-DE-041）")
    ap.add_argument("--db", default=DB_DEFAULT)
    ap.add_argument("--profile", default="prod_all", choices=sorted(PROFILES))
    ap.add_argument("--json", action="store_true", help="打印完整结构化结果")
    args = ap.parse_args(argv)
    res = check_reference_data(db_path=args.db, profile=args.profile, caller="cli")
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2, sort_keys=True))
    else:
        if res["ok"]:
            print("PASS  profile=%s db=%s tables=%d" % (args.profile, res["db"], len(res["checked"])))
        else:
            print("REJECT profile=%s db=%s" % (args.profile, res["db"]))
            for m in res["missing"]:
                print("  - [%s] %s: %s" % (m["kind"], m["table"], m["detail"]))
    return 0 if res["ok"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
