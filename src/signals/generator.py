"""S3 信号生成：买入/持有/卖出/观望。建议仓位仅建议，非指令。

R2: 信号阈值在全样本上验证, 不针对时段/标的挑参数。
R9: 信号触发但未成交由上层 (S4/S5) 记为"信号触发但未成交", 本层不假设成交。
"""
import os, sys, json, datetime, sqlite3
import numpy as np
try:
    from src.data.storage import get_conn, init_schema
except ImportError:
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
    from src.data.storage import get_conn, init_schema

# 全样本阈值 (不针对时段/标的调整)
BUY_SCORE_THRESHOLD = 0.5   # 标准化得分 > 0.5 -> 买入
SELL_SCORE_THRESHOLD = -0.5  # 标准化得分 < -0.5 -> 卖出
CONFIDENCE_SCALE = 1.0       # |z| 映射到 0~1 的缩放


def _confidence(score):
    return float(min(abs(score) / CONFIDENCE_SCALE, 1.0))


def _suggest_position(score):
    """建议仓位 (0~1), 仅建议非指令。得分越高建议越重。"""
    return float(min(max((score + 1.0) / 2.0, 0.0), 1.0))


def generate_signals(selection_list, holding_codes=None):
    """由选股结果生成信号。

    selection_list: [{code, rank, score, factor_status?, ...}]
    返回: [{code, signal_type, confidence, trigger_factor, position_suggestion}]

    SL-AR-043 §2.6 / §3.1 白名单：仅 factor_status == "admitted" 的条目产信号。
    None / 缺键 / 空串 / "unknown" / "pending" / "no_valid_data" 等一律不产信号，
    不得把无状态或未知态补成准入。分数缺失 / NaN 同样跳过。
    """
    holding_codes = set(holding_codes or [])
    signals = []
    for item in selection_list:
        if item.get("factor_status") != "admitted":
            continue
        code = item["code"]
        raw_score = item.get("score")
        if raw_score is None:
            continue
        try:
            score = float(raw_score)
        except (TypeError, ValueError):
            continue
        if not np.isfinite(score):
            continue
        rank = int(item.get("rank", 999))
        if score >= BUY_SCORE_THRESHOLD:
            stype = "buy"
            trigger = "score_threshold"
        elif score <= SELL_SCORE_THRESHOLD:
            stype = "sell"
            trigger = "score_threshold"
        else:
            stype = "hold"
            trigger = "no_threshold"
        signals.append({
            "code": code,
            "signal_type": stype,
            "confidence": _confidence(score),
            "trigger_factor": trigger,
            "position_suggestion": _suggest_position(score),
        })
    return signals


def gate_and_generate(res):
    """SL-AR-043 §3.2/§3.3 统一门禁：返回可落库的信号列表。

    仅当 res["label"] == "admitted" 且每个 selected 行 factor_status == "admitted"
    时才调用 generate_signals；pending / no_valid_data / 缺键 / 空结果一律返回 []
    （调用方丢弃 label 也不产信号，N5-3）。
    """
    rows = res.get("selected") or []
    if res.get("label") != "admitted" or not rows:
        return []
    if not all(r.get("factor_status") == "admitted" for r in rows):
        return []
    return generate_signals(rows)


def persist(signals, db_path="data/fusiontrader.db"):
    """落库 signals；同日同 (code, signal_type) 去重（N5-4 重入幂等）。"""
    init_schema(db_path)
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    today = ts[:10]
    for s in signals:
        exists = conn.execute(
            "SELECT 1 FROM signals WHERE date(ts)=? AND code=? AND signal_type=? LIMIT 1",
            (today, s["code"], s["signal_type"]),
        ).fetchone()
        if exists:
            continue
        conn.execute(
            """INSERT INTO signals (ts,code,signal_type,confidence,trigger_factor,position_suggestion,source)
               VALUES (?,?,?,?,?,?,?)""",
            (ts, s["code"], s["signal_type"], s["confidence"], s["trigger_factor"],
             s["position_suggestion"], "post_close"),
        )
    conn.commit()
    conn.close()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    from src.selection.engine import run
    codes = sys.argv[1:] or ["sh.600000", "sz.000001"]
    res = run(codes)
    # 门禁（SL-AR-043 §3.3）：读 res["label"] 与行 factor_status（不读 level_tag）；
    # 仅 label=="admitted" 且每个 selected 行 factor_status=="admitted" 才 persist。
    sigs = gate_and_generate(res)
    if sigs:
        persist(sigs)
    for s in sigs:
        print(f"  {s['code']} {s['signal_type']} conf={s['confidence']:.2f} pos={s['position_suggestion']:.2f}")
