"""GTJA191 注册表（SL-AR-004 架构层）。

国泰君安 191 短周期价量因子（GTJA Alpha191，研报 2017-06-15）。
来源：国泰君安研报《基于短周期价量特征的多因子选股体系——数量化专题之九十三》
      DolphinDB 官方实现（gtja191Alpha 模块，核对版本 2023-01-17）
协议：研报公开公式（仅移植公式定义，不引入任何代码/框架/数据）
本模块只管注册表结构、白名单机制、版本哈希、来源溯源字段。

边界：只写注册表结构文件，不写生产库；不含任何因子计算逻辑；不跑有效性检验。
"""

from __future__ import annotations

import hashlib
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

SOURCE_TIER = "照搬"
VERSION = "1.0.0"
GTJA191_COUNT = 191

# 纯日内/T+1 不可实现处置（派单 §三/§六：剔除 或 统一延迟一日并标注）
# DolphinDB 实现均为日频可算；若原研报有纯日内不可实现者，按 Alpha101 先例处置（KEPT_WITH_CAVEAT + lag=1）
PURE_INTRADAY_REJECTED = []
KEPT_WITH_CAVEAT = []

# 每因子所需输入字段（参考 DolphinDB gtja191Prepare.dos 附录1 入参一览表）
# 字段集合：open, close, high, low, vol, vwap, index_open, index_close, MKT, SMB, HML
_FACTOR_INPUTS = {
    1: ["open", "close", "vol"],
    2: ["close", "high", "low"],
    3: ["close", "high", "low"],
    4: ["close", "vol"],
    5: ["high", "vol"],
    6: ["open", "high"],
    7: ["close", "vol", "vwap"],
    8: ["high", "low", "vwap"],
    9: ["high", "low", "vol"],
    10: ["close"],
    11: ["close", "high", "low", "vol"],
    12: ["open", "close", "vwap"],
    13: ["high", "low", "vwap"],
    14: ["close"],
    15: ["open", "close"],
    16: ["vol", "vwap"],
    17: ["close", "vwap"],
    18: ["close"],
    19: ["close"],
    20: ["close"],
    21: ["close"],
    22: ["close"],
    23: ["close"],
    24: ["close"],
    25: ["close", "vol"],
    26: ["close", "vwap"],
    27: ["close"],
    28: ["close", "high", "low"],
    29: ["close", "vol"],
    30: ["close", "index_close", "MKT", "SMB", "HML"],
    31: ["close"],
    32: ["high", "vol"],
    33: ["close", "low", "vol"],
    34: ["close"],
    35: ["open", "vol"],
    36: ["vol", "vwap"],
    37: ["open", "close"],
    38: ["high"],
    39: ["open", "close", "vol", "vwap"],
    40: ["close", "vol"],
    41: ["vwap"],
    42: ["high", "vol"],
    43: ["close", "vol"],
    44: ["low", "vol", "vwap"],
    45: ["open", "close", "vol", "vwap"],
    46: ["close"],
    47: ["close", "high", "low"],
    48: ["close", "vol"],
    49: ["high", "low"],
    50: ["high", "low"],
    51: ["high", "low"],
    52: ["close", "high", "low"],
    53: ["close"],
    54: ["open", "close"],
    55: ["open", "close", "high", "low"],
    56: ["open", "high", "low", "vol"],
    57: ["close", "high", "low"],
    58: ["close"],
    59: ["close", "high", "low"],
    60: ["close", "high", "low", "vol"],
    61: ["low", "vol", "vwap"],
    62: ["high", "vol"],
    63: ["close"],
    64: ["close", "vol", "vwap"],
    65: ["close"],
    66: ["close"],
    67: ["close"],
    68: ["high", "low", "vol"],
    69: ["open", "high", "low"],
    70: ["vol", "vwap"],
    71: ["close"],
    72: ["close", "high", "low"],
    73: ["close", "vol", "vwap"],
    74: ["low", "vol", "vwap"],
    75: ["open", "close", "index_open", "index_close"],
    76: ["close", "vol"],
    77: ["high", "low", "vol", "vwap"],
    78: ["close", "high", "low"],
    79: ["close"],
    80: ["vol"],
    81: ["vol"],
    82: ["close", "high", "low"],
    83: ["high", "vol"],
    84: ["close", "vol"],
    85: ["close", "vol"],
    86: ["close"],
    87: ["open", "high", "low", "vwap"],
    88: ["close"],
    89: ["close"],
    90: ["vol", "vwap"],
    91: ["close", "low", "vol"],
    92: ["close", "vol", "vwap"],
    93: ["open", "low"],
    94: ["close", "vol"],
    95: ["vol", "vwap"],
    96: ["close", "high", "low"],
    97: ["vol"],
    98: ["close"],
    99: ["close", "vol"],
    100: ["vol"],
    101: ["close", "high", "vol", "vwap"],
    102: ["vol"],
    103: ["low"],
    104: ["close", "high", "vol"],
    105: ["open", "vol"],
    106: ["close"],
    107: ["open", "close", "high", "low"],
    108: ["high", "vol", "vwap"],
    109: ["high", "low"],
    110: ["close", "high", "low"],
    111: ["close", "high", "low", "vol"],
    112: ["close"],
    113: ["close", "vol"],
    114: ["close", "high", "low", "vol", "vwap"],
    115: ["close", "high", "low", "vol"],
    116: ["close"],
    117: ["close", "high", "low", "vol"],
    118: ["open", "high", "low"],
    119: ["open", "vol", "vwap"],
    120: ["close", "vwap"],
    121: ["vol", "vwap"],
    122: ["close"],
    123: ["high", "low", "vol"],
    124: ["close", "vwap"],
    125: ["close", "vol", "vwap"],
    126: ["close", "high", "low"],
    127: ["close"],
    128: ["close", "high", "low", "vol"],
    129: ["close"],
    130: ["high", "low", "vol", "vwap"],
    131: ["close", "vol", "vwap"],
    132: ["vol", "vwap"],
    133: ["high", "low"],
    134: ["close", "vol"],
    135: ["close"],
    136: ["close"],
    137: ["open", "close", "high", "low"],
    138: ["low", "vol", "vwap"],
    139: ["open", "vol"],
    140: ["open", "close", "high", "low", "vol"],
    141: ["high", "vol"],
    142: ["close", "vol"],
    143: ["close"],
    144: ["close", "vol", "vwap"],
    145: ["vol"],
    146: ["close"],
    147: ["close"],
    148: ["open", "vol"],
    149: ["close", "index_close"],
    150: ["close", "high", "low", "vol"],
    151: ["close"],
    152: ["close"],
    153: ["close"],
    154: ["vol", "vwap"],
    155: ["vol"],
    156: ["open", "low", "vwap"],
    157: ["close"],
    158: ["close", "high", "low"],
    159: ["close", "high", "low"],
    160: ["close"],
    161: ["close", "high", "low"],
    162: ["close"],
    163: ["close", "high", "vol", "vwap"],
    164: ["close", "high", "low"],
    165: ["close"],
    166: ["close"],
    167: ["close"],
    168: ["vol"],
    169: ["close"],
    170: ["close", "high", "vol", "vwap"],
    171: ["open", "close", "high", "low"],
    172: ["close", "high", "low"],
    173: ["close"],
    174: ["close"],
    175: ["close", "high", "low"],
    176: ["close", "vol"],
    177: ["high"],
    178: ["close", "vol"],
    179: ["low", "vol", "vwap"],
    180: ["close", "vol"],
    181: ["close", "index_close"],
    182: ["open", "close", "index_open", "index_close"],
    183: ["close"],
    184: ["open", "close"],
    185: ["open", "close"],
    186: ["close", "high", "low"],
    187: ["open", "high"],
    188: ["high", "low"],
    189: ["close"],
    190: ["close"],
    191: ["close", "high", "low", "vol"],
}

