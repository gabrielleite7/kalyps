"""Diagnóstico da instalação. Só lê."""

import importlib.util
import os
import shutil
import sqlite3
import stat
from typing import Any

from . import paths
from .install import zshrc


def _check(name: str, ok: bool, detail: str, fix: str = "") -> dict[str, Any]:
    return {"name": name, "ok": ok, "detail": detail, "fix": fix}


def checks() -> list[dict[str, Any]]:
    out = []
    missing = [m for m in ("fastapi", "uvicorn", "sqlalchemy", "alembic", "httpx", "websockets") if importlib.util.find_spec(m) is None]
    out.append(_check("Dependências Python", not missing, "completas" if not missing else f"faltam: {', '.join(missing)}", "Reinstale o pacote."))
    out.append(_check("Zsh", bool(shutil.which("zsh")), shutil.which("zsh") or "não encontrado", "sudo apt install zsh"))
    db = paths.db_file()
    try:
        con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
        try:
            mode, good = con.execute("PRAGMA journal_mode").fetchone()[0], con.execute("PRAGMA quick_check").fetchone()[0]
        finally:
            con.close()
        out.append(_check("Banco de dados", good == "ok", f"{db} ({db.stat().st_size // 1024} KB, {mode})", "Restaure um backup com 'kalyps restore'."))
    except (sqlite3.Error, OSError) as exc:
        out.append(_check("Banco de dados", False, str(exc), "Execute 'kalyps start'."))
    bad = [p.name for p in (db, paths.data() / "token") if p.exists() and stat.S_IMODE(p.stat().st_mode) & 0o077]
    out.append(_check("Permissões dos dados", not bad, "somente o seu usuário" if not bad else f"abertos: {', '.join(bad)}", f"chmod 600 nos arquivos em {paths.data()}"))
    sock = paths.socket_file()
    out.append(_check("Socket do observer", sock.exists(), str(sock), "Execute 'kalyps start'."))
    rc = zshrc()
    hooked = rc.exists() and "kalyps.zsh" in rc.read_text(errors="replace")
    out.append(_check("Integração com o ZSH", hooked, f"ativa em {rc}" if hooked else "não configurada", "kalyps setup --zsh"))
    out.append(_check("Isolamento dos desafios", bool(shutil.which("bwrap")), shutil.which("bwrap") or "bubblewrap ausente", "sudo apt install bubblewrap"))
    try:
        import keyring

        name = keyring.get_keyring().name
        ok = "fail" not in name and "null" not in name.lower()
        out.append(_check("Keyring do sistema", ok, name, "Instale gnome-keyring ou ative o KWallet para guardar chaves de IA."))
    except ImportError:
        out.append(_check("Keyring do sistema", False, "python3-keyring ausente", "sudo apt install python3-keyring"))
    out.append(_check("Aplicativo desktop", bool(shutil.which("kalyps-desktop")), shutil.which("kalyps-desktop") or "não instalado; use 'kalyps dashboard --browser'", "Instale o pacote .deb com ./install.sh"))
    session = os.environ.get("XDG_SESSION_TYPE", "desconhecida")
    out.append(_check("Sessão gráfica", True, f"{session}" + (" (a posição da Island depende do compositor)" if session == "wayland" else "")))
    return out
