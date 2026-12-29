"""Sessões de estudo e estado do monitoramento."""

import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import hub, paths
from .db import Event, StudySession
from .settings import get, put

CONTEXTS = {"estudo": "Estudo", "laboratorio": "Laboratório autorizado", "ctf": "CTF", "desenvolvimento": "Desenvolvimento", "experimento": "Experimento"}


def active(s: Session) -> StudySession | None:
    return s.scalar(select(StudySession).where(StudySession.ended_at.is_(None)).order_by(StudySession.id.desc()).limit(1))


def observing(s: Session) -> bool:
    return active(s) is not None and not get(s, "paused") and not get(s, "private")


def sync(s: Session) -> None:
    """Alinha o sinalizador lido pelo ZSH e avisa as interfaces."""
    flag = paths.observing_flag()
    if observing(s):
        flag.touch(mode=0o600)
    else:
        flag.unlink(missing_ok=True)
    hub.publish("estado", state=state(s))


def state(s: Session) -> dict[str, Any]:
    cur = active(s)
    return {
        "observing": observing(s), "paused": get(s, "paused"), "private": get(s, "private"), "offline": get(s, "offline"),
        "ai": get(s, "ai")["enabled"] and not get(s, "offline") and not get(s, "private"),
        "session": describe(s, cur) if cur else None,
    }


def describe(s: Session, x: StudySession) -> dict[str, Any]:
    return {
        "id": x.id, "title": x.title, "context": x.context, "module_id": x.module_id, "started_at": x.started_at, "ended_at": x.ended_at,
        "events": s.scalar(select(func.count()).select_from(Event).where(Event.session_id == x.id)) or 0,
        "active_seconds": active_seconds(s, x.id),
    }


def active_seconds(s: Session, session_id: int | None = None, skill: str | None = None) -> int:
    """Tempo de prática: soma os intervalos entre comandos, limitando pausas a 5 minutos."""
    q = select(Event.session_id, Event.ts, Event.duration_ms, Event.skills).order_by(Event.session_id, Event.ts)
    if session_id is not None:
        q = q.where(Event.session_id == session_id)
    total, last_sid, last_ts = 0.0, None, 0.0
    for sid, ts, dur, skills in s.execute(q):
        gap = min(ts - last_ts, 300.0) if sid == last_sid else 0.0
        if skill is None or skill in skills:
            total += max(gap, 0.0) + min(dur / 1000, 300.0) * (gap < 300)
        last_sid, last_ts = sid, ts + dur / 1000
    return int(total)


def start(s: Session, title: str = "", context: str = "estudo", module_id: int | None = None) -> StudySession:
    if context not in CONTEXTS:
        raise ValueError(f"Contexto inválido. Use: {', '.join(CONTEXTS)}")
    if active(s):
        raise ValueError("Já existe uma sessão ativa. Encerre-a antes de iniciar outra.")
    row = StudySession(title=title.strip()[:200] or "Sessão de estudo", context=context, module_id=module_id)
    s.add(row)
    put(s, "paused", False)
    s.flush()
    sync(s)
    return row


def stop(s: Session) -> StudySession | None:
    row = active(s)
    if row:
        row.ended_at = time.time()
        s.flush()
    sync(s)
    return row


def recover(s: Session) -> None:
    """Encerra a sessão aberta se a máquina foi reiniciada; mantém se só o serviço reiniciou."""
    row = active(s)
    if row:
        try:
            with open("/proc/stat") as fh:
                boot = next(float(ln.split()[1]) for ln in fh if ln.startswith("btime"))
        except (OSError, StopIteration):
            boot = 0.0
        if boot > row.started_at:
            row.ended_at = row.last_event_at or row.started_at
            s.flush()
    sync(s)
