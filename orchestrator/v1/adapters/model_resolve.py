"""qa CodeBuddy 模型配置化单源解析（DS-DEV-742，用户授权准星手工承接）。
agents.yaml qa 链首条目 model/model_until/model_after；缺失或非法 fail-safe 回落 never-stuck。
model_until 当日（含，Asia/Shanghai）用 model，次日 00:00 起用 model_after。
"""
from __future__ import annotations
from datetime import date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

FALLBACK = "custom-local:never-stuck"
TZ = ZoneInfo("Asia/Shanghai")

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

def load_qa_model_cfg(repo_root: Path) -> dict | None:
    try:
        import yaml
        data = yaml.safe_load((repo_root / "orchestrator/v1/config/agents.yaml").read_text(encoding="utf-8"))
        for entry in data["roles"]["qa"]["adapters"]:
            if isinstance(entry, dict) and entry.get("type") == "codebuddy_oneshot":
                return entry
    except Exception:
        return None
    return None

def qa_model(repo_root: Path, now: datetime | None = None) -> str:
    return resolve_model(load_qa_model_cfg(repo_root), now)
