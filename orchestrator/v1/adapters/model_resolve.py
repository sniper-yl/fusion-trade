"""CodeBuddy 模型配置化单源解析（DS-DEV-742 qa 首行；2027-01-01 泛化到全部角色）。

agents.yaml 每角色链首 codebuddy 条目（codebuddy_resident 优先，其次
codebuddy_oneshot）的 model/model_until/model_after；缺失或非法 fail-safe
回落 never-stuck。model_until 当日（含，Asia/Shanghai）用 model，
次日 00:00 起用 model_after。

注意：model_after=custom-local:never-stuck 已实测报
``model provider invalid completion``（2027-01-01 探针），配置保留仅作
回落占位，2027-01-16 前须换成实测可用的模型名，否则常驻唤醒会失败并
降级到链上 zcode 通道。
"""
from __future__ import annotations
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FALLBACK = "custom-local:never-stuck"
# 模型熔断兜底（2027-01-01）：配置模型 429/使用量超出/invalid completion 时
# 常驻唤醒自动改用此模型（magpie 可信组 longcat→商汤→词元所，已实测稳定）；
# 熔断判定与状态见 adapters/codebuddy_resident.evaluate_circuit。
CIRCUIT_FALLBACK = "custom-local:trusted-exec"
TZ = ZoneInfo("Asia/Shanghai")
CODEBUDDY_TYPES = ("codebuddy_resident", "codebuddy_oneshot")


def resolve_model(cfg: dict | None, now: datetime | None = None) -> str:
    if not isinstance(cfg, dict):
        return FALLBACK
    model = cfg.get("model")
    until = cfg.get("model_until")
    after = cfg.get("model_after") or FALLBACK
    if not isinstance(model, str) or not model.strip():
        return after if isinstance(after, str) and after.strip() else FALLBACK
    if until is None:
        return model
    try:
        until_d = until if isinstance(until, date) else date.fromisoformat(str(until))
    except ValueError:
        return FALLBACK
    today = (now or datetime.now(TZ)).astimezone(TZ).date()
    return model if today <= until_d else (after if isinstance(after, str) and after.strip() else FALLBACK)


def load_role_model_cfg(repo_root: Path, role: str) -> dict | None:
    """按角色读 agents.yaml 中首个 codebuddy 条目（链序即优先级）。

    只认该角色自己的条目，绝不串到别的角色（扩围防串模型）。
    """
    try:
        import yaml
        data = yaml.safe_load(
            (Path(repo_root) / "orchestrator/v1/config/agents.yaml").read_text(encoding="utf-8"))
        adapters = data["roles"][role]["adapters"]
    except Exception:
        return None
    for entry in adapters:
        if isinstance(entry, dict) and entry.get("type") in CODEBUDDY_TYPES:
            return entry
    return None


def role_model(repo_root: Path, role: str, now: datetime | None = None) -> str:
    return resolve_model(load_role_model_cfg(repo_root, role), now)


def load_qa_model_cfg(repo_root: Path) -> dict | None:
    return load_role_model_cfg(repo_root, "qa")


def qa_model(repo_root: Path, now: datetime | None = None) -> str:
    return role_model(repo_root, "qa", now)
