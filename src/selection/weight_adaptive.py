"""因子权重自适应引擎（DS-DEV-013 · 系统线 · 块 A 核心）。

阶段 1 准出 checklist（开发流程规范第 83 行）+ 产品设计规范 V2.1 §3.3.1/权重表：
「因子权重由引擎按 ICIR 自适应调整（后台·可读可见·配置保留·默认不配）」。

⚠️ 前视偏差死线（承袭 src/selection/engine.py::_factor_weights P1-0 caveat A 教训）：
  本模块**严禁用任何含未来收益的统计量计算权重**。ICIR 只能取 as-of 时点已可得的
  **历史已完成验证值**（来源：factor_validation_results.icir，is_latest=1，ts 标明
  生成时刻），由**调用方**负责按 as-of 取数后传入；本模块按接口编程（输入 ICIR 映射），
  **自身绝不读收益统计列**。等权路径（默认不配）完全不读任何 ICIR/收益统计。

  为何不含未来信息：factor_validation_results.icir 由因子验证流程在**已结束的历史窗口**
  上计算（如 SL-DEV-029 IS 窗口 2010-02-26~2026-09-30），其 ts 字段是验证完成时刻；
  选股时只应使用「验证完成时刻 <= 选股基准日」的 ICIR（as-of 控制），该控制由调用方
  在取数时施加。ICIR 取数合规性最终裁定归架构/守门人，本模块不越权判定因子准入。

算法（两种，可由配置切换）：
  * equal       ：等权 1/N（默认兜底，与 _factor_weights 行为字节级一致）
  * icir_weight ：ICIR 加权。w_i = max(icir_i, 0) / Σ max(icir_j, 0)（负 ICIR 归零）
                  无 ICIR 的因子回落到等权份额（缺 ICIR 如实回落，R1 不造数）。
                  若所有因子均无正 ICIR → 回落等权（安全兜底，避免全零组合）。

边界处理（派单 §二.A.3，明写依据）：
  * 缺失 ICIR 的因子 → **回落到等权份额**（1/N_active，N=参与打分的因子总数）。
    依据：选股打分的每个因子都必须有权重、和为 1；若缺 ICIR 的因子权重置 0，
    等于静默把该因子踢出评分（评分口径漂移）。回落等权份额保证「无 ICIR 不等于
    无权重」，符合 R1 不造数（不臆造 ICIR）+ 口径不漂移。
  * 负 ICIR / ICIR=0 → 权重 0（ICIR 加权下）；等权路径下不影响（仍 1/N）。
  * 权重映射回因子全集：参与打分的每个因子都有权重、和为 1，无静默漏因子。

零写库、不改 indicators（R4）、不判 gate/admission、不触样本外、单源如实标注。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, Optional

_ROOT = Path(__file__).resolve().parents[2]
CONFIG_PATH = _ROOT / "config" / "factor_weight.json"

_VALID_ALGOS = ("equal", "icir_weight")

# 默认配置（配置文件缺失/字段缺失时的兜底，保证「默认不配 = 等权」恒成立）
_DEFAULT_CONFIG = {
    "algorithm": "equal",   # 默认等权 1/N（默认不配）
    "enabled": False,       # 自适应调权默认未启用
}


def _read_config(config_path: Optional[Path] = None) -> dict:
    """读配置文件；缺失/非法 JSON/空文件 → 回落等权并标 config_error（fail-safe 不崩溃）。

    仅在显式调用（get_current_weights / 引擎启用判断）时触发；import 不读。
    """
    p = Path(config_path) if config_path else CONFIG_PATH
    cfg = {"algorithm": "equal", "enabled": False, "config_error": False,
           "config_path": str(p), "config_exists": p.exists()}
    if not p.exists():
        return cfg
    try:
        raw = json.loads(p.read_text(encoding="utf-8"))
    except (ValueError, OSError):
        cfg["config_error"] = True        # 空/非法 JSON → 后台可读接口标注，不崩溃
        return cfg
    if not isinstance(raw, dict):
        cfg["config_error"] = True
        return cfg
    if raw.get("algorithm") in _VALID_ALGOS:
        cfg["algorithm"] = raw["algorithm"]
    if isinstance(raw.get("enabled"), bool):
        cfg["enabled"] = raw["enabled"]
    return cfg


def compute_adaptive_weights(factor_names, icir_map: Optional[Dict[str, float]] = None,
                             algorithm: str = "equal",
                             config: Optional[dict] = None) -> Dict[str, float]:
    """按 algorithm 计算因子权重（映射回因子全集，和为 1）。

    参数:
      factor_names: 参与打分的因子名序列（截面内实际有值的因子列）。
      icir_map: {factor: icir}。ICIR 须为 as-of 时点已可得的历史验证值
                （调用方从 factor_validation_results.icir 取，按 as-of 控制）。
                为 None 或缺某因子 → 该因子回落等权份额（R1 不造数）。
      algorithm: 'equal'（等权 1/N，默认兜底）或 'icir_weight'（ICIR 加权）。
      config: 引擎配置（含 enabled）。为 None 或 enabled=False → **强制等权**（默认不配）。

    返回:
      {factor: weight}，和为 1；空序列返回 {}。

    ⚠️ 默认不配（config 为 None 或 enabled=False）：**强制等权 1/N**，与
    _factor_weights() 字节级一致——本模块**绝不读任何收益统计列**。
    """
    names = list(factor_names)
    if not names:
        return {}
    n = len(names)

    # 默认不配 / 配置未启用 → 强制等权（字节级一致，不读任何 ICIR/收益统计）
    if config is None or not config.get("enabled", False):
        w = 1.0 / n
        return {f: w for f in names}

    algo = (config.get("algorithm") or "equal")
    if algo not in _VALID_ALGOS:
        algo = "equal"                       # 非法算法 → 回落等权（fail-safe）
    if algo == "equal":
        w = 1.0 / n
        return {f: w for f in names}

    # algo == 'icir_weight'
    icir_map = icir_map or {}
    # 正 ICIR 因子按 max(icir,0) 加权；无/负/零 ICIR 因子回落等权份额
    pos = {f: float(icir_map[f]) for f in names
           if f in icir_map and float(icir_map[f]) > 0.0}
    if not pos:
        # 无任何正 ICIR（全缺失/全负/全零）→ 安全兜底等权 1/N
        w = 1.0 / n
        return {f: w for f in names}

    total_pos = sum(pos.values())
    # 无正 ICIR 的因子回落等权份额（依据见模块 docstring 边界处理）
    # 权重拆分：正 ICIR 因子按 icir/Σpos 占据 (1 - 回落总份额)，回落因子均分回落总份额。
    # 简明实现：正 ICIR 因子权重 = icir/total_pos * (1 - fallback_share)，
    #            回落因子 = fallback_share / n_fallback，使总和为 1。
    n_fallback = n - len(pos)
    if n_fallback <= 0:
        # 所有因子都有正 ICIR → 纯 ICIR 归一化
        return {f: pos[f] / total_pos for f in names}
    fallback_share = n_fallback / n            # 回落因子按数量占比拿等权份额
    icir_share = 1.0 - fallback_share
    weights: Dict[str, float] = {}
    for f in names:
        if f in pos:
            weights[f] = pos[f] / total_pos * icir_share
        else:
            weights[f] = fallback_share / n_fallback
    return weights


def load_icir_from_validation(db_path, as_of: Optional[str] = None,
                              holding_period: Optional[str] = None) -> Dict[str, float]:
    """从 factor_validation_results 取 as-of 可得的 ICIR（历史验证值，只读）。

    来源表/字段：factor_validation_results.icir（is_latest=1）。

    ⚠️ as-of 前视过滤（DS-AR-062 / AR-065 裁定，DS-DEV-016 实装）：
      过滤字段为 **window_end ≤ as_of**（信息闭合日 ≤ 决策日），**非旧的 ts ≤ as_of**。
      window_end ＝ 验证窗口内最后一个已完整回收未来收益的截面日 + H 个交易日
      （T_last_closed + H，口径唯一来源 `src/selection/window_end_caliber.py`）。
      用 window_end 而非 ts 是因为：末截面 IC 用到 T+H 交易日价格，标 ts 或截面末日
      都会混入未来信息；只有「窗口已完整闭合」的 ICIR 对决策日严格无前视。
      - window_end IS NULL 的行（未定窗口/宁缺不造）→ 不满足过滤、不取（R1），
        **两个分支一致排除**（有/无 as_of 均不消费未定窗口行）。
      - as_of 为 None → 不按窗口上界过滤、取全部 is_latest=1 且 window_end 非 NULL 行
        （调用方仍须自行保证无前视，最终合规裁定归架构/守门人）。
      - 旧 `ts ≤ as_of` 过滤分支已删除（AR-062 §三.3：旧分支恒取 0 行、徒增歧义）；
        `ts` 降级为审计字段保留在 SELECT/ORDER BY（不删列，AR-064 ts 一字不动）。

    ⚠️ holding_period 口径过滤（SL-AR-009 双口径并行，SL-DE-127 落地，R7 只增不改）：
      holding_period='h5' / 'h20' → 只取该持有期口径的验证行；None（默认）→ 不按口径过滤、
      取全部口径（向后兼容：SL-DEV-013/014 历史调用不传此参，行为字节级不变）。
      双口径硬约束（架构 SL-AR-009 §1.3 条款 3 + 守门人会签）：h5 因子 ICIR 与 h20 因子
      ICIR **禁混合加权**——调用方须按口径分别取数（holding_period='h5' 与 ='h20' 各调一次），
      不得把两者放进同一截面加权。本函数提供按口径过滤能力，分口径编排归选股引擎/开发单。

    ⚠️ 本函数只读（mode=ro + query_only），不写任何库；ICIR 为历史验证统计量，
    非「因子是否合格」判据（不判 gate/admission）。

    返回:
      {factor: icir}（取每个 factor 在 window_end≤as_of + holding_period 内、按 AR-068 优先级
      排序最优的一行 icir：window_end 最大 → 同 window_end 静态(post_close)优先于滚动 → ts 最新）。

    ⚠️ AR-068 §Q2 取数语义（DS-DEV-017 实装）：
      同一 factor 可多行 is_latest=1（静态 gate1 + N 条滚动）合法共存，is_latest 唯一性约束不变。
      消费侧取数按优先级排序（见函数内 order_clause），**gate1 权威静态行不再被滚动行按「最新 ts」
      静默覆盖**。取数结果日志标注每因子来源（静态/滚动），供 AR-068 §临时口径事后审计（R-5）。
    """
    import logging
    import sqlite3
    logger = logging.getLogger(__name__)
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    conn.execute("PRAGMA query_only=ON")
    try:
        # 口径过滤子句（holding_period 非空时启用；空值行 holding_period IS NULL 不匹配）
        period_clause = " AND holding_period = ?" if holding_period else ""
        params: list = []
        # AR-068 §Q2 取数排序（DS-DEV-017 实装）：
        #   同一 factor 可有多行 is_latest=1（静态 gate1 + N 条滚动）共存，取数须按优先级：
        #   ① window_end DESC（信息最闭合优先）② 同 window_end 静态(post_close)优先于滚动
        #   ③ ts DESC（最后兜底）。**不改 is_latest 写入逻辑、ts 仅排序保留**（AR-064 一字不动）。
        #   效果：gate1 权威行不再被滚动行按「最新 ts」静默覆盖。
        order_clause = (" ORDER BY factor, window_end DESC, "
                        "CASE WHEN source='post_close' THEN 0 ELSE 1 END, ts DESC")
        if as_of:
            # AR-065：前视过滤唯一化 window_end ≤ as_of；NULL window_end 不取
            sql = ("SELECT factor, icir, ts, window_end, source FROM factor_validation_results "
                   "WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL "
                   "AND window_end <= ?" + period_clause + order_clause)
            params = [as_of] + ([holding_period] if holding_period else [])
        else:
            # 无 as_of：仍排除 window_end NULL 行（未定窗口/宁缺不造，引擎不消费）
            sql = ("SELECT factor, icir, ts, window_end, source FROM factor_validation_results "
                   "WHERE is_latest=1 AND icir IS NOT NULL AND window_end IS NOT NULL" +
                   period_clause + order_clause)
            params = [holding_period] if holding_period else []
        rows = conn.execute(sql, params).fetchall()
    finally:
        conn.close()
    # 同一 factor 多行（静态+滚动共存）→ 取排序最优一行（见 order_clause 优先级）
    out: Dict[str, float] = {}
    src_map: Dict[str, str] = {}  # 审计：每因子取到行的来源
    for factor, icir, _ts, _window_end, source in rows:
        if factor not in out:  # 首次出现＝排序最优行（后续同 factor 行被优先级压过）
            out[factor] = float(icir)
            src_map[factor] = str(source)
    # R-5 审计日志（AR-068 §临时口径加严标注）：记录每因子取到行的来源（静态/滚动），供事后审计
    if out:
        static_f = sorted(f for f, s in src_map.items() if s == "post_close")
        rolling_f = sorted(f for f, s in src_map.items() if s != "post_close")
        logger.info(
            "load_icir_from_validation 取数 %d 因子：静态(post_close)=%s 滚动(%s)=%s "
            "[as_of=%s holding_period=%s]（来源标注供 AR-068 审计）",
            len(out), static_f or "无", "rolling", rolling_f or "无", as_of, holding_period)
    return out


def get_current_weights_snapshot(factor_names=None, icir_map=None, db_path=None,
                                 as_of=None, config_path=None) -> dict:
    """后台可读接口（块 B 数据源）：返回当前权重快照。

    返回: {algorithm, enabled, config_error, weights: {factor: {icir, weight}},
           generated_at, icir_source}。只读、不重算行情、不写库。
    """
    import datetime
    cfg = _read_config(config_path)
    names = list(factor_names) if factor_names is not None else []
    weights = compute_adaptive_weights(names, icir_map=icir_map,
                                       algorithm=cfg.get("algorithm"),
                                       config=cfg)
    detail = {}
    for f in names:
        detail[f] = {
            "icir": (float(icir_map[f]) if icir_map and f in icir_map else None),
            "weight": weights.get(f),
        }
    return {
        "algorithm": cfg.get("algorithm"),
        "enabled": cfg.get("enabled"),
        "config_error": cfg.get("config_error"),
        "config_exists": cfg.get("config_exists"),
        "weights": detail,
        "icir_source": ("factor_validation_results.icir (is_latest=1, as-of 时点历史验证值，"
                        "单源、非多源交叉验证)" if icir_map else None),
        "as_of": as_of,
        "generated_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "note": ("默认不配：等权 1/N（自适应未启用），与改前字节级一致"
                 if not cfg.get("enabled") else "自适应调权已启用"),
    }


__all__ = ["compute_adaptive_weights", "load_icir_from_validation",
           "get_current_weights_snapshot", "_read_config"]
