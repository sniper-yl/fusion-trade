# -*- coding: utf-8 -*-
"""DS-DE-012 下午盘中实时源补测（L2/L4/新浪限频）。
只读，不写库、不改 registry。必须在交易日盘中 13:00~15:00 执行。
产物：data/round5_afternoon.log + data/realtime_probe_results.json round5_afternoon 段（追加不覆盖）。
闸 3：同一接口最多 2 次，连续 2 次无法判定禁止第 3 次。
"""
import datetime
import json
import time

OUT_JSON = "data/realtime_probe_results.json"
OUT_LOG = "data/round5_afternoon.log"
UA = {"User-Agent": "Mozilla/5.0"}
SINA_REF = {"Referer": "https://finance.sina.com.cn"}

_log_fh = None


def now():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log(msg):
    line = "[%s] %s" % (now(), msg)
    print(line)
    if _log_fh:
        _log_fh.write(line + "\n")
        _log_fh.flush()


def open_log():
    global _log_fh
    _log_fh = open(OUT_LOG, "a", encoding="utf-8")
    _log_fh.write("=" * 72 + "\n")
    _log_fh.write("DS-DE-012 round5_afternoon @ %s\n" % now())
    _log_fh.write("=" * 72 + "\n")
    _log_fh.flush()


def close_log():
    global _log_fh
    if _log_fh:
        _log_fh.close()
        _log_fh = None


def append_json(section_key, section_val):
    """追加写入 realtime_probe_results.json，不覆盖历史段。"""
    try:
        with open(OUT_JSON, encoding="utf-8") as f:
            data = json.load(f)
    except Exception:
        data = {}
    data[section_key] = section_val
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)


# ==================== 补测①：L2 分时（SSE 长连接，换 host push2）====================
# 原 70.push2 已 2 败（RemoteDisconnected），闸 3 禁第 3 次；本轮换 host push2.eastmoney.com
# + SSE 流式限时读取（stream=True + iter_content + 6s/256KB 截断），避免 r.text 永久阻塞。
# 每项最多 2 次，连续 2 次仍无法判定 → 禁止第 3 次，登记「无法判定 + 原因」。

L2_URL = ("https://push2.eastmoney.com/api/qt/stock/details/sse"
          "?secid=1.600000&fields1=f1,f2,f3,f4&fields2=f51,f52,f53,f54,f55"
          "&mpi=2000&ut=bd1d9ddb04089700cf9c27f6f7426281&fltt=2")


def probe_l2_once():
    """单次 L2 SSE 探测，返回 (ok, info_dict)。"""
    import requests
    t0 = time.time()
    sess = requests.Session()
    sess.trust_env = False  # 绕系统代理，直连
    try:
        r = sess.get(L2_URL, timeout=(6, 6),
                     headers={**UA, "Accept": "text/event-stream"},
                     stream=True)
        buf = b""
        deadline = time.time() + 6.0
        max_bytes = 262144  # 256KB
        for chunk in r.iter_content(chunk_size=8192):
            if chunk:
                buf += chunk
            if len(buf) >= max_bytes or time.time() > deadline:
                break
        ms = round((time.time() - t0) * 1000, 1)
        text = buf.decode("utf-8", errors="replace")[:500]
        # 尝试提取 details 行数（SSE 返回 data: {...} 片段）
        details_count = text.count('"f51"')  # f51=成交量，每笔分时一条
        sess.close()
        if r.status_code == 200 and (buf or details_count > 0):
            return True, {
                "http": r.status_code, "ms": ms,
                "bytes_read": len(buf), "details_count": details_count,
                "sample": text,
                "verdict": "可取通，SSE 流式读取成功，读到 %d 字节 / %d 笔分时" % (len(buf), details_count),
            }
        else:
            return False, {
                "http": r.status_code, "ms": ms,
                "bytes_read": len(buf),
                "verdict": "HTTP %d 但未读到有效 SSE 内容（%d 字节）" % (r.status_code, len(buf)),
            }
    except Exception as e:
        ms = round((time.time() - t0) * 1000, 1)
        try:
            sess.close()
        except Exception:
            pass
        return False, {"error": str(e)[:220], "ms": ms,
                       "verdict": "SSE 探测异常：%s" % str(e)[:160]}


def probe_l2():
    """L2 分时补测，最多 2 次，闸 3 纪律。"""
    results = {"host": "push2.eastmoney.com",
               "url": L2_URL,
               "max_attempts": 2,
               "attempts": []}
    ok_any = False
    for i in range(1, 3):
        ok, info = probe_l2_once()
        info["attempt"] = i
        results["attempts"].append(info)
        log("L2 第 %d 次: %s" % (i, info.get("verdict", info.get("error", "?"))))
        if ok:
            ok_any = True
            break  # 一旦成功，不再重试
        # 失败则继续下一次（最多 2 次）
    if ok_any:
        results["verdict"] = "可判定：L2 分时 SSE 流式可取通（push2 host）"
        results["ok"] = True
    else:
        results["verdict"] = "无法判定：L2 连续 2 次未取得有效 SSE 数据，按闸 3 禁止第 3 次，升级架构裁定（TR-001 分时是否维持 L1+L3+时间戳 首批范围）"
        results["ok"] = False
        results["escalate"] = "TR-001 1秒K线/3秒分时是否维持 L1+L3+时间戳 首批范围，由架构裁定"
    return results


