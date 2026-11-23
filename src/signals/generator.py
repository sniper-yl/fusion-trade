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

    selection_list: [{code, rank, score, ...}]
    返回: [{code, signal_type, confidence, trigger_factor, position_suggestion}]
    """
    holding_codes = set(holding_codes or [])
    signals = []
    for item in selection_list:
        code = item["code"]
        score = float(item.get("score", 0.0))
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


def persist(signals, db_path="data/fusiontrader.db"):
    init_schema(db_path)
    conn = get_conn(db_path)
    ts = datetime.datetime.now().isoformat()
    for s in signals:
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
    sigs = generate_signals(res["selected"])
    persist(sigs)
    for s in sigs:
        print(f"  {s['code']} {s['signal_type']} conf={s['confidence']:.2f} pos={s['position_suggestion']:.2f}")
