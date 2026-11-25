"""Baostock 单会话批量助手。

问题：原 baostock_source 每个调用都 login/logout，批量 5000+ 次会极慢且易触发限流。
本模块登录一次，复用会话完成批量查询，结束时 logout。仅用于 ETL 批量场景。
R1/R5 不受影响：本模块只取原始数据，不计算任何因子/市值。
"""
import baostock as bs
import pandas as pd
from contextlib import contextmanager


class AdjFactorFetchError(RuntimeError):
    """复权因子查询失败哨兵（R1 / C7）。

    与「查询成功 + 确实零事件」严格区分：本异常表示限流 / 超时 / 连接重置 /
    error_code != 0 / 未完成全历史遍历，调用方必须留 NULL 并登记失败清单，
    不得把失败伪装成空 DataFrame 而填入 1.0。
    """

    def __init__(self, code, reason, error_code=None, error_msg=None):
        self.code = code
        self.reason = reason
        self.error_code = error_code
        self.error_msg = error_msg
        super().__init__(
            f"adj_factor fetch failed for {code}: {reason} "
            f"(error_code={error_code!r}, error_msg={error_msg!r})"
        )


@contextmanager
def bao_session(timeout=20, login_retries=6):
    """单会话批量查询。timeout 为 socket 级超时（秒），防止查询无限挂起。

    baostock 服务端会主动断连 / 限流（error_code 10002007），登录阶段加指数退避重试，
    避免整批 4000 只票因开局一次瞬断而全盘失败。查询中途断连由 fetch_* 内的 bao_reset 恢复。
    """
    import socket
    import time as _t
    _prev = socket.getdefaulttimeout()
    socket.setdefaulttimeout(timeout)
    lg = None
    for attempt in range(login_retries):
        try:
            lg = bs.login()
        except Exception:
            lg = None
        if lg is not None and lg.error_code == "0":
            break
        _t.sleep(min(2.0 * (attempt + 1), 12.0))
    else:
        socket.setdefaulttimeout(_prev)
        raise RuntimeError(
            f"baostock login failed after {login_retries} attempts: "
            f"{getattr(lg, 'error_msg', 'no response')}"
        )
    try:
        yield
    finally:
        try:
            bs.logout()
        except Exception:
            pass
        socket.setdefaulttimeout(_prev)


def bao_reset():
    """查询异常（超时/连接重置）后重连，恢复会话可用性。"""
    try:
        bs.logout()
    except Exception:
        pass
    lg = bs.login()
    return lg.error_code == "0"


# baostock query_adjust_factor 的 start_date 缺省为 2015-01-01（服务端常量）。
# 显式拉全历史，避免把「2015 前上市且此后长期无除权」的票误判为「全历史零事件」。
# 实测 start_date 只影响返回哪些事件行，不改变 backAdjustFactor 数值；
# 且全历史首条事件恒为该股上市首日、backAdjustFactor = 1.000000。
ADJ_FACTOR_FULL_START = "1990-01-01"


def fetch_adj_factor_events(code: str, start_date: str = ADJ_FACTOR_FULL_START) -> pd.DataFrame:
    """返回该 code 全历史复权因子事件表 (trade_date, adj_factor)。

    返回空 DataFrame **仅代表**「查询成功（error_code == 0）+ 遍历完成 + 确实零事件」。
    查询失败 / 遍历未完成 / 会话异常：重试后仍失败则抛 AdjFactorFetchError，
    绝不返回空 DataFrame 伪装成功（R1 造数 + C7 来源失真）。
    对齐 fetch_stock_basic 的 transient 重试模式。
    """
    import time as _t
    last_err = ("unknown", None, None)
    rows = None
    fields = None
    for attempt in range(5):
        try:
            rs = bs.query_adjust_factor(code=code, start_date=start_date)
            if rs.error_code != "0":
                last_err = ("query_error", rs.error_code, rs.error_msg)
                _t.sleep(0.3 * (attempt + 1))
                continue
            buf = []
            while rs.error_code == "0" and rs.next():
                buf.append(rs.get_row_data())
            if rs.error_code != "0":
                # next() 中途失败：未完成全历史遍历，不可当作零事件
                last_err = ("iteration_error", rs.error_code, rs.error_msg)
                _t.sleep(0.3 * (attempt + 1))
                bao_reset()
                continue
            rows, fields = buf, rs.fields
            break
        except Exception as exc:
            last_err = ("exception", "EXC", str(exc))
            _t.sleep(1.0)
            bao_reset()
            continue
    if rows is None:
        raise AdjFactorFetchError(code, last_err[0], last_err[1], last_err[2])

    if not rows:
        return pd.DataFrame(columns=["trade_date", "adj_factor"])
    df = pd.DataFrame(rows, columns=fields)
    df = df.rename(columns={"dividOperateDate": "trade_date", "backAdjustFactor": "adj_factor"})
    df["adj_factor"] = pd.to_numeric(df["adj_factor"], errors="coerce")
    return df[["trade_date", "adj_factor"]].drop_duplicates().sort_values("trade_date").reset_index(drop=True)


def fetch_stock_basic(code: str) -> dict:
    """返回单只代码的元数据 (code, code_name, ipoDate, outDate, type, status)。
    Baostock 在并发/限流下会返回非 "0" error_code（结果为空），此处对 transient 错误重试；
    正常空结果（Baostock 确无此代码，如早已退市）不重试。"""
    import time as _t
    for attempt in range(5):
        try:
            rs = bs.query_stock_basic(code=code)
            rows = []
            while rs.error_code == "0" and rs.next():
                rows.append(rs.get_row_data())
        except Exception:
            # 超时/连接重置：会话可能已损坏，重连后再试
            _t.sleep(1.0)
            bao_reset()
            continue
        if rows:
            cols = rs.fields
            return dict(zip(cols, rows[0]))
        if rs.error_code == "0":
            return {}
        _t.sleep(0.3 * (attempt + 1))
    return {}


def fetch_isst_daily(code: str, start: str, end: str):
    """返回 [(trade_date, is_st)]，transient 错误重试；正常空结果返回 []。"""
    import time as _t
    for attempt in range(5):
        try:
            rs = bs.query_history_k_data_plus(
                code, "date,isST", start_date=start, end_date=end,
                frequency="d", adjustflag="3")
            rows = []
            while rs.error_code == "0" and rs.next():
                rows.append(rs.get_row_data())
        except Exception:
            _t.sleep(1.0)
            bao_reset()
            continue
        if rows:
            return [(r[0], 1 if str(r[1]) == "1" else 0) for r in rows if len(r) >= 2]
        if rs.error_code == "0":
            return []
        _t.sleep(0.3 * (attempt + 1))
    return []
