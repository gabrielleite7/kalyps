"""Documentos do usuário com esquema por tipo. Todo texto é sanitizado antes de gravar."""

import time
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .catalog import SKILLS
from .db import Event, Record
from .sanitize import redact

Severity = Literal["informativa", "baixa", "media", "alta", "critica"]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=20000)


class Module(_M):
    """Módulo de estudo (Solyd ou outro curso)."""

    description: str = ""
    objectives: str = ""
    prerequisites: str = ""
    tools: str = ""
    skills: list[str] = Field(default_factory=list)
    progress: int = Field(0, ge=0, le=100)
    notes: str = ""
    exercises: str = ""
    assessments: str = ""
    reviewed_at: str = ""


class Note(_M):
    body: str = ""
    folder: Literal["Linux", "Networking", "Pentest", "Blue-Team", "Python", "Ferramentas", "Laboratorios", "Erros", "Projetos", "Relatorios", "Revisoes"] = "Linux"
    skill: str = ""
    tags: str = ""


class Goal(_M):
    skill: str = ""
    target: int = Field(50, ge=0, le=100)
    deadline: str = ""
    status: Literal["ativa", "concluida", "cancelada"] = "ativa"


class Activity(_M):
    """Atividade de CTF ou laboratório autorizado."""

    platform: Literal["TryHackMe", "Hack The Box", "PortSwigger Academy", "VulnHub", "PicoCTF", "OverTheWire", "Solyd", "Outro"] = "TryHackMe"
    status: Literal["planejada", "em andamento", "concluida"] = "planejada"
    objectives: str = ""
    skills: list[str] = Field(default_factory=list)
    hypotheses: str = ""
    evidence: str = ""
    notes: str = ""
    lessons: str = ""
    used_writeup: bool = False
    seconds: int = Field(0, ge=0)
    timer_started: float | None = None
    methodology: list[str] = Field(default_factory=list)


class Engagement(_M):
    """Avaliação de segurança autorizada."""

    client: str = ""
    authorization: str = ""
    scope: str = ""
    restrictions: str = ""
    methodology: str = ""
    status: Literal["planejamento", "em andamento", "relatorio", "encerrado"] = "planejamento"
    recommendations: str = ""


class Asset(_M):
    address: str = ""
    hostname: str = ""
    kind: str = ""
    segment: str = ""
    services: list[dict[str, Any]] = Field(default_factory=list)
    source: str = ""
    seen_at: float | None = None


class Finding(_M):
    severity: Severity = "media"
    status: Literal["indício", "confirmado", "corrigido", "falso positivo"] = "indício"
    asset: str = ""
    description: str = ""
    evidence: str = ""
    recommendation: str = ""
    cwe: str = ""


class Project(_M):
    """Projeto de desenvolvimento."""

    path: str = ""
    template: str = ""
    description: str = ""
    status: Literal["ideia", "em desenvolvimento", "concluido"] = "em desenvolvimento"
    skills: list[str] = Field(default_factory=list)


class Vuln(_M):
    data: dict[str, Any] = Field(default_factory=dict)


class Chat(_M):
    role: Literal["user", "mentor"] = "user"
    body: str = ""
    mode: str = ""
    source: str = ""


class Technique(_M):
    level: int = Field(0, ge=0, le=3)
    notes: str = ""


KINDS: dict[str, type[_M]] = {"modulo": Module, "nota": Note, "meta": Goal, "atividade": Activity, "avaliacao": Engagement, "ativo": Asset, "achado": Finding, "projeto": Project, "vuln": Vuln, "chat": Chat, "tecnica": Technique}
PARENTS = {"ativo": "avaliacao", "achado": "avaliacao"}


def _clean(value: Any) -> Any:
    if isinstance(value, str):
        return redact(value)
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    return value


def _validate(kind: str, data: dict[str, Any]) -> dict[str, Any]:
    if kind not in KINDS:
        raise ValueError(f"Tipo de registro desconhecido: {kind}")
    try:
        out = KINDS[kind](**data).model_dump()
    except ValidationError as exc:
        raise ValueError("; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())) from None
    skills = [*out["skills"]] if "skills" in out else []
    if out.get("skill"):
        skills.append(out["skill"])
    if bad := [k for k in skills if k not in SKILLS]:
        raise ValueError(f"Competência desconhecida: {', '.join(bad)}")
    return _clean(out)


def to_dict(r: Record) -> dict[str, Any]:
    return {"id": r.id, "kind": r.kind, "parent_id": r.parent_id, "title": r.title, "data": r.data, "created_at": r.created_at, "updated_at": r.updated_at}


def create(s: Session, kind: str, title: str, data: dict[str, Any], parent_id: int | None = None) -> Record:
    clean = _validate(kind, data)
    if not title.strip():
        raise ValueError("Informe um título.")
    if need := PARENTS.get(kind):
        parent = s.get(Record, parent_id) if parent_id else None
        if parent_id is not None and (parent is None or parent.kind != need):
            raise ValueError("Projeto de avaliação inexistente.")
        if kind == "achado" and parent is None:
            raise ValueError("Um achado precisa pertencer a uma avaliação.")
    r = Record(kind=kind, title=redact(title.strip())[:300], data=clean, parent_id=parent_id)
    s.add(r)
    s.flush()
    return r


def update(s: Session, rid: int, title: str | None, data: dict[str, Any] | None) -> Record:
    r = s.get(Record, rid)
    if r is None:
        raise LookupError("Registro inexistente.")
    if title is not None:
        if not title.strip():
            raise ValueError("Informe um título.")
        r.title = redact(title.strip())[:300]
    if data is not None:
        r.data = _validate(r.kind, {**r.data, **data})
    r.updated_at = time.time()
    s.flush()
    return r


def listing(s: Session, kind: str, parent_id: int | None = None, limit: int = 500, offset: int = 0) -> list[Record]:
    q = select(Record).where(Record.kind == kind)
    if parent_id is not None:
        q = q.where(Record.parent_id == parent_id)
    return list(s.scalars(q.order_by(Record.id if kind == "modulo" else Record.updated_at.desc()).limit(limit).offset(offset)))


def search(s: Session, query: str, limit: int = 30) -> list[dict[str, Any]]:
    words = [w for w in "".join(c if c.isalnum() else " " for c in query).split() if w]
    if not words:
        return []
    match = " ".join(f'"{w}"*' for w in words)
    out: list[dict[str, Any]] = []
    for (rowid,) in s.execute(text("SELECT rowid FROM search WHERE search MATCH :m ORDER BY rank LIMIT :n"), {"m": match, "n": limit}):
        if rowid % 2 == 0:
            if ev := s.get(Event, rowid // 2):
                out.append({"type": "evento", "id": ev.id, "title": ev.tool, "text": ev.command, "ts": ev.ts})
        elif (r := s.get(Record, rowid // 2)) and r.kind != "chat":
            body = " · ".join(v for v in r.data.values() if isinstance(v, str) and v)
            start = max(0, min((i for w in words if (i := body.lower().find(w.lower())) >= 0), default=0) - 40)
            out.append({"type": r.kind, "id": r.id, "title": r.title, "text": ("…" if start else "") + body[start:start + 160], "ts": r.updated_at})
    return out
