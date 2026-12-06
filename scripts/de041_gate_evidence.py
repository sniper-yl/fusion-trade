# -*- coding: utf-8 -*-
"""DS-DE-041 门禁证据：正向 PASS、负向 REJECT、三个接入点全部必经守门。

只读生产库；负向用临时副本（slim 复制品），结束后删除临时文件。
输出：data/de041/gate_evidence.json + 控制台原始输出（贴进交付件）。
"""
from __future__ import annotations

import json
import os
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("FT_GUARD_DIR", str(ROOT / "data" / "de041" / "guard"))

from src.data import load_guard as lg          # noqa: E402
from src.data import universe_store, universe_etl  # noqa: E402
from src.factors import cross_section          # noqa: E402
from scripts import db_snapshot  # DS-DE-277：写库前快照统一助手（ROOT 已在 path）

EVID = ROOT / "data" / "de041"
EVID.mkdir(parents=True, exist_ok=True)
SLIM = ROOT / "data" / "fusiontrader_slim.db"
PROD = ROOT / "data" / "fusiontrader.db"

out = {"generated_at": lg.datetime.now().strftime("%Y-%m-%dT%H:%M:%S"), "cases": []}


def run_case(name: str, fn):
    try:
        res = fn()
        rec = {"case": name, "refused": False, "result": res}
        print("[%-34s] PASS  -> %s" % (name, res))
    except lg.ReferenceDataMissing as e:
        rec = {"case": name, "refused": True, "error": str(e), "payload": e.result}
        print("[%-34s] REJECT -> %s" % (name, e))
        for m in e.result["missing"]:
            print("      - [%s] %s: %s" % (m["kind"], m["table"], m["detail"]))
    except Exception as e:  # 非守门异常也如实记录（说明未吞异常）
        rec = {"case": name, "refused": None, "error": "%s: %s" % (type(e).__name__, e)}
        print("[%-34s] ERROR  -> %s" % (name, rec["error"]))
    out["cases"].append(rec)


def tmp_copy(tag: str) -> Path:
    d = Path(tempfile.mkdtemp(prefix="de041_"))
    p = d / (tag + ".db")
    db_snapshot.snapshot(SLIM, d, "gate_evidence", keep=2, dest=p)
    return p


def drop(path: Path, table: str):
    con = sqlite3.connect(str(path))
    con.execute("DROP TABLE IF EXISTS %s" % table)
    con.commit()
    con.close()


def main():
    # ① 正向：生产库全档位
    run_case("positive/prod_all", lambda: {k: v for k, v in
             lg.check_reference_data(str(PROD), profile="prod_all", caller="evidence").items()
             if k in ("ok", "checked_at", "profile", "impacts")})

    # ② 负向：抽掉 universe_snapshot（只读档）
    p1 = tmp_copy("no_snapshot")
    drop(p1, "universe_snapshot")
    run_case("negative/table_missing", lambda: lg.require_reference_data(str(p1), profile="lite_read",
                                                                        caller="evidence"))
    run_case("wired/load_universe", lambda: universe_store.load_universe("2026-10-30", db_path=str(p1)))

    # ③ 负向：股本表为空（生产写入档 stage_market_cap）
    p2 = tmp_copy("no_share_rows")
    con = sqlite3.connect(str(p2))
    con.execute("DELETE FROM share_capital")
    con.commit()
    con.close()
    run_case("wired/stage_market_cap", lambda: universe_etl.stage_market_cap(db_path=str(p2)))

    # ④ 负向：历史起点不足（截面加载点 collect_periods，slim 起点 2024-11）
    p3 = tmp_copy("span_short")
    run_case("wired/collect_periods", lambda: cross_section.collect_periods(str(p3), reb_dates=["2026-10-30"],
                                                                            max_codes=5))

    # ⑤ 负向：组池（stage_snapshot，缺市值表）
    p4 = tmp_copy("no_mv")
    drop(p4, "daily_market_cap")
    run_case("wired/stage_snapshot", lambda: universe_etl.stage_snapshot(db_path=str(p4),
                                                                        start="2026-09-01", end="2026-10-31"))

    # ⑥ 守门自身异常不被吞：库文件不存在
    run_case("guard/db_not_found", lambda: lg.require_reference_data(str(EVID / "nope.db"),
                                                                    profile="lite_read"))

    log = Path(os.environ["FT_GUARD_DIR"]) / "guard_log.jsonl"
    out["log_path"] = str(log)
    out["log_lines"] = len(log.read_text(encoding="utf-8").splitlines()) if log.exists() else 0
    out["summary"] = {"refused": sum(1 for c in out["cases"] if c.get("refused") is True),
                      "passed": sum(1 for c in out["cases"] if c.get("refused") is False),
                      "unexpected": sum(1 for c in out["cases"] if c.get("refused") is None)}
    (EVID / "gate_evidence.json").write_text(json.dumps(out, ensure_ascii=False, indent=2, sort_keys=True),
                                             encoding="utf-8")
    print("summary:", out["summary"], "log_lines:", out["log_lines"])
    for p in (p1, p2, p3, p4):
        shutil.rmtree(p.parent, ignore_errors=True)


if __name__ == "__main__":
    main()
