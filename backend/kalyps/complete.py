"""Sugestões locais para o ghost text. Nada aqui usa rede nem executa comandos."""

import os
import re
import time
from pathlib import Path

from sqlalchemy import func, select

from . import db
from .catalog import HELP
from .db import Event
from .helpdoc import man_flags
from .sanitize import MASK

_cache: tuple[float, list[str]] = (0.0, [])


def _history() -> list[str]:
    """Comandos bem-sucedidos do histórico sanitizado, dos mais usados aos menos."""
    global _cache
    if time.monotonic() - _cache[0] > 5 or not _cache[1]:
        with db.session() as s:
            rows = s.execute(select(Event.command).where(Event.outcome.in_(("sucesso", "sem_correspondencia")))
                             .group_by(Event.command).order_by(func.count().desc(), func.max(Event.ts).desc()).limit(2000))
            _cache = (time.monotonic(), [c for (c,) in rows if MASK not in c and "\n" not in c])
    return _cache[1]


def forget() -> None:
    global _cache
    _cache = (0.0, [])


def _path_suffix(word: str, cwd: str) -> str:
    head, _, prefix = word.rpartition("/")
    if not prefix:
        return ""
    base = Path(os.path.expanduser(head + "/")) if "/" in word else Path(cwd)
    base = base if base.is_absolute() else Path(cwd) / base
    try:
        with os.scandir(base) as it:
            hits = sorted((e.name + ("/" if e.is_dir() else "") for _, e in zip(range(2000), it, strict=False) if e.name.startswith(prefix)), key=len)
    except OSError:
        return ""
    return hits[0][len(prefix):] if hits and not re.search(r"[\s'\"\\$`;&|<>()]", hits[0]) else ""


def suggest(line: str, cwd: str) -> str:
    """Texto a acrescentar ao fim da linha, ou vazio."""
    if len(line.strip()) < 2 or len(line) > 500 or "\n" in line:
        return ""
    for cmd in _history():
        if cmd.startswith(line) and len(cmd) > len(line):
            return cmd[len(line):]
    words = line.split()
    tool = os.path.basename(words[1] if words[0] == "sudo" and len(words) > 1 else words[0])
    if tool in HELP:
        for example, _ in HELP[tool].examples:
            if example.startswith(line) and len(example) > len(line):
                return example[len(line):]
    if line[-1].isspace():
        return ""
    last = words[-1]
    if last.startswith("-") and len(last) > 2 and len(words) > 1:
        flags = [*(HELP[tool].flags if tool in HELP else []), *(f for f, *_ in man_flags(tool))]
        return next((f[len(last):] for f in flags if f.startswith(last) and len(f) > len(last)), "")
    if len(words) > 1:
        return _path_suffix(last, cwd)
    return ""
