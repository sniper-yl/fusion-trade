"""S2 因子库 + 六硬门槛验证引擎 (R1/R2/R4/R6).

本包在 SL-DEV-009 Phase 1 上补齐「因子工程化最小集」：
  - registry   因子注册表（元数据/版本/血缘，SQLite 持久化）
  - preprocess 四步标准化管线（配置驱动、可插拔）
  - lifecycle  生命周期状态机（draft→verified→production→deprecated）
  - testing    自动化指标与门槛自检（研发用，不构成准入依据）
  - margin     4 个两融因子（自 SL-DEV-005/007 逐字迁入）
  - alpha158   Qlib Alpha158 的 158 个价量因子（MIT 公式，纯 pandas 实现，不依赖 pyqlib）
  - custom     用户自定义因子（状态层，上限 20）
  - pipeline   因子计算编排入口（compute_factors → indicators.compute_all）

为避免与既有模块（pipeline/custom/validation）形成导入环，新模块一律**惰性导出**
（PEP 562）：`from src.factors import FactorRegistry` 可用，但 import 本包时不预加载。
"""
CUSTOM_FACTOR_CAP = 20

_LAZY = {
    # 注册表
    "FactorMeta": ("registry", "FactorMeta"),
    "FactorMetaError": ("registry", "FactorMetaError"),
    "FactorExistsError": ("registry", "FactorExistsError"),
    "FactorNotFoundError": ("registry", "FactorNotFoundError"),
    "FactorRegistry": ("registry", "FactorRegistry"),
    "builtin_metas": ("registry", "builtin_metas"),
    "seed_builtin": ("registry", "seed_builtin"),
    "bump_version": ("registry", "bump_version"),
    # 预处理
    "StandardizePipeline": ("preprocess", "StandardizePipeline"),
    "PipelineConfigError": ("preprocess", "PipelineConfigError"),
    "DEFAULT_CONFIG": ("preprocess", "DEFAULT_CONFIG"),
    "JOINT_NEUTRALIZE_CONFIG": ("preprocess", "JOINT_NEUTRALIZE_CONFIG"),
    # 生命周期
    "TransitionError": ("lifecycle", "TransitionError"),
    "can_transition": ("lifecycle", "can_transition"),
    "promote": ("lifecycle", "promote"),
    "link_parent": ("lifecycle", "link_parent"),
    # 自检框架
    "Thresholds": ("testing", "Thresholds"),
    "DEFAULT_THRESHOLDS": ("testing", "DEFAULT_THRESHOLDS"),
    "evaluate": ("testing", "evaluate"),
    "run_suite": ("testing", "run_suite"),
    # 两融因子
    "margin": ("margin", None),
    # Alpha158（Qlib MIT 公式移植，纯 pandas，无 pyqlib 依赖）
    "alpha158": ("alpha158", None),
    "ALPHA158_COUNT": ("alpha158", "ALPHA158_COUNT"),
    "alpha158_label": ("alpha158", "alpha158_label"),
    "compute_alpha158": ("alpha158", "compute_all"),
    "alpha158_expressions": ("alpha158_expressions", None),
    "register_alpha158": ("alpha158_registry", "register_alpha158"),
    "alpha158_metas": ("alpha158_registry", "alpha158_metas"),
    "verify_catalog_coverage": ("alpha158_registry", "verify_catalog_coverage"),
    # Alpha158 20 收敛（SL-DEV-011 · 白名单事前锁定 + 非白名单门禁）
    "ALPHA158_SUBSET_SIZE": ("alpha158_registry", "SUBSET_SIZE"),
    "ALPHA158_WHITELIST_PATH": ("alpha158_registry", "WHITELIST_PATH"),
    "SubsetGateError": ("alpha158_registry", "SubsetGateError"),
    "load_alpha158_whitelist": ("alpha158_registry", "load_whitelist"),
    "alpha158_whitelist_reasons": ("alpha158_registry", "whitelist_reasons"),
    "alpha158_whitelist_sha256": ("alpha158_registry", "whitelist_sha256"),
}

__all__ = ["CUSTOM_FACTOR_CAP"] + sorted(_LAZY)


def __getattr__(name):
    if name in _LAZY:
        import importlib
        mod_name, attr = _LAZY[name]
        mod = importlib.import_module(f".{mod_name}", __name__)
        val = getattr(mod, attr) if attr else mod
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__():
    return sorted(set(list(globals()) + __all__))
