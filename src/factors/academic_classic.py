"""学术经典 4 因子公式移植（SL-DEV-027）。

来源（逐因子在 docstring 标注文献）
------------------------------------
1. **小市值（SMB）** — Fama & French (1993) "Common risk factors in the returns on
   stocks and bonds", *Journal of Financial Economics* 33(1):3-56。§II 因子构造。
2. **短期反转** — Jegadeesh (1990) "Evidence of Predictable Behavior of Security
   Returns", *Journal of Finance* 45(3):881-898；Jegadeesh & Titman (1993)
   *JF* 48(1):65-91（月度反转口径，1~5 日窗口为短周期标准实现）。
3. **低波动（IVOL/low-vol anomaly）** — Ang, Hodrick, Xing & Zhang (2006)
   "The Cross-Section of Volatility and Expected Returns", *JF* 61(1):259-299。
4. **换手率（流动性/换手溢价）** — Amihud & Mendelson (1986) "Asset pricing and
   the bid-ask spread", *JFE* 17(2):223-249（流动性溢价）；换手率口径见
   Datar, Naik & Radcliffe (1998) "Liquidity and stock returns", *JFM* 1(3):203-219。

**协议**：均为公开学术论文的公开定义，本研究仅移植公式，不引入任何第三方代码/框架/数据。

统一约定
--------
* 输入 `df` 为**单票日线时间序列**（`trade_date/open/high/low/close/volume/amount`）。
* 全部公式**只用 t 日及之前数据**（R1 无前视）。因子值 as-of 固化在最后一行。
* 窗口参数与原文/经典定义一致（详见各函数 docstring）。
* 输出 `pd.Series`，索引与 `df` 对齐；**方向**按各自文献原始定义（不取绝对值、不翻符号）。

`admission="pending"`：未接入验证引擎、未过 gate1、未触样本外（SL-DEV-027 §六）。
"""

from __future__ import annotations

from typing import Dict

import numpy as np
import pandas as pd

SOURCE_GROUP = "academic_classic"
ADMISSION = "pending"
ACADEMIC_COUNT = 4

# 经典窗口参数（与文献一致，禁改）
SMB_WINDOW = 1          # 市值因子：当期流通市值（Fama-French SMB 不设滚动窗口）
REVERSAL_WINDOW = 5     # 短期反转：Jegadeesh(1990) 月度反转；短周期标准实现取 5 日
LOWVOL_WINDOW = 20      # 低波动：Ang et al.(2006) 用月度收益 std；本库月度=20 交易日
TURNOVER_WINDOW = 20    # 换手率：Datar et al.(1998) 月度换手率；本库=20 交易日


def _s(df, col):
    if col not in df.columns:
        raise KeyError(f"academic_classic 需要字段 {col!r}，实际列：{list(df.columns)[:12]}")
    return pd.Series(df[col].to_numpy(dtype=float), index=df.index)


# ===========================================================================
# 1. 小市值（SMB）
# ===========================================================================
def academic_size(df):
    """小市值因子（Fama-French 1993 §II SMB 的规模维度）。

    原文口径（FF1993 §II）：SMB = 小盘组合收益 − 大盘组合收益，
    规模度量用**市值（price × shares）**；单票层面等价信号 = −ln(市值)
    （市值越小信号越大，方向为「小市值溢价」正向）。

    本实现：取 df['circulating_mv']（流通市值），因子值 = −ln(mv)。
    **方向**：值越大 = 市值越小 = 越符合「小市值溢价」假设（正向）。

    窗口：SMB_WINDOW=1（当期市值，无滚动窗口；FF 原文按 6 月末市值分组）。
    """
    mv = _s(df, "circulating_mv")
    return -np.log(mv.where(mv > 0))


# ===========================================================================
# 2. 短期反转
# ===========================================================================
def academic_reversal(df, window: int = REVERSAL_WINDOW):
    """短期反转（Jegadeesh 1990；Jegadeesh-Titman 1993 的短周期实现）。

    原文口径：Jegadeesh(1990) 发现**上月收益与本月收益负相关**（1 月反转）；
    Jegadeesh-Titman(1993) 的 momentum 在 1 月窗口即反转效应。短周期（1~5 日）
    反转是业界标准实现（Lehmann 1990；Nagel 2012）。

    本实现：短期反转信号 = −（过去 window 日累计收益）
              过去累计收益 = close / close.shift(window) − 1
    **方向**：值越大 = 过去跌得越多 = 预期反弹（正向反转假设）。
    窗口：REVERSAL_WINDOW=5（短周期标准值；原文月度口径为 1 个月≈20 日，
          本库提供 5 日短周期版并在 registry 标注口径偏差）。
    """
    c = _s(df, "close")
    past_ret = c / c.shift(window) - 1
    return -past_ret


