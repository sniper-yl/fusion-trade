"""学术经典 4 因子开发层注册表（SL-DEV-027）。

**本文件由 `data/sl-dev027/gen_registries.py` 生成，勿手改**。

* `admission = "pending"` —— 未接入验证引擎、未过 gate1、未触样本外。
* 每个因子登记：文献引用、DOI/URL、源码行号、公式、公式哈希。
"""

from __future__ import annotations

ADMISSION = "pending"
ACADEMIC_COUNT = 4

REGISTRY = {
    'academic_lowvol': {
        "library": "学术经典",
        "label": '低波动',
        "citation": 'Ang, Hodrick, Xing & Zhang (2006), JF 61(1):259-299',
        "url": 'https://doi.org/10.1111/j.1540-6261.2006.00836.x',
        "source_file": 'src/factors/academic_classic.py',
        "lineno": 95,
        "formula": '低波动异象（Ang, Hodrick, Xing & Zhang 2006）。',
        "formula_sha256_12": '2de3d748ce23',
        "admission": "pending",
    },
    'academic_reversal': {
        "library": "学术经典",
        "label": '短期反转',
        "citation": 'Jegadeesh (1990), JF 45(3):881-898; Jegadeesh & Titman (1993), JF 48(1):65-91',
        "url": 'https://doi.org/10.1111/j.1540-6261.1990.tb03717.x',
        "source_file": 'src/factors/academic_classic.py',
        "lineno": 74,
        "formula": '短期反转（Jegadeesh 1990；Jegadeesh-Titman 1993 的短周期实现）。',
        "formula_sha256_12": '2598ab47f5f0',
        "admission": "pending",
    },
    'academic_size': {
        "library": "学术经典",
        "label": '小市值(SMB)',
        "citation": 'Fama & French (1993), JFE 33(1):3-56, §II',
        "url": 'https://doi.org/10.1016/0304-405X(93)90023-5',
        "source_file": 'src/factors/academic_classic.py',
        "lineno": 55,
        "formula": '小市值因子（Fama-French 1993 §II SMB 的规模维度）。',
        "formula_sha256_12": '87cf130818a1',
        "admission": "pending",
    },
    'academic_turnover': {
        "library": "学术经典",
        "label": '换手率',
        "citation": 'Amihud & Mendelson (1986), JFE 17(2):223-249; Datar, Naik & Radcliffe (1998), JFM 1(3):203-219',
        "url": 'https://doi.org/10.1016/0304-405X(86)90025-6',
        "source_file": 'src/factors/academic_classic.py',
        "lineno": 115,
        "formula": '换手率因子（Amihud-Mendelson 1986 流动性溢价；Datar-Naik-Radcliffe 1998 换手率口径）。',
        "formula_sha256_12": 'd2e672073ad1',
        "admission": "pending",
    },
}


def get(factor_id: str) -> dict:
    """取单因子溯源元数据。"""
    return REGISTRY[factor_id]


def all_ids() -> list:
    """全部因子 id（升序）。"""
    return sorted(REGISTRY)