# 从 DolphinDB 源码提取的公式文本（逐字复制，保留原始注释格式）
_GTJA_FORMULAS = {
    1: "-1 * CORR(RANK(DELTA(LOG(VOLUME), 1)), RANK(((CLOSE - OPEN) / OPEN)), 6)",
    2: "-1 * DELTA((((CLOSE - LOW) - (HIGH - CLOSE)) / (HIGH - LOW)), 1)",
    3: "SUM((CLOSE=DELAY(CLOSE,1)?0:CLOSE-(CLOSE>DELAY(CLOSE,1)?MIN(LOW,DELAY(CLOSE,1)):MAX(HIGH,DELAY(CLOSE,1)))),6)",
    4: "((((SUM(CLOSE, 8) / 8) + STD(CLOSE, 8)) < (SUM(CLOSE, 2) / 2)) ? (-1 * 1) : (((SUM(CLOSE, 2) / 2) < ((SUM(CLOSE, 8) / 8) - STD(CLOSE, 8))) ? 1 : (((1 < (VOLUME / MEAN(VOLUME,20))) || ((VOLUME / MEAN(VOLUME,20)) == 1)) ? 1 : (-1 * 1))))",
    5: "-1 * TSMAX(CORR(TSRANK(VOLUME, 5), TSRANK(HIGH, 5), 5), 3)",
    6: "(RANK(SIGN(DELTA((((OPEN * 0.85) + (HIGH * 0.15))), 4)))* -1)",
    7: "((RANK(MAX((VWAP - CLOSE), 3)) + RANK(MIN((VWAP - CLOSE), 3))) * RANK(DELTA(VOLUME, 3)))",
    8: "RANK(DELTA(((((HIGH + LOW) / 2) * 0.2) + (VWAP * 0.8)), 4) * -1)",
    9: "SMA(((HIGH+LOW)/2-(DELAY(HIGH,1)+DELAY(LOW,1))/2)*(HIGH-LOW)/VOLUME,7,2)",
    10: "(RANK(MAX(((RET < 0) ? STD(RET, 20) : CLOSE)^2),5))",
    11: "SUM(((CLOSE-LOW)-(HIGH-CLOSE))./(HIGH-LOW).*VOLUME,6)",
    12: "(RANK((OPEN - (SUM(VWAP, 10) / 10)))) * (-1 * (RANK(ABS((CLOSE - VWAP)))))",
    13: "(((HIGH * LOW)^0.5) - VWAP)",
    14: "CLOSE-DELAY(CLOSE,5)",
    15: "OPEN/DELAY(CLOSE,1)-1",
    16: "(-1 * TSMAX(RANK(CORR(RANK(VOLUME), RANK(VWAP), 5)), 5))",
    17: "RANK((VWAP - MAX(VWAP, 15)))^DELTA(CLOSE, 5)",
    18: "CLOSE/DELAY(CLOSE,5)",
    19: "(CLOSE<DELAY(CLOSE,5)?(CLOSE-DELAY(CLOSE,5))/DELAY(CLOSE,5):(CLOSE=DELAY(CLOSE,5)?0:(CLOSE-DELAY(CLOSE,5))/CLOSE))",
    20: "(CLOSE-DELAY(CLOSE,6))/DELAY(CLOSE,6)*100",
    21: "REGBETA(MEAN(CLOSE,6),SEQUENCE(6))",
    22: "SMEAN(((CLOSE-MEAN(CLOSE,6))/MEAN(CLOSE,6)-DELAY((CLOSE-MEAN(CLOSE,6))/MEAN(CLOSE,6),3)),12,1)",
    23: "SMA((CLOSE>DELAY(CLOSE,1)?STD(CLOSE:20),0),20,1)/(SMA((CLOSE>DELAY(CLOSE,1)?STD(CLOSE,20):0),20,1 )+SMA((CLOSE<=DELAY(CLOSE,1)?STD(CLOSE,20):0),20,1))*100",
    24: "SMA(CLOSE-DELAY(CLOSE,5),5,1)",
    25: "((-1 * RANK((DELTA(CLOSE, 7) * (1 - RANK(DECAYLINEAR((VOLUME / MEAN(VOLUME,20)), 9)))))) * (1 + RANK(SUM(RET, 250))))",
    26: "((((SUM(CLOSE, 7) / 7) - CLOSE)) + ((CORR(VWAP, DELAY(CLOSE, 5), 230))))",
    27: "WMA((CLOSE-DELAY(CLOSE,3))/DELAY(CLOSE,3)*100+(CLOSE-DELAY(CLOSE,6))/DELAY(CLOSE,6)*100,12)",
    28: "3*SMA((CLOSE-TSMIN(LOW,9))/(TSMAX(HIGH,9)-TSMIN(LOW,9))*100,3,1)-2*SMA(SMA((CLOSE-TSMIN(LOW,9))/(MAX(HIGH,9)-TSMAX(LOW,9))*100,3,1),3,1)",
    29: "(CLOSE-DELAY(CLOSE,6))/DELAY(CLOSE,6)*VOLUME",
    30: "WMA((REGRESI(CLOSE/DELAY(CLOSE)-1,MKT,SMB,HML，60))^2,20)",
    31: "(CLOSE-MEAN(CLOSE,12))/MEAN(CLOSE,12)*100",
    32: "(-1 * SUM(RANK(CORR(RANK(HIGH), RANK(VOLUME), 3)), 3))",
    33: "((((-1 * TSMIN(LOW, 5)) + DELAY(TSMIN(LOW, 5), 5)) * RANK(((SUM(RET, 240) - SUM(RET, 20)) / 220))) * TSRANK(VOLUME, 5))",
    34: "MEAN(CLOSE,12)/CLOSE",
    35: "(MIN(RANK(DECAYLINEAR(DELTA(OPEN, 1), 15)), RANK(DECAYLINEAR(CORR((VOLUME), ((OPEN * 0.65) + (OPEN *0.35)), 17),7))) * -1)",
    36: "RANK(SUM(CORR(RANK(VOLUME), RANK(VWAP), 6), 2))",
    37: "(-1 * RANK(((SUM(OPEN, 5) * SUM(RET, 5)) - DELAY((SUM(OPEN, 5) * SUM(RET, 5)), 10))))",
    38: "(((SUM(HIGH, 20) / 20) < HIGH) ? (-1 * DELTA(HIGH, 2)) : 0)",
    39: "(((RANK(DECAYLINEAR(DELTA((CLOSE), 2),8)) - RANK(DECAYLINEAR(CORR(((VWAP * 0.3) + (OPEN * 0.7)), SUM(MEAN(VOLUME,180), 37), 14), 12))) * -1)",
    40: "SUM((CLOSE>DELAY(CLOSE,1)?VOLUME:0),26)/SUM((CLOSE<=DELAY(CLOSE,1)?VOLUME:0),26)*100",
    41: "(RANK(MAX(DELTA((VWAP), 3), 5))* -1)",
    42: "(-1 * RANK(STD(HIGH, 10))) * CORR(HIGH, VOLUME, 10)",
    43: "SUM((CLOSE>DELAY(CLOSE,1)?VOLUME:(CLOSE<DELAY(CLOSE,1)?-VOLUME:0)),6)",
    44: "(TSRANK(DECAYLINEAR(CORR(((LOW )), MEAN(VOLUME,10), 7), 6),4) + TSRANK(DECAYLINEAR(DELTA((VWAP), 3), 10), 15))",
    45: "(RANK(DELTA((((CLOSE * 0.6) + (OPEN *0.4))), 1)) * RANK(CORR(VWAP, MEAN(VOLUME,150), 15)))",
    46: "(MEAN(CLOSE,3)+MEAN(CLOSE,6)+MEAN(CLOSE,12)+MEAN(CLOSE,24))/(4*CLOSE)",
    47: "SMA((TSMAX(HIGH,6)-CLOSE)/(TSMAX(HIGH,6)-TSMIN(LOW,6))*100,9,1)",
    48: "(-1*((RANK(((SIGN((CLOSE - DELAY(CLOSE, 1))) + SIGN((DELAY(CLOSE, 1) - DELAY(CLOSE, 2)))) + SIGN((DELAY(CLOSE, 2) - DELAY(CLOSE, 3)))))) * SUM(VOLUME, 5)) / SUM(VOLUME, 20))",
    49: "SUM(((HIGH+LOW)>=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)/(SUM(((HIGH+LOW)>=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)+SUM(((HIGH+LOW)<=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12))",
    50: "SUM(((HIGH+LOW)<=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)/(SUM(((HIGH+LOW)<=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)+SUM(((HIGH+LOW)>=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12))-SUM(((HIGH+LOW)>=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)/(SUM(((HIGH+LOW)>=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)+SUM(((HIGH+LOW)<=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12))",
    51: "SUM(((HIGH+LOW)<=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)/(SUM(((HIGH+LOW)<=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12)+SUM(((HIGH+LOW)>=(DELAY(HIGH,1)+DELAY(LOW,1))?0:MAX(ABS(HIGH-DELAY(HIGH,1)),ABS(LOW-DELAY(LOW,1)))),12))",
    52: "SUM(MAX(0,HIGH-DELAY((HIGH+LOW+CLOSE)/3,1)),26)/SUM(MAX(0,DELAY((HIGH+LOW+CLOSE)/3,1)-L),26)* 100",
    53: "COUNT(CLOSE>DELAY(CLOSE,1),12)/12*100",
    54: "(-1 * RANK((STD(ABS(CLOSE - OPEN)) + (CLOSE - OPEN)) + CORR(CLOSE, OPEN,10)))",
    55: "SUM(16*(CLOSE-DELAY(CLOSE,1)+(CLOSE-OPEN)/2+DELAY(CLOSE,1)-DELAY(OPEN,1))/((ABS(HIGH-DELAY(CLOSE, 1))>ABS(LOW-DELAY(CLOSE,1)) & ABS(HIGH-DELAY(CLOSE,1))>ABS(HIGH-DELAY(LOW,1))?ABS(HIGH-DELAY(CLOSE,1))+ABS(LOW-DELAY(CLOSE,1))/2+ABS(DELAY(CLOSE,1)-DELAY(OPEN,1))/4:(ABS(LOW-DELAY(CLOSE,1))>ABS(HIGH-DELAY(LOW,1)) & ABS(LOW-DELAY(CLOSE,1))>ABS(HIGH-DELAY(CLOSE,1))?ABS(LOW-DELAY(CLOSE,1))+ABS(HIGH-DELAY(CLOSE,1))/2+ABS(DELAY(CLOSE,1)-DELAY(OPEN,1))/4:ABS(HIGH-DELAY(LOW,1))+ABS(DELAY(CLOSE,1)-DELAY(OPEN,1))/4)))*MAX(ABS(HIGH-DELAY(CLOSE,1)),ABS(LOW-DELAY(CLOSE,1))),20)",
    56: "(RANK((OPEN - TSMIN(OPEN, 12))) < RANK((RANK(CORR(SUM(((HIGH + LOW) / 2), 19), SUM(MEAN(VOLUME,40), 19), 13))^5)))",
    57: "SMA((CLOSE-TSMIN(LOW,9))/(TSMAX(HIGH,9)-TSMIN(LOW,9))*100,3,1)",
    58: "COUNT(CLOSE>DELAY(CLOSE,1),20)/20*100",
    59: "SUM((CLOSE=DELAY(CLOSE,1)?0:CLOSE-(CLOSE>DELAY(CLOSE,1)?MIN(LOW,DELAY(CLOSE,1)):MAX(HIGH,DELAY(CLOSE,1)))),20)",
    60: "SUM(((CLOSE-LOW)-(HIGH-CLOSE))./(HIGH-LOW).*VOLUME,20)",
    61: "(MAX(RANK(DECAYLINEAR(DELTA(VWAP, 1), 12)), RANK(DECAYLINEAR(RANK(CORR((LOW),MEAN(VOLUME,80), 8)), 17))) * -1)",
    62: "(-1 * CORR(HIGH, RANK(VOLUME), 5))",
    63: "SMA(MAX(CLOSE-DELAY(CLOSE,1),0),6,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),6,1)*100",
    64: "(MAX(RANK(DECAYLINEAR(CORR(RANK(VWAP), RANK(VOLUME), 4), 4)), RANK(DECAYLINEAR(MAX(CORR(RANK(CLOSE), RANK(MEAN(VOLUME,60)), 4), 13), 14))) * -1)",
    65: "MEAN(CLOSE,6)/CLOSE",
    66: "(CLOSE-MEAN(CLOSE,6))/MEAN(CLOSE,6)*100",
    67: "SMA(MAX(CLOSE-DELAY(CLOSE,1),0),24,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),24,1)*100",
    68: "SMA(((HIGH+LOW)/2-(DELAY(HIGH,1)+DELAY(LOW,1))/2)*(HIGH-LOW)/VOLUME,15,2)",
    69: "(SUM(DTM,20)>SUM(DBM,20) ? (SUM(DTM,20)-SUM(DBM,20))/SUM(DTM,20) : (SUM(DTM,20)=SUM(DBM,20) ? 0:(SUM(DTM,20)-SUM(DBM,20))/SUM(DBM,20)))",
    70: "STD(AMOUNT,6)",
    71: "(CLOSE-MEAN(CLOSE,24))/MEAN(CLOSE,24)*100",
    72: "SMA((TSMAX(HIGH,6)-CLOSE)/(TSMAX(HIGH,6)-TSMIN(LOW,6))*100,15,1)",
    73: "((TSRANK(DECAYLINEAR(DECAYLINEAR(CORR((CLOSE), VOLUME, 10), 16), 4), 5) - RANK(DECAYLINEAR(CORR(VWAP, MEAN(VOLUME,30), 4),3))) * -1)",
    74: "(RANK(CORR(SUM(((LOW * 0.35) + (VWAP * 0.65)), 20), SUM(MEAN(VOLUME,40), 20), 7)) + RANK(CORR(RANK(VWAP), RANK(VOLUME), 6)))",
    75: "COUNT(CLOSE>OPEN & BANCHMARKINDEXCLOSE<BANCHMARKINDEXOPEN,50)/COUNT(BANCHMARKINDEXCLOSE<BANCHMARKINDEXOPEN,50)",
    76: "STD(ABS((CLOSE/DELAY(CLOSE,1)-1))/VOLUME,20)/MEAN(ABS((CLOSE/DELAY(CLOSE,1)-1))/VOLUME,20)",
    77: "MIN(RANK(DECAYLINEAR(((((HIGH + LOW) / 2) + HIGH) - (VWAP + HIGH)), 20)), RANK(DECAYLINEAR(CORR(((HIGH + LOW) / 2), MEAN(VOLUME,40), 3), 6)))",
    78: "((HIGH+LOW+CLOSE)/3-MA((HIGH+LOW+CLOSE)/3,12))/(0.015*MEAN(ABS(CLOSE-MEAN((HIGH+LOW+CLOSE)/3,12)),12))",
    79: "SMA(MAX(CLOSE-DELAY(CLOSE,1),0),12,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),12,1)*100",
    80: "(VOLUME-DELAY(VOLUME,5))/DELAY(VOLUME,5)*100",
    81: "SMA(VOLUME,21,2)",
    82: "SMA((TSMAX(HIGH,6)-CLOSE)/(TSMAX(HIGH,6)-TSMIN(LOW,6))*100,20,1)",
    83: "(-1 * RANK(COVIANCE(RANK(HIGH), RANK(VOLUME), 5)))",
    84: "SUM((CLOSE>DELAY(CLOSE,1)?VOLUME:(CLOSE<DELAY(CLOSE,1)?-VOLUME:0)),20)",
    85: "(TSRANK((VOLUME / MEAN(VOLUME,20)), 20) * TSRANK((-1 * DELTA(CLOSE, 7)), 8))",
    86: "((0.25 < (((DELAY(CLOSE, 20) - DELAY(CLOSE, 10)) / 10) - ((DELAY(CLOSE, 10) - CLOSE) / 10))) ? (-1 * 1) : (((((DELAY(CLOSE, 20) - DELAY(CLOSE, 10)) / 10) - ((DELAY(CLOSE, 10) - CLOSE) / 10)) < 0) ? 1 : ((-1 * 1) * (CLOSE - DELAY(CLOSE, 1)))))",
    87: "((RANK(DECAYLINEAR(DELTA(VWAP, 4), 7)) + TSRANK(DECAYLINEAR(((((LOW * 0.9) + (LOW * 0.1)) - VWAP) / (OPEN - ((HIGH + LOW) / 2))), 11), 7)) * -1)",
    88: "(CLOSE-DELAY(CLOSE,20))/DELAY(CLOSE,20)*100",
    89: "2*(SMA(CLOSE,13,2)-SMA(CLOSE,27,2)-SMA(SMA(CLOSE,13,2)-SMA(CLOSE,27,2),10,2))",
    90: "(RANK(CORR(RANK(VWAP), RANK(VOLUME), 5)) * -1)",
    91: "((RANK((CLOSE - MAX(CLOSE, 5)))*RANK(CORR((MEAN(VOLUME,40)), LOW, 5))) * -1)",
    92: "(MAX(RANK(DECAYLINEAR(DELTA(((CLOSE * 0.35) + (VWAP *0.65)), 2), 3)), TSRANK(DECAYLINEAR(ABS(CORR((MEAN(VOLUME,180)), CLOSE, 13)), 5), 15)) * -1)",
    93: "SUM((OPEN>=DELAY(OPEN,1)?0:MAX((OPEN-LOW),(OPEN-DELAY(OPEN,1)))),20)",
    94: "SUM((CLOSE>DELAY(CLOSE,1)?VOLUME:(CLOSE<DELAY(CLOSE,1)?-VOLUME:0)),30)",
    95: "STD(AMOUNT,20)",
    96: "SMA(SMA((CLOSE-TSMIN(LOW,9))/(TSMAX(HIGH,9)-TSMIN(LOW,9))*100,3,1),3,1)",
    97: "STD(VOLUME,10)",
    98: "((((DELTA((SUM(CLOSE, 100) / 100), 100) / DELAY(CLOSE, 100)) < 0.05) || ((DELTA((SUM(CLOSE, 100) / 100), 100) / DELAY(CLOSE, 100)) == 0.05)) ? (-1 * (CLOSE - TSMIN(CLOSE, 100))) : (-1 * DELTA(CLOSE, 3)))",
    99: "(-1 * RANK(COVIANCE(RANK(CLOSE), RANK(VOLUME), 5)))",
    100: "STD(VOLUME,20)",
    101: "((RANK(CORR(CLOSE, SUM(MEAN(VOLUME,30), 37), 15)) < RANK(CORR(RANK(((HIGH * 0.1) + (VWAP * 0.9))), RANK(VOLUME), 11))) * -1)",
    102: "SMA(MAX(VOLUME-DELAY(VOLUME,1),0),6,1)/SMA(ABS(VOLUME-DELAY(VOLUME,1)),6,1)*100",
    103: "((20-LOWDAY(LOW,20))/20)*100",
    104: "(-1 * (DELTA(CORR(HIGH, VOLUME, 5), 5) * RANK(STD(CLOSE, 20))))",
    105: "(-1 * CORR(RANK(OPEN), RANK(VOLUME), 10))",
    106: "CLOSE-DELAY(CLOSE,20)",
    107: "(((-1 * RANK((OPEN - DELAY(HIGH, 1)))) * RANK((OPEN - DELAY(CLOSE, 1)))) * RANK((OPEN - DELAY(LOW, 1))))",
    108: "((RANK((HIGH - MIN(HIGH, 2)))^RANK(CORR((VWAP), (MEAN(VOLUME,120)), 6))) * -1)",
    109: "SMA(HIGH-LOW,10,2)/SMA(SMA(HIGH-LOW,10,2),10,2)",
    110: "SUM(MAX(0,HIGH-DELAY(CLOSE,1)),20)/SUM(MAX(0,DELAY(CLOSE,1)-LOW),20)*100",
    111: "SMA(VOL*((CLOSE-LOW)-(HIGH-CLOSE))/(HIGH-LOW),11,2)-SMA(VOL*((CLOSE-LOW)-(HIGH-CLOSE))/(HIGH-LOW),4,2)",
    112: "(SUM((CLOSE-DELAY(CLOSE,1)>0?CLOSE-DELAY(CLOSE,1):0),12)-SUM((CLOSE-DELAY(CLOSE,1)<0?ABS(CLOSE-DELAY(CLOSE,1)):0),12))/(SUM((CLOSE-DELAY(CLOSE,1)>0?CLOSE-DELAY(CLOSE,1):0),12)+SUM((CLOSE-DELAY(CLOSE,1)<0?ABS(CLOSE-DELAY(CLOSE,1)):0),12))*100",
    113: "(-1 * ((RANK((SUM(DELAY(CLOSE, 5), 20) / 20)) * CORR(CLOSE, VOLUME, 2)) * RANK(CORR(SUM(CLOSE, 5), SUM(CLOSE, 20), 2))))",
    114: "(RANK(DELAY(((HIGH - LOW) / (SUM(CLOSE, 5) / 5)), 2)) * RANK(RANK(VOLUME))) / (((HIGH - LOW) / (SUM(CLOSE, 5) / 5)) / (VWAP - CLOSE))",
    115: "(RANK(CORR(((HIGH * 0.9) + (CLOSE * 0.1)), MEAN(VOLUME,30), 10))^RANK(CORR(TSRANK(((HIGH + LOW) / 2), 4), TSRANK(VOLUME, 10), 7)))",
    116: "REGBETA(CLOSE,SEQUENCE,20)",
    117: "((TSRANK(VOLUME, 32) * (1 - TSRANK(((CLOSE + HIGH) - LOW), 16))) * (1 - TSRANK(RET, 32)))",
    118: "SUM(HIGH-OPEN,20)/SUM(OPEN-LOW,20)*100",
    119: "(RANK(DECAYLINEAR(CORR(VWAP, SUM(MEAN(VOLUME,5), 26), 5), 7)) - RANK(DECAYLINEAR(TSRANK(MIN(CORR(RANK(OPEN), RANK(MEAN(VOLUME,15)), 21), 9), 7), 8)))",
    120: "(VWAP - CLOSE) / DECAYLINEAR(RANK(TSMAX(CLOSE, 30)),2)",
    121: "((RANK((VWAP - MIN(VWAP, 12)))^TSRANK(CORR(TSRANK(VWAP, 20), TSRANK(MEAN(VOLUME,60), 2), 18), 3)) * -1)",
    122: "(SMA(SMA(SMA(LOG(CLOSE),13,2),13,2),13,2)-DELAY(SMA(SMA(SMA(LOG(CLOSE),13,2),13,2),13,2),1))/DELAY(SM A(SMA(SMA(LOG(CLOSE),13,2),13,2),13,2),1)",
    123: "((RANK(CORR(SUM(((HIGH + LOW) / 2), 20), SUM(MEAN(VOLUME,60), 20), 9)) < RANK(CORR(LOW, VOLUME, 6))) * -1)",
    124: "(CLOSE - VWAP) / DECAYLINEAR(RANK(TSMAX(CLOSE, 30)),2)",
    125: "(RANK(DECAYLINEAR(CORR((VWAP), MEAN(VOLUME,80),17), 20)) / RANK(DECAYLINEAR(DELTA(((CLOSE * 0.5) + (VWAP * 0.5)), 3), 16)))",
    126: "(CLOSE+HIGH+LOW)/3",
    127: "(MEAN((100*(CLOSE-MAX(CLOSE,12))/(MAX(CLOSE,12)))^2))^(1/2)",
    128: "100-(100/(1+SUM(((HIGH+LOW+CLOSE)/3>DELAY((HIGH+LOW+CLOSE)/3,1)?(HIGH+LOW+CLOSE)/3*VOLUME:0),14)/SUM(((HIGH+LOW+CLOSE)/3<DELAY((HIGH+LOW+CLOSE)/3,1)?(HIGH+LOW+CLOSE)/3*VOLUME:0), 14)))",
    129: "SUM((CLOSE-DELAY(CLOSE,1)<0?ABS(CLOSE-DELAY(CLOSE,1)):0),12)",
    130: "(RANK(DECAYLINEAR(CORR(((HIGH + LOW) / 2), MEAN(VOLUME,40), 9), 10)) / RANK(DECAYLINEAR(CORR(RANK(VWAP), RANK(VOLUME), 7),3)))",
    131: "(RANK(DELAT(VWAP, 1))^TSRANK(CORR(CLOSE,MEAN(VOLUME,50), 18), 18))",
    132: "MEAN(AMOUNT,20)",
    133: "((20-HIGHDAY(HIGH,20))/20)*100-((20-LOWDAY(LOW,20))/20)*100",
    134: "(CLOSE-DELAY(CLOSE,12))/DELAY(CLOSE,12)*VOLUME",
    135: "SMA(DELAY(CLOSE/DELAY(CLOSE,20),1),20,1)",
    136: "((-1 * RANK(DELTA(RET, 3))) * CORR(OPEN, VOLUME, 10))",
    137: "16*(CLOSE-DELAY(CLOSE,1)+(CLOSE-OPEN)/2+DELAY(CLOSE,1)-DELAY(OPEN,1))/((ABS(HIGH-DELAY(CLOSE, 1))>ABS(LOW-DELAY(CLOSE,1)) & ABS(HIGH-DELAY(CLOSE,1))>ABS(HIGH-DELAY(LOW,1))?ABS(HIGH-DELAY(CLOSE,1))+ABS(LOW-DELAY(CLOSE,1))/2+ABS(DELAY(CLOSE,1)-DELAY(OPEN,1))/4:(ABS(LOW-DELAY(CLOSE,1))>ABS(HIGH-DELAY(LOW,1)) & ABS(LOW-DELAY(CLOSE,1))>ABS(HIGH-DELAY(CLOSE,1))?ABS(LOW-DELAY(CLOSE,1))+ABS(HIGH-DELAY(CLOSE,1))/2+ABS(DELAY(CLOSE,1)-DELAY(OPEN,1))/4:ABS(HIGH-DELAY(LOW,1))+ABS(DELAY(CLOSE,1)-DELAY(OPEN,1))/4)))*MAX(ABS(HIGH-DELAY(CLOSE,1)),ABS(LOW-DELAY(CLOSE,1)))",
    138: "((RANK(DECAYLINEAR(DELTA((((LOW * 0.7) + (VWAP *0.3))), 3), 20)) - TSRANK(DECAYLINEAR(TSRANK(CORR(TSRANK(LOW, 8), TSRANK(MEAN(VOLUME,60), 17), 5), 19), 16), 7)) * -1)",
    139: "(-1 * CORR(OPEN, VOLUME, 10))",
    140: "MIN(RANK(DECAYLINEAR(((RANK(OPEN) + RANK(LOW)) - (RANK(HIGH) + RANK(CLOSE))), 8)), TSRANK(DECAYLINEAR(CORR(TSRANK(CLOSE, 8), TSRANK(MEAN(VOLUME,60), 20), 8), 7), 3))",
    141: "(RANK(CORR(RANK(HIGH), RANK(MEAN(VOLUME,15)), 9))* -1)",
    142: "(((-1 * RANK(TSRANK(CLOSE, 10))) * RANK(DELTA(DELTA(CLOSE, 1), 1))) * RANK(TSRANK((VOLUME /MEAN(VOLUME,20)), 5)))",
    143: "CLOSE>DELAY(CLOSE,1)?(CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)*SELF:SELF",
    144: "SUMIF(ABS(CLOSE/DELAY(CLOSE,1)-1)/AMOUNT,20,CLOSE<DELAY(CLOSE, 1))/COUNT(CLOSE<DELAY(CLOSE, 1),20)",
    145: "(MEAN(VOLUME,9)-MEAN(VOLUME,26))/MEAN(VOLUME,12)*100",
    146: "MEAN((CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)-SMA((CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1),61,2),20)*(( CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)-SMA((CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1),61,2))/SMA(((CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)-((CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)-SMA((CLOSE-DELAY(CLOSE, 1))/DELAY(CLOSE,1),61,2)))^2,60)",
    147: "REGBETA(MEAN(CLOSE,12),SEQUENCE(12))",
    148: "((RANK(CORR((OPEN), SUM(MEAN(VOLUME,60), 9), 6)) < RANK((OPEN - TSMIN(OPEN, 14)))) * -1)",
    149: "REGBETA(FILTER(CLOSE/DELAY(CLOSE,1)-1,BANCHMARKINDEXCLOSE<DELAY(BANCHMARKINDEXCLOSE,1) ),FILTER(BANCHMARKINDEXCLOSE/DELAY(BANCHMARKINDEXCLOSE,1)-1,BANCHMARKINDEXCLOSE<DELAY(BANCHMARKINDEXCLOSE,1)),252)",
    150: "(CLOSE+HIGH+LOW)/3*VOLUME",
    151: "SMA(CLOSE-DELAY(CLOSE,20),20,1)",
    152: "SMA(MEAN(DELAY(SMA(DELAY(CLOSE/DELAY(CLOSE,9),1),9,1),1),12)-MEAN(DELAY(SMA(DELAY(CLOSE/DELAY (CLOSE,9),1),9,1),1),26),9,1)",
    153: "(MEAN(CLOSE,3)+MEAN(CLOSE,6)+MEAN(CLOSE,12)+MEAN(CLOSE,24))/4",
    154: "(((VWAP - MIN(VWAP, 16))) < (CORR(VWAP, MEAN(VOLUME,180), 18)))",
    155: "SMA(VOLUME,13,2)-SMA(VOLUME,27,2)-SMA(SMA(VOLUME,13,2)-SMA(VOLUME,27,2),10,2)",
    156: "(MAX(RANK(DECAYLINEAR(DELTA(VWAP, 5), 3)), RANK(DECAYLINEAR(((DELTA(((OPEN * 0.15) + (LOW *0.85)), 2) / ((OPEN * 0.15) + (LOW * 0.85))) * -1), 3))) * -1)",
    157: "(MIN(PROD(RANK(RANK(LOG(SUM(TSMIN(RANK(RANK((-1 * RANK(DELTA((CLOSE - 1), 5))))), 2), 1)))), 1), 5) + TSRANK(DELAY((-1 * RET), 6), 5))",
    158: "((HIGH-SMA(CLOSE,15,2))-(LOW-SMA(CLOSE,15,2)))/CLOSE",
    159: "((CLOSE-SUM(MIN(LOW,DELAY(CLOSE,1)),6))/SUM(MAX(HGIH,DELAY(CLOSE,1))-MIN(LOW,DELAY(CLOSE,1)),6) *12*24+(CLOSE-SUM(MIN(LOW,DELAY(CLOSE,1)),12))/SUM(MAX(HGIH,DELAY(CLOSE,1))-MIN(LOW,DELAY(CLOSE,1)),12)*6*24+(CLOSE-SUM(MIN(LOW,DELAY(CLOSE,1)),24))/SUM(MAX(HGIH,DELAY(CLOSE,1))-MIN(LOW,DELAY(CLOSE,1)),24)*6*24)*100/(6*12+6*24+12*24)",
    160: "SMA((CLOSE<=DELAY(CLOSE,1)?STD(CLOSE,20):0),20,1)",
    161: "MEAN(MAX(MAX((HIGH-LOW),ABS(DELAY(CLOSE,1)-HIGH)),ABS(DELAY(CLOSE,1)-LOW)),12)",
    162: "(SMA(MAX(CLOSE-DELAY(CLOSE,1),0),12,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),12,1)*100-MIN(SMA(MAX(CLOSE-DELAY(CLOSE,1),0),12,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),12,1)*100,12))/(MAX(SMA(MAX(CLOSE-DELAY(CLOSE,1),0),12,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),12,1)*100,12)-MIN(SMA(MAX(CLOSE-DELAY(CLOSE,1),0),12,1)/SMA(ABS(CLOSE-DELAY(CLOSE,1)),12,1)*100,12))",
    163: "RANK(((((-1 * RET) * MEAN(VOLUME,20)) * VWAP) * (HIGH - CLOSE)))",
    164: "SMA((((CLOSE>DELAY(CLOSE,1))?1/(CLOSE-DELAY(CLOSE,1)):1)-MIN(((CLOSE>DELAY(CLOSE,1))?1/(CLOSE-DELAY(CLOSE,1)):1),12))/(HIGH-LOW)*100,13,2)",
    165: "MAX(SUMAC(CLOSE-MEAN(CLOSE,48)))-MIN(SUMAC(CLOSE-MEAN(CLOSE,48)))/STD(CLOSE,48)",
    166: "-20* ( 20-1 ) ^1.5*SUM(CLOSE/DELAY(CLOSE,1)-1-MEAN(CLOSE/DELAY(CLOSE,1)-1,20),20)/((20-1)*(20-2)(SUM((CLOSE/DELAY(CLOSE,1),20)^2,20))^1.5)",
    167: "SUM((CLOSE-DELAY(CLOSE,1)>0?CLOSE-DELAY(CLOSE,1):0),12)",
    168: "(-1*VOLUME/MEAN(VOLUME,20))",
    169: "SMA(MEAN(DELAY(SMA(CLOSE-DELAY(CLOSE,1),9,1),1),12)-MEAN(DELAY(SMA(CLOSE-DELAY(CLOSE,1),9,1),1), 26),10,1)",
    170: "((((RANK((1 / CLOSE)) * VOLUME) / MEAN(VOLUME,20)) * ((HIGH * RANK((HIGH - CLOSE))) / (SUM(HIGH, 5) / 5))) - RANK((VWAP - DELAY(VWAP, 5))))",
    171: "((-1 * ((LOW - CLOSE) * (OPEN^5))) / ((CLOSE - HIGH) * (CLOSE^5)))",
    172: "MEAN(ABS(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)-SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))/(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)+SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))*100,6)",
    173: "3*SMA(CLOSE,13,2)-2*SMA(SMA(CLOSE,13,2),13,2)+SMA(SMA(SMA(LOG(CLOSE),13,2),13,2),13,2)",
    174: "SMA((CLOSE>DELAY(CLOSE,1)?STD(CLOSE,20):0),20,1)",
    175: "MEAN(MAX(MAX((HIGH-LOW),ABS(DELAY(CLOSE,1)-HIGH)),ABS(DELAY(CLOSE,1)-LOW)),6)",
    176: "CORR(RANK(((CLOSE - TSMIN(LOW, 12)) / (TSMAX(HIGH, 12) - TSMIN(LOW,12)))), RANK(VOLUME), 6)",
    177: "((20-HIGHDAY(HIGH,20))/20)*100",
    178: "(CLOSE-DELAY(CLOSE,1))/DELAY(CLOSE,1)*VOLUME",
    179: "(RANK(CORR(VWAP, VOLUME, 4)) *RANK(CORR(RANK(LOW), RANK(MEAN(VOLUME,50)), 12)))",
    180: "((MEAN(VOLUME,20) < VOLUME) ? ((-1 * TSRANK(ABS(DELTA(CLOSE, 7)), 60)) * SIGN(DELTA(CLOSE, 7)) : (-1 * VOLUME))",
    181: "SUM(((CLOSE/DELAY(CLOSE,1)-1)-MEAN((CLOSE/DELAY(CLOSE,1)-1),20))-(BANCHMARKINDEXCLOSE-MEAN(BANCHMARKINDEXCLOSE,20))^2,20)/SUM((BANCHMARKINDEXCLOSE-MEAN(BANCHMARKINDEXCLOSE,20))^3)",
    182: "COUNT((CLOSE>OPEN & BANCHMARKINDEXCLOSE>BANCHMARKINDEXOPEN)OR(CLOSE<OPEN & BANCHMARKINDEXCLOSE<BANCHMARKINDEXOPEN),20)/20",
    183: "MAX(SUMAC(CLOSE-MEAN(CLOSE,24)))-MIN(SUMAC(CLOSE-MEAN(CLOSE,24)))/STD(CLOSE,24)",
    184: "(RANK(CORR(DELAY((OPEN - CLOSE), 1), CLOSE, 200)) + RANK((OPEN - CLOSE)))",
    185: "RANK((-1 * ((1 - (OPEN / CLOSE))^2)))",
    186: "(MEAN(ABS(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)-SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))/(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)+SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))*100,6)+DELAY(MEAN(ABS(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)-SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))/(SUM((LD>0 & LD>HD)?LD:0,14)*100/SUM(TR,14)+SUM((HD>0 & HD>LD)?HD:0,14)*100/SUM(TR,14))*100,6),6))/2",
    187: "SUM((OPEN<=DELAY(OPEN,1)?0:MAX((HIGH-OPEN),(OPEN-DELAY(OPEN,1)))),20)",
    188: "((HIGH-LOW–SMA(HIGH-LOW,11,2))/SMA(HIGH-LOW,11,2))*100",
    189: "MEAN(ABS(CLOSE-MEAN(CLOSE,6)),6)",
    190: "LOG((COUNT(CLOSE/DELAY(CLOSE)-1>((CLOSE/DELAY(CLOSE,19))^(1/20)-1),20)-1)*(SUMIF(((CLOSE/DELAY(CLOSE)-1-(CLOSE/DELAY(CLOSE,19))^(1/20)-1))^2,20,CLOSE/DELAY(CLOSE)-1<(CLOSE/DELAY(CLOSE,19))^(1/20)- 1))/((COUNT((CLOSE/DELAY(CLOSE)-1<(CLOSE/DELAY(CLOSE,19))^(1/20)-1),20))*(SUMIF((CLOSE/DELAY(CLOSE)-1-((CLOSE/DELAY(CLOSE,19))^(1/20)-1))^2,20,CLOSE/DELAY(CLOSE)-1>(CLOSE/DELAY(CLOSE,19))^(1/20)-1))) )",
    191: "((CORR(MEAN(VOLUME,20), LOW, 5) + ((HIGH + LOW) / 2)) - CLOSE)",
}


