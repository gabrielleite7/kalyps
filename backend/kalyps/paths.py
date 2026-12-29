"""Locais de dados. Variáveis KALYPS_* permitem isolar testes do ambiente real."""

import os
import secrets
from pathlib import Path

DEFAULT_PORT = 47615


def home() -> Path:
    return Path(os.environ.get("HOME", "~")).expanduser()


def data() -> Path:
    base = os.environ.get("KALYPS_DATA")
    path = Path(base) if base else Path(os.environ.get("XDG_DATA_HOME") or home() / ".local/share") / "kalyps"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def runtime() -> Path:
    base = os.environ.get("KALYPS_RUNTIME")
    if base:
        path = Path(base)
    elif os.environ.get("XDG_RUNTIME_DIR"):
        path = Path(os.environ["XDG_RUNTIME_DIR"]) / "kalyps"
    else:
        path = data() / "run"
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    return path


def documents() -> Path:
    """Pasta visível ao usuário para exportações e notas compatíveis com Obsidian."""
    base = os.environ.get("KALYPS_DOCS")
    if base:
        path = Path(base)
    else:
        root = next((home() / d for d in ("Documentos", "Documents") if (home() / d).is_dir()), home())
        path = root / "KALYPS"
    path.mkdir(parents=True, exist_ok=True)
    return path


def db_file() -> Path:
    return data() / "kalyps.db"


def socket_file() -> Path:
    return runtime() / "observer.sock"


def observing_flag() -> Path:
    """Existe somente enquanto há sessão ativa; o hook do ZSH só envia se ele existir."""
    return runtime() / "observing"


def write_private(path: Path, text: str) -> None:
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    os.replace(tmp, path)


def token() -> str:
    path = data() / "token"
    try:
        value = path.read_text().strip()
        if len(value) >= 32:
            return value
    except FileNotFoundError:
        pass
    value = secrets.token_urlsafe(32)
    write_private(path, value)
    return value


def port() -> int:
    if os.environ.get("KALYPS_PORT"):
        return int(os.environ["KALYPS_PORT"])
    try:
        return int((data() / "port").read_text())
    except (FileNotFoundError, ValueError):
        return DEFAULT_PORT
