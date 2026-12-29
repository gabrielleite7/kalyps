"""Configurações persistidas, com padrões e validação de tipo."""

from typing import Any

from sqlalchemy.orm import Session

from .db import Setting

DEFAULTS: dict[str, Any] = {
    "paused": False,
    "private": False,
    "offline": False,
    "ignored_dirs": ["~/.ssh", "~/.gnupg", "~/.password-store"],
    "ignored_tools": ["pass", "gopass", "keepassxc-cli", "bw", "op", "vault"],
    "retention_days": 0,
    "weights": {"pratica": 25, "independencia": 20, "conceito": 15, "validado": 15, "correcao": 10, "retencao": 10, "consistencia": 5},
    "career": "",
    "mentor_mode": "mentor",
    "ai": {
        "enabled": False, "daily_tokens": 50000, "order": ["nvidia", "local", "custom"],
        "providers": {
            "nvidia": {"base": "https://integrate.api.nvidia.com/v1", "model": "nvidia/llama-3.1-nemotron-70b-instruct"},
            "local": {"base": "http://127.0.0.1:8080/v1", "model": "local"},
            "custom": {"base": "", "model": ""},
        },
    },
    "soc_enabled": False,
    "ui": {"reduced_motion": False, "island": False, "island_position": "superior-central", "graph_size": "evidencias"},
}


def get(s: Session, key: str) -> Any:
    row = s.get(Setting, key)
    default = DEFAULTS[key]
    if row is None:
        return default
    return {**default, **row.value} if isinstance(default, dict) else row.value


def put(s: Session, key: str, value: Any) -> Any:
    if key not in DEFAULTS:
        raise ValueError(f"Configuração desconhecida: {key}")
    default = DEFAULTS[key]
    if type(value) is not type(default):
        raise ValueError(f"Tipo inválido para {key}: esperado {type(default).__name__}")
    if isinstance(default, dict):
        if unknown := set(value) - set(default):
            raise ValueError(f"Campos desconhecidos em {key}: {', '.join(sorted(unknown))}")
        value = {**get(s, key), **value}
    if key == "weights" and (any(not isinstance(v, int | float) or v < 0 for v in value.values()) or not sum(value.values())):
        raise ValueError("Os pesos devem ser números positivos.")
    if key == "retention_days" and value < 0:
        raise ValueError("A retenção não pode ser negativa.")
    s.merge(Setting(key=key, value=value))
    return value


def everything(s: Session) -> dict[str, Any]:
    return {k: get(s, k) for k in DEFAULTS}