def _factor_id(n: int) -> str:
    return f"gtja191_{n:03d}"


def _entry_name(n: int) -> str:
    return f"GTJA Alpha{n}"


def _source_url(n: int) -> str:
    return "https://docs.dolphindb.cn/zh/2.00.16/modules/gtja191Alpha/191alpha.html"


def _dolphindb_script_sha256() -> str:
    return "e3d93adcdacff263795b8f0b97de1b806ce3666b118f7819af59d9ef5ff98543"


def _pdf_sha256() -> str:
    return "863f62c2e23bd87ddb42b8338c8fe2b0276d94260ac985e1a0edfff318693c6c"


def _source_map_entry(n: int) -> dict:
    fid = _factor_id(n)
    inputs = _FACTOR_INPUTS.get(n, [])
    formula = _GTJA_FORMULAS.get(n, "")
    return {
        "factor_id": fid,
        "library": "GTJA191",
        "source_entry": f"Alpha{n}",
        "source_file": "src/factors/gtja191_registry.py",
        "source_url": _source_url(n),
        "source_protocol": "DolphinDB gtja191Alpha module (MIT-compatible, verified 2026-07-11)",
        "pdf_source": "Guotai Junan Securities (2017-06-15) 《基于短周期价量特征的多因子选股体系》 Table 6",
        "pdf_sha256": _pdf_sha256(),
        "dolphindb_script": "gtja191Alpha.dos",
        "dolphindb_sha256": _dolphindb_script_sha256(),
        "formula": formula,
        "input_fields": inputs,
        "formula_sha256_12": hashlib.sha256(formula.encode("utf-8")).hexdigest()[:12],
        "admission": "pending",
        "intraday_status": "PENDING_REVIEW" if n in KEPT_WITH_CAVEAT else ("REJECTED" if n in PURE_INTRADAY_REJECTED else "DAY_FREQ_OK"),
        "intraday_reason": "原研报/DolphinDB 实现均为日频可算；如发现纯日内不可实现，按 Alpha101 先例处置（KEPT_WITH_CAVEAT + lag=1）",
    }