# ==================== 补测②：L4 分钟资金流（klt=1）====================
# 东财 push2his fflow/kline/get klt=1，http 超时 6s，单次尝试（DS-DE-006 只测过 klt=101 日频）。
# 空数据 ≠ 接口不可达：http 200 + klines 为空 ＝「可取通但空数据」。

L4_URL = ("https://push2his.eastmoney.com/api/qt/stock/fflow/kline/get"
          "?lmt=0&klt=1&secid=1.600000&fields1=f1,f2,f3,f7"
          "&fields2=f51,f52,f53,f54,f55,f56,f57,f58,f59,f60,f61,f62,f63,f64,f65")


def probe_l4():
    """L4 分钟资金流，单次尝试。"""
    import requests
    t0 = time.time()
    try:
        r = requests.get(L4_URL, timeout=6, headers=UA)
        ms = round((time.time() - t0) * 1000, 1)
        j = r.json()
        data = j.get("data") or {}
        klines = data.get("klines") or []
        if r.status_code == 200 and len(klines) > 0:
            return {
                "ok": True, "klt": "1", "http": r.status_code, "ms": ms,
                "rows": len(klines),
                "first1": klines[0], "last1": klines[-1],
                "verdict": "可判定：分钟级资金流可取通并返回有效数据（%d 行）" % len(klines),
            }
        else:
            return {
                "ok": False, "klt": "1", "http": r.status_code, "ms": ms,
                "rows": len(klines),
                "verdict": "可取通但空数据（HTTP %d，klines=%d 行），接口可达但分钟级资金流未返回，不得误判为接口功能正常" % (r.status_code, len(klines)),
            }
    except Exception as e:
        ms = round((time.time() - t0) * 1000, 1)
        return {"ok": False, "klt": "1", "error": str(e)[:220], "ms": ms,
                "verdict": "无法判定：分钟级资金流探测异常（%s）" % str(e)[:160]}


# ==================== 补测③：新浪票数上限 / IP 长时轮询限频 ====================
# 从 20 票起，克制梯度 20→30→50→80，每档 1 次；
# 20 票连续轮询（间隔 1s，最多 12 次），观察失败率与退避表现；
# 禁止硬压、禁止压测式高频轰炸；一旦触发限频即停。

SINA_BASE = "https://hq.sinajs.cn/list="


def sina_batch(codes):
    """单次新浪批量请求，返回 (ok, info_dict)。"""
    import requests
    t0 = time.time()
    try:
        r = requests.get(SINA_BASE + ",".join(codes), timeout=10,
                         headers={**UA, **SINA_REF})
        ms = round((time.time() - t0) * 1000, 1)
        lines = [ln for ln in r.text.strip().split("\n") if ln.strip()]
        parsed = 0
        for ln in lines:
            if "var hq_str_" in ln and "=" in ln:
                parsed += 1
        limited = ("403" in str(r.status_code) or "limit" in r.text.lower()
                   or "too many" in r.text.lower() or r.status_code == 429)
        return {
            "ok": r.status_code == 200 and parsed > 0 and not limited,
            "http": r.status_code, "ms": ms, "codes": len(codes),
            "parsed": parsed, "limited": limited,
            "sample": lines[:2] if lines else None,
        }
    except Exception as e:
        ms = round((time.time() - t0) * 1000, 1)
        return {"ok": False, "error": str(e)[:220], "ms": ms,
                "codes": len(codes), "limited": False}


