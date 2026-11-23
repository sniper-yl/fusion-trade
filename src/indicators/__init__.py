"""统一指标层 (src/indicators). 纯计算层：无副作用、不读写库、不读配置、不发起网络请求。

定位见 裁定-生产环境代理策略与指标接口契约-架构.md §2.1~§2.3。指标定义只有这一份 (R4 单点 / R5 口径)。
本模块不并数据层 (src/data/adjust.py::apply_hfq)、状态层 (src/factors/custom.py 注册表 CRUD)、
验证层 (src/factors/validation.py)、编排层 (src/factors/pipeline.py)。

DS-DEV-005 (开发)：7 文件单点模块建立与迁移。数值零变化为死线，所有指标函数自 src/factors/* 逐字搬迁。
DS-DEV-006 (开发)：pipeline.compute_factors 切为调用 indicators.compute_all；custom 族在统一入口合并（状态层仍留 factors/custom.py）；等价性比对补注册 custom 基线。
"""
import pandas as pd

from .technical import (
    ma_system, macd, rsi, bollinger,
    compute_all as technical_compute_all,
)
from .flow import compute_all as flow_compute_all
from .fundamental import compute_all as fundamental_compute_all, SG002_STATUS
from .sentiment import compute_all as sentiment_compute_all
from .custom_eval import evaluate_expr
from src.factors import custom as custom_module

# 因子权重自适应引擎（SL-DEV-031 · 阶段 1 准出 B-3）
# 纯计算：compute_weights 为纯函数；配置仅 get_current_weights 显式调用时懒读，
# import 本模块不触发配置/IO 读取，不破坏本包「纯计算层」契约。
from .factor_weight_engine import compute_weights, get_current_weights

INDICATORS_VERSION = "1.0.0"

INDICATOR_REGISTRY = {
    "ma_system": {"func": ma_system, "version": INDICATORS_VERSION,
                   "params": {"windows": (5, 10, 20, 60)}, "module": "src/indicators"},
    "macd": {"func": macd, "version": INDICATORS_VERSION,
             "params": {"fast": 12, "slow": 26, "signal": 9}, "module": "src/indicators"},
    "rsi": {"func": rsi, "version": INDICATORS_VERSION,
            "params": {"period": 14}, "module": "src/indicators"},
    "bollinger": {"func": bollinger, "version": INDICATORS_VERSION,
                  "params": {"period": 20, "k": 2}, "module": "src/indicators"},
    "technical_compute_all": {"func": technical_compute_all, "version": INDICATORS_VERSION,
                              "params": {}, "module": "src/indicators"},
    "flow_compute_all": {"func": flow_compute_all, "version": INDICATORS_VERSION,
                         "params": {}, "module": "src/indicators"},
    "fundamental_compute_all": {"func": fundamental_compute_all, "version": INDICATORS_VERSION,
                                "params": {}, "module": "src/indicators"},
    "sentiment_compute_all": {"func": sentiment_compute_all, "version": INDICATORS_VERSION,
                              "params": {}, "module": "src/indicators"},
    "custom_evaluate_expr": {"func": evaluate_expr, "version": INDICATORS_VERSION,
                             "params": {}, "module": "src/indicators"},
}


def compute_all(df, *, freq="daily"):
    """统一入口：返回 (因子字典, SG-002 状态)，与现行 pipeline.compute_factors 返回结构完全一致。

    freq 仅作元信息标记 (daily/1min/tick)；不参与计算、不触发重采样。
    自定义因子 (注册表状态) 仍由 factors.custom.compute_all 作为唯一权威（薄委托）；
    本入口合并 custom 族以消除「两套入口并存导致 custom 静默丢失」的缺陷（DS-DEV-006）。
    """
    out = {}
    out.update(technical_compute_all(df))
    fnd, sg002_status = fundamental_compute_all(df)
    out.update(fnd)
    out.update(flow_compute_all(df))
    out.update(sentiment_compute_all(df))
    # custom 族：薄委托 factors.custom.compute_all（状态层不动），保持 R4 单点
    out.update(custom_module.compute_all(df))
    return out, sg002_status
