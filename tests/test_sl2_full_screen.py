"""SL-DEV-070 R1–R6 反例与起跑冻结门禁单测（不依赖生产库写操作）。"""
import hashlib
import json
import os
import re
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "scripts"))
sys.path.insert(0, ROOT)

import sldev069_panel_screen as screen_cli  # noqa: E402
from src.factors import sl2_screen_engine as engine  # noqa: E402


def _args(m_batch=None, frozen_m_batch=None):
    class A:
        pass
    a = A()
    a.m_batch = m_batch
    a.frozen_m_batch = frozen_m_batch
    return a


def test_r3_no_freeze_rejected():
    assert screen_cli.screen(_args(None, None)) == 2


def test_r6_tamper_frozen_m_batch_474_rejected():
    assert screen_cli.screen(_args(473, 474)) == 2


def test_r6_m_batch_mismatch_rejected():
    assert screen_cli.screen(_args(474, 473)) == 2


def test_verify_freeze_pass_on_real_roster():
    meta = engine.verify_freeze()
    assert meta["batch"] == "SL2-IS-FULL-01"
    assert meta["m_cum"] == 170 and meta["m_batch"] == 473 and meta["m"] == 643
    assert abs(meta["alpha_bonf"] - 0.05 / 643) < 1e-12
    assert meta["groups"] == {"alpha101": 101, "alpha158": 158,
                              "gtja191": 191, "builtin_indicator": 23}


def test_r6_roster_short_or_c12_or_academic_rejected(tmp_path, monkeypatch):
    with open(engine.ROSTER, encoding="utf-8") as fh:
        roster = json.load(fh)
    cases = []
    short = dict(roster, factors=roster["factors"][:-1])
    cases.append(short)
    c12 = dict(roster, factors=roster["factors"][:-1] + [
        dict(roster["factors"][0], factor_id="zb_cnt_30d", group="custom", cells=1)])
    cases.append(c12)
    acad = dict(roster, factors=roster["factors"][:-1] + [
        dict(roster["factors"][0], factor_id="academic_lowvol", group="academic_classic", cells=1)])
    cases.append(acad)
    # 因为 MD5 冻结，任何篡改先被 MD5 拦下；同时逐个构造同名 MD5 放行场景验行数/名单校验
    for i, case in enumerate(cases):
        p = tmp_path / f"roster_{i}.json"
        p.write_text(json.dumps(case, ensure_ascii=False), encoding="utf-8")
        monkeypatch.setattr(engine, "ROSTER", str(p))
        monkeypatch.setattr(engine, "_md5", lambda _path: "62f5dbc4b17e569aa514b5a71d716f16")
        with pytest.raises(RuntimeError):
            engine.verify_freeze()


def test_r4_static_no_write_sql_and_readonly_uri():
    for path in (engine.__file__, screen_cli.__file__):
        text = open(path, encoding="utf-8").read()
        assert not re.search(
            r"\b(INSERT\s+INTO|UPDATE\s+\w+\s+SET|DELETE\s+FROM|REPLACE\s+INTO|"
            r"CREATE\s+TABLE|DROP\s+TABLE)\b", text, re.I)
        assert "mode=ro&immutable=1" in text
    src = open(engine.__file__, encoding="utf-8").read()
    assert re.search(r"COUNT\s*\(\s*\*\s*\)", src, re.I) is None


def test_r2_no_flip_no_abs_ic_path():
    src = open(engine.__file__, encoding="utf-8").read()
    assert "np.abs(ics_a)" not in src
    assert "mean(|IC|)" not in src
    assert '"direction": item["direction"]' in src


def test_stable_digest():
    a = {"x": 1, "y": [1, 2]}
    b = {"y": [1, 2], "x": 1}
    assert hashlib.md5(json.dumps(a, sort_keys=True).encode()).hexdigest() == \
        hashlib.md5(json.dumps(b, sort_keys=True).encode()).hexdigest()

def test_r5_engine_exec_matrix_defer_and_drop():
    """R5：不可成交不计入可成交收益；顺延≤2交易日；逾期弃单留痕。"""
    import pandas as pd
    import numpy as np
    cal = [f"2026-01-{d:02d}" for d in range(1, 12)]
    codes = ["A", "B", "C", "D"]
    o = pd.DataFrame(10.0, index=cal, columns=codes)
    close = o.copy()
    # B 入场日 D2 不可买，D3 可买（顺延 1）；D 退出日 D7 不可卖，D8 可卖（顺延 1）
    # C 全程不可买（逾期弃单）
    rows = []
    for d in cal:
        for c in codes:
            rows.append({"code": c, "trade_date": d,
                         "is_suspended": 0,
                         "tradable_buy": 0 if (c == "C" or (c == "B" and d == cal[1])) else 1,
                         "tradable_sell": 0 if (c == "D" and d == cal[6]) else 1})
    trad = pd.DataFrame(rows)
    sig = [cal[0]]
    by_date = {cal[0]: (set(codes), {})}
    out = engine._exec_return_matrix(cal, close, o, trad, sig, codes, by_date)
    ex = out["exec"].iloc[0]
    assert np.isfinite(ex["A"]) and np.isfinite(ex["B"]) and np.isfinite(ex["D"])
    assert pd.isna(ex["C"])                       # 不可成交 → 不计入可成交收益
    assert out["defer_counts"]["entry"] >= 1
    assert out["defer_counts"]["exit"] >= 1
    assert out["dropped_count"] == 1              # C 逾期弃单留痕
    assert any(l["status"] == "dropped_overdue" for l in out["logs"])
    assert any(l.get("entry_defer_days", 0) >= 1 for l in out["logs"])


def test_wide_adapters_preserve_columns_and_cross_section_scale():
    """回归：宽表模式下因子库返回必须保留股票列标签；rank/scale 为逐日截面算子。"""
    import numpy as np
    import pandas as pd
    from src.factors import alpha101

    rng = np.random.default_rng(7)
    T, N = 40, 6
    dates = pd.date_range("2026-01-01", periods=T).strftime("%Y-%m-%d").tolist()
    codes = [f"sh.{600000 + i}" for i in range(N)]
    close = pd.DataFrame(np.cumprod(1 + rng.normal(0, 0.02, (T, N)), axis=0) * 10,
                         index=dates, columns=codes)
    fields = {k: close * 1.0 for k in ("open", "high", "low", "close")}
    fields["volume"] = pd.DataFrame(np.abs(rng.normal(1e6, 1e5, (T, N))),
                                    index=dates, columns=codes)
    fields["amount"] = fields["volume"] * fields["close"]
    fields["vwap"] = fields["amount"] / fields["volume"]
    fields["circulating_mv"] = fields["close"] * fields["volume"]
    wf = engine.WideFrame(fields, dates)
    xs = engine._make_xs()

    vals = np.array([[1.0, -3.0, np.nan, 2.0]])
    sc = engine._scale_fn(vals, 1.0)
    assert np.isclose(np.nansum(np.abs(sc)), 1.0) and np.isnan(sc[0, 2])
    rk = engine._rank_fn(vals)
    assert np.isnan(rk[0, 2]) and np.nanmax(rk) <= 1.0

    with engine.wide_adapters(wf):
        out = alpha101.FACTOR_FUNCS["alpha101_001"](wf, xs)
    assert isinstance(out, pd.DataFrame)
    assert out.shape == (T, N)
    assert list(out.columns) == codes
    assert np.isfinite(out.to_numpy(dtype=float)).any()