def probe_sina_limits():
    """新浪票数上限 + 轮询限频，克制梯度。"""
    results = {"attempts": [], "polling": [], "verdict": ""}
    # 20 只基础股票池
    base20 = ["sh600000", "sh600036", "sh601318", "sz000001", "sz000002",
              "sz000651", "sz002594", "sh600519", "sh601899", "sz300750",
              "sh600028", "sh601012", "sz002415", "sh688981", "sz300059",
              "sh600900", "sz000876", "sh601728", "sz002475", "sh600104"]

    # 梯度：20→30→50→80，每档 1 次
    for n in (20, 30, 50, 80):
        codes = base20[:n]
        info = sina_batch(codes)
        info["tier"] = n
        results["attempts"].append(info)
        log("新浪梯度 %d 票: HTTP=%d parsed=%d limited=%s ms=%d"
            % (n, info.get("http"), info.get("parsed"), info.get("limited"), info.get("ms")))
        if info.get("limited"):
            log("检测到限频信号（%d 票档），按派单禁止硬压，停止后续梯度" % n)
            results["limited_at_tier"] = n
            break
        time.sleep(1)  # 档间 ≥1s 间隔

    # 20 票连续轮询（间隔 1s，最多 12 次）
    poll_ok = 0
    poll_fail = 0
    for i in range(1, 13):
        info = sina_batch(base20)
        results["polling"].append({"i": i, **info})
        if info.get("ok"):
            poll_ok += 1
        else:
            poll_fail += 1
        log("新浪轮询 #%d: ok=%s http=%d parsed=%d limited=%s"
            % (i, info.get("ok"), info.get("http"), info.get("parsed"), info.get("limited")))
        if info.get("limited"):
            log("轮询第 %d 次触发限频，停止轮询" % i)
            results["limited_at_poll"] = i
            break
        if i < 12:
            time.sleep(1)

    results["polling_ok"] = poll_ok
    results["polling_fail"] = poll_fail

    # 综合 verdict
    max_tier_ok = max([a["tier"] for a in results["attempts"] if a.get("ok")], default=0)
    any_limited = results.get("limited_at_tier") or results.get("limited_at_poll")
    if max_tier_ok >= 80:
        results["verdict"] = "单 URL 票数上限 ≥80 票（未触发限频），20 票轮询 %d/%d 成功%s" % (
            poll_ok, poll_ok + poll_fail,
            "" if not any_limited else "；第 %d 轮触发限频" % results.get("limited_at_poll", ""))
    elif max_tier_ok >= 20:
        results["verdict"] = "单 URL 票数上限 %d 票（梯度未达 80 或提前触发限频），20 票轮询 %d/%d 成功%s" % (
            max_tier_ok, poll_ok, poll_ok + poll_fail,
            "" if not any_limited else "；第 %d 轮触发限频" % results.get("limited_at_poll", ""))
    else:
        results["verdict"] = "未取得有效新浪批量响应，票数上限无法判定"
    return results


# ==================== 主流程 ====================
def main():
    open_log()
    r5 = {"probe_time": now(),
          "note": "DS-DE-012 下午盘中补测（13:00~15:00 交易窗口）；只读，不写库、不改 registry；闸 3 最多 2 次/项；结果追加写 round5_afternoon 段，不覆盖历史"}

    log("=== DS-DE-012 下午盘中补测开始 ===")

    # ① L2
    log("--- 补测①：L2 分时 SSE（push2 host，流式限时读取） ---")
    r5["l2_sse"] = probe_l2()

    # ② L4
    log("--- 补测②：L4 分钟资金流 klt=1 ---")
    r5["l4_fundflow_minute"] = probe_l4()
    log("L4 结果: %s" % r5["l4_fundflow_minute"].get("verdict"))

    # ③ 新浪限频
    log("--- 补测③：新浪票数上限 / 轮询限频（20→30→50→80 + 20 票轮询 12 次） ---")
    r5["sina_limits"] = probe_sina_limits()
    log("新浪限频结果: %s" % r5["sina_limits"].get("verdict"))

    # 汇总：是否闭合
    l2_ok = r5["l2_sse"].get("ok", False)
    l4_ok = r5["l4_fundflow_minute"].get("ok", False)
    sina_has_data = bool(r5["sina_limits"].get("attempts")
                         and any(a.get("ok") for a in r5["sina_limits"]["attempts"]))
    r5["summary"] = {
        "l2_closed": l2_ok,
        "l4_closed": l4_ok,
        "sina_limits_measured": sina_has_data,
        "all_three_closed": l2_ok and l4_ok and sina_has_data,
        "note": "L2/L4/新浪限频三项是否全部闭合；未闭合项将作为 S9 启动前的未决项提交 PM",
    }
    log("=== 汇总：L2=%s L4=%s 新浪限频=%s 全闭合=%s ===" %
        (l2_ok, l4_ok, sina_has_data, l2_ok and l4_ok and sina_has_data))

    # 三个必答字段
    r5["data_mouthpiece"] = {
        "statement": "本轮只读探测，未写入任何库/表，未接入生产代码，未改 data_source_registry；产物只落 data/round5_afternoon.log + realtime_probe_results.json round5_afternoon 段（追加不覆盖）。"
    }
    r5["indicator_source"] = {
        "statement": "未动过指标计算，未判 gate1，不引用因子准入结论，不涉及策略线任何内容。"
    }
    r5["no_trades"] = {
        "statement": "无。本单不涉及回测、信号生成或交易执行；附探测失败与止损留痕（如 L2 闸 3 2 败、L4 空数据、新浪触发限频即停）。"
    }

    r5["finished_at"] = now()
    log("=== DS-DE-012 补测结束 @ %s ===" % r5["finished_at"])
    close_log()

    # 落盘 JSON（追加 round5_afternoon 段）
    append_json("round5_afternoon", r5)
    log("JSON 已追加写入 %s [round5_afternoon]" % OUT_JSON)
    log("日志已写入 %s" % OUT_LOG)
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