def build_source_map() -> dict:
    """构建 191 因子完整来源映射。"""
    return {_factor_id(i): _source_map_entry(i) for i in range(1, GTJA191_COUNT + 1)}


def build_pure_intraday_exclusion() -> dict:
    """构建纯日内/T+1 不可实现因子清单（派单 §三/§六：剔除 或 统一延迟一日并标注）。

    当前阶段：原研报与 DolphinDB 均为日频可算，暂无剔除项。
    如后续核实有纯日内不可实现因子，按 Alpha101 先例：
      - PURE_INTRADAY_REJECTED：剔除
      - KEPT_WITH_CAVEAT：保留+标注+lag=1 开关
    """
    return {
        "rejected": PURE_INTRADAY_REJECTED,
        "kept_with_caveat": KEPT_WITH_CAVEAT,
        "note": "当前 DolphinDB gtja191Alpha 实现 191 因子均为日频可算；原研报表 6 无纯日内不可实现标注。如后续发现纯日内不可实现，按 Alpha101 先例处置（KEPT_WITH_CAVEAT + lag=1）。",
        "source": "DolphinDB gtja191Alpha 模块核对（2023-01-17 版本），国泰君安研报 Table 6（PDF 11–17 页）。",
        "last_verified": "2026-11-18",
    }