# ===========================================================================
# 3. 低波动
# ===========================================================================
def academic_lowvol(df, window: int = LOWVOL_WINDOW):
    """低波动异象（Ang, Hodrick, Xing & Zhang 2006）。

    原文口径（AHXZ2006）：按**过去一个月日收益标准差**（idiosyncratic vol 的简化代理）
    分组，低波动组后续收益**高于**高波动组（与 CAPM 预期相反）。

    本实现：因子值 = −std(日收益, window)
              日收益 = close/close.shift(1) − 1
    **方向**：值越大（波动越低）= 越符合低波动溢价假设（正向）。
    窗口：LOWVOL_WINDOW=20（月度=20 交易日，与 AHXZ 的月内日收益 std 一致）。
    """
    c = _s(df, "close")
    ret = c / c.shift(1) - 1
    vol = ret.rolling(window, min_periods=max(5, window // 2)).std()
    return -vol


# ===========================================================================
# 4. 换手率
# ===========================================================================
def academic_turnover(df, window: int = TURNOVER_WINDOW):
    """换手率因子（Amihud-Mendelson 1986 流动性溢价；Datar-Naik-Radcliffe 1998 换手率口径）。

    原文口径：
      * Amihud-Mendelson(1986)：流动性差的资产须以更高预期收益补偿；
      * Datar-Naik-Radcliffe(1998)：**换手率越低 → 流动性越差 → 预期收益越高**
        （换手率与收益负相关），用「月均换手率」度量。

    本实现：换手率 = volume / 流通股本；月度均值 = mean(换手率, window)
              流通股本由 circulating_mv / close 还原（share = mv / price）
    因子值 = −mean(换手率, window)
    **方向**：值越大（换手越低）= 越符合 Datar 的「低换手溢价」假设（正向）。
    窗口：TURNOVER_WINDOW=20（月度=20 交易日，与 Datar 的月度换手率一致）。

    ⚠️ 口径偏差登记：流通股本用 `circulating_mv / close` 间接还原（本库无逐日股本列），
    与直接用 `share_capital.circulating_shares` 存在除权日的轻微差异，已登记。
    """
    v = _s(df, "volume")
    c = _s(df, "close")
    mv = _s(df, "circulating_mv")
    shares = mv / c.replace(0, np.nan)
    turnover = v / shares.replace(0, np.nan)
    turnover = turnover.replace([np.inf, -np.inf], np.nan)
    return -turnover.rolling(window, min_periods=max(5, window // 2)).mean()


FACTOR_FUNCS: Dict[str, callable] = {
    "academic_size": academic_size,
    "academic_reversal": academic_reversal,
    "academic_lowvol": academic_lowvol,
    "academic_turnover": academic_turnover,
}

# 来源文献映射（供 registry / source_verification 引用）
SOURCES = {
    "academic_size": {
        "citation": "Fama & French (1993), JFE 33(1):3-56, §II (SMB)",
        "window": f"当期市值（SMB_WINDOW={SMB_WINDOW}，无滚动）",
        "direction": "小市值溢价（-ln(mv) 越大越符合）",
    },
    "academic_reversal": {
        "citation": "Jegadeesh (1990), JF 45(3):881-898; Jegadeesh & Titman (1993), JF 48(1):65-91",
        "window": f"REVERSAL_WINDOW={REVERSAL_WINDOW} 日（短周期标准；原文月度≈20日，口径偏差已登记）",
        "direction": "短期反转（-过去收益，越大越符合）",
    },
    "academic_lowvol": {
        "citation": "Ang, Hodrick, Xing & Zhang (2006), JF 61(1):259-299",
        "window": f"LOWVOL_WINDOW={LOWVOL_WINDOW} 交易日（月度日收益 std）",
        "direction": "低波动溢价（-std，越大越符合）",
    },
    "academic_turnover": {
        "citation": "Amihud & Mendelson (1986), JFE 17(2):223-249; Datar, Naik & Radcliffe (1998), JFM 1(3):203-219",
        "window": f"TURNOVER_WINDOW={TURNOVER_WINDOW} 交易日（月度换手率）",
        "direction": "低换手溢价（-turnover，越大越符合）",
    },
}