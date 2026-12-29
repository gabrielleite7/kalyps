"""Persistência em SQLite (WAL) com SQLAlchemy 2 e migrações Alembic."""

import json
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from sqlalchemy import JSON, Boolean, Engine, Float, ForeignKey, Index, Integer, String, Text, create_engine, event
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column, sessionmaker

from . import paths


class Base(DeclarativeBase):
    type_annotation_map = {dict[str, Any]: JSON, list[str]: JSON}


class Setting(Base):
    __tablename__ = "settings"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[Any] = mapped_column(JSON)


class StudySession(Base):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(200), default="Sessão de estudo")
    context: Mapped[str] = mapped_column(String(40), default="estudo")
    module_id: Mapped[int | None] = mapped_column(Integer)
    started_at: Mapped[float] = mapped_column(Float, default=time.time)
    ended_at: Mapped[float | None] = mapped_column(Float)
    last_event_at: Mapped[float | None] = mapped_column(Float)


class Event(Base):
    """Comando observado, já sanitizado."""

    __tablename__ = "events"
    id: Mapped[int] = mapped_column(primary_key=True)
    session_id: Mapped[int] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"), index=True)
    shell: Mapped[str] = mapped_column(String(40))
    ts: Mapped[float] = mapped_column(Float, index=True)
    duration_ms: Mapped[int] = mapped_column(Integer)
    exit_code: Mapped[int] = mapped_column(Integer)
    tool: Mapped[str] = mapped_column(String(80), index=True)
    shape: Mapped[str] = mapped_column(String(300))
    command: Mapped[str] = mapped_column(Text)
    cwd: Mapped[str] = mapped_column(Text)
    skills: Mapped[list[str]] = mapped_column(JSON, default=list)
    outcome: Mapped[str] = mapped_column(String(40), index=True)
    confidence: Mapped[float] = mapped_column(Float)
    reviewed: Mapped[bool] = mapped_column(Boolean, default=False)
    duplicate: Mapped[bool] = mapped_column(Boolean, default=False)
    output: Mapped[str | None] = mapped_column(Text)
    resolved_by: Mapped[int | None] = mapped_column(Integer)


class Evidence(Base):
    """Fato que sustenta uma pontuação. Nunca é criado sem uma origem verificável."""

    __tablename__ = "evidences"
    __table_args__ = (Index("ix_evidence_skill", "skill", "indicator"), Index("ix_evidence_source", "source", "source_id"))
    id: Mapped[int] = mapped_column(primary_key=True)
    skill: Mapped[str] = mapped_column(String(40))
    indicator: Mapped[str] = mapped_column(String(20))
    value: Mapped[float] = mapped_column(Float)
    weight: Mapped[float] = mapped_column(Float, default=1.0)
    key: Mapped[str] = mapped_column(String(300))
    source: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[int] = mapped_column(Integer)
    detail: Mapped[str] = mapped_column(Text)
    ts: Mapped[float] = mapped_column(Float, default=time.time)


class ScoreHistory(Base):
    __tablename__ = "score_history"
    id: Mapped[int] = mapped_column(primary_key=True)
    skill: Mapped[str] = mapped_column(String(40), index=True)
    ts: Mapped[float] = mapped_column(Float, default=time.time, index=True)
    score: Mapped[float | None] = mapped_column(Float)
    confidence: Mapped[float] = mapped_column(Float)
    coverage: Mapped[float] = mapped_column(Float)
    reason: Mapped[str] = mapped_column(String(200), default="")


class Record(Base):
    """Documentos do usuário (módulos, notas, projetos, achados...) validados por tipo em records.py."""

    __tablename__ = "records"
    id: Mapped[int] = mapped_column(primary_key=True)
    kind: Mapped[str] = mapped_column(String(30), index=True)
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("records.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    data: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)
    created_at: Mapped[float] = mapped_column(Float, default=time.time)
    updated_at: Mapped[float] = mapped_column(Float, default=time.time, onupdate=time.time)


class Card(Base):
    """Estado FSRS de uma pergunta da base de conhecimento."""

    __tablename__ = "cards"
    question_id: Mapped[str] = mapped_column(String(40), primary_key=True)
    skill: Mapped[str] = mapped_column(String(40), index=True)
    stability: Mapped[float] = mapped_column(Float)
    difficulty: Mapped[float] = mapped_column(Float)
    last_review: Mapped[float] = mapped_column(Float)
    due: Mapped[float] = mapped_column(Float, index=True)
    reps: Mapped[int] = mapped_column(Integer, default=0)
    lapses: Mapped[int] = mapped_column(Integer, default=0)


class Attempt(Base):
    """Tentativa de desafio. `expected` nunca sai pela API."""

    __tablename__ = "attempts"
    id: Mapped[int] = mapped_column(primary_key=True)
    challenge: Mapped[str] = mapped_column(String(40), index=True)
    started_at: Mapped[float] = mapped_column(Float, default=time.time)
    finished_at: Mapped[float | None] = mapped_column(Float)
    hints_used: Mapped[int] = mapped_column(Integer, default=0)
    checks: Mapped[int] = mapped_column(Integer, default=0)
    status: Mapped[str] = mapped_column(String(20), default="ativo")
    expected: Mapped[dict[str, Any]] = mapped_column(JSON, default=dict)


class AiCache(Base):
    __tablename__ = "ai_cache"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    text: Mapped[str] = mapped_column(Text)
    model: Mapped[str] = mapped_column(String(120))
    ts: Mapped[float] = mapped_column(Float, default=time.time)


class AiUsage(Base):
    __tablename__ = "ai_usage"
    id: Mapped[int] = mapped_column(primary_key=True)
    ts: Mapped[float] = mapped_column(Float, default=time.time, index=True)
    provider: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(120))
    tokens: Mapped[int] = mapped_column(Integer)


_engine: Engine | None = None
_factory: sessionmaker[Session] | None = None


def make_engine(path: Path) -> Engine:
    engine = create_engine(f"sqlite:///{path}", connect_args={"timeout": 5, "check_same_thread": False},
                           json_serializer=lambda v: json.dumps(v, ensure_ascii=False))

    @event.listens_for(engine, "connect")
    def _pragmas(conn: Any, _: Any) -> None:
        cur = conn.cursor()
        for pragma in ("journal_mode=WAL", "synchronous=NORMAL", "foreign_keys=ON", "busy_timeout=5000", "secure_delete=ON"):
            cur.execute(f"PRAGMA {pragma}")
        cur.close()

    return engine


def migrate() -> None:
    import os

    from alembic import command
    from alembic.config import Config

    cfg = Config()
    cfg.set_main_option("script_location", str(Path(__file__).parent / "alembic"))
    path = paths.db_file()
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{path}".replace("%", "%%"))
    command.upgrade(cfg, "head")
    os.chmod(path, 0o600)


def init() -> None:
    global _engine, _factory
    dispose()
    migrate()
    _engine = make_engine(paths.db_file())
    _factory = sessionmaker(_engine, expire_on_commit=False)


def dispose() -> None:
    global _engine, _factory
    if _engine is not None:
        _engine.dispose()
    _engine = _factory = None


@contextmanager
def session() -> Iterator[Session]:
    if _factory is None:
        init()
    assert _factory is not None
    with _factory() as s:
        try:
            yield s
            s.commit()
        except BaseException:
            s.rollback()
            raise