def whitelist_sha256(ids: list) -> str:
    """白名单指纹：sha256(\\n.join(sorted(ids)))"""
    return hashlib.sha256("\n".join(sorted(ids)).encode("utf-8")).hexdigest()


# 默认无白名单锁定（基准库验证用全量 191）；如需白名单另立单（派单 §三 第3行）
DEFAULT_WHITELIST = []


# 逐因子注册表元数据（按 alpha158_registry.py 结构对齐）
def _meta(n: int, *, author: str = "SL-AR-004", active: bool = True):
    fid = _factor_id(n)
    entry = _entry_name(n)
    source = _source_map_entry(n)
    formula = source["formula"]
    inputs = source["input_fields"]
    metrics = {
        "source_tier": SOURCE_TIER,
        "source_library": "GTJA191",
        "source_entry": entry,
        "source_url": source["source_url"],
        "pdf_sha256": _pdf_sha256(),
        "dolphindb_sha256": _dolphindb_script_sha256(),
        "formula_sha256_12": source["formula_sha256_12"],
        "intraday_status": source["intraday_status"],
    }
    lineage = {
        "parents": [],
        "changes": [],
        "source": "Guotai Junan Securities (2017-06-15) + DolphinDB gtja191Alpha (MIT-compatible)",
    }
    # 这里不引入 registry.FactorMeta，保持纯数据结构；开发层后续按需转存
    return {
        "factor_id": fid,
        "name": f"GTJA191 Alpha{n:03d}",
        "library": "GTJA191",
        "entry": entry,
        "category": "technical" if n > 100 else ("price" if n <= 50 else "volume"),
        "formula": formula,
        "params": {"window": None, "qlib_group": "gtja191", "qlib_name": f"Alpha{n:03d}"},
        "dependencies": inputs,
        "version": VERSION,
        "status": "draft" if active else "deprecated",
        "author": author,
        "lineage": lineage,
        "metrics": metrics,
    }


def gtja191_metas(author="SL-AR-004"):
    """返回 191 条元数据（不写库，全部 draft）。"""
    return [_meta(i, author=author) for i in range(1, GTJA191_COUNT + 1)]


def verify_registry_integrity() -> dict:
    """自检：191 条全覆盖、无重复、字段完整。"""
    metas = gtja191_metas()
    ids = [m["factor_id"] for m in metas]
    return {
        "count": len(metas),
        "expected": GTJA191_COUNT,
        "unique": len(set(ids)) == len(ids),
        "all_present": all(f"gtja191_{i:03d}" in ids for i in range(1, GTJA191_COUNT + 1)),
        "all_have_formula": all(m["formula"] for m in metas),
        "all_have_inputs": all(m["dependencies"] for m in metas),
        "all_have_source_url": all(m["metrics"].get("source_url") for m in metas),
    }


if __name__ == "__main__":
    import sys
    sm = build_source_map()
    pie = build_pure_intraday_exclusion()
    vr = verify_registry_integrity()
    print("Source map entries:", len(sm))
    print("Pure intraday exclusion:", pie)
    print("Integrity:", vr)
    sys.exit(0 if vr["unique"] and vr["all_present"] else 1)