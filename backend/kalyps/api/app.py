"""API local. Escuta só em 127.0.0.1 e exige token em toda rota de dados."""

import asyncio
import contextlib
import hmac
import logging
import os
import time
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Header, HTTPException, Query, Request, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .. import __version__, ai, challenges, complete, db, devtools, helpdoc, hub, learning, paths, records, reports, review, security, sessions, settings
from ..catalog import CONCEPTS, SKILLS
from ..classify import CORRECTABLE, NEUTRAL, OUTCOMES
from ..db import Attempt, Event, Evidence, Record, StudySession
from ..diagnose import diagnose_event, diagnose_text, recurring
from ..observer import Observer, event_dict
from ..sanitize import redact
from ..scoring import INDICATORS, MIN_EVIDENCES, radar, refresh

log = logging.getLogger("kalyps.api")
ORIGINS = ["tauri://localhost", "http://tauri.localhost", "http://localhost:5173"]


def _session() -> Iterator[Session]:
    with db.session() as s:
        yield s


S = Annotated[Session, Depends(_session)]


def _valid(token: str) -> bool:
    return hmac.compare_digest(token.encode(), paths.token().encode())


def _auth(authorization: Annotated[str, Header()] = "") -> None:
    if not _valid(authorization.removeprefix("Bearer ")):
        raise HTTPException(401, "Token de acesso inválido.")


api = APIRouter(prefix="/api", dependencies=[Depends(_auth)])


# --- estado e sessões ---

@api.get("/status")
def get_status(s: S, request: Request) -> dict[str, Any]:
    obs: Observer = request.app.state.observer
    return {"version": __version__, **sessions.state(s), "queue": obs.queue.qsize(), "dropped": obs.dropped, "failed": obs.failed,
            "events_total": s.scalar(select(func.count()).select_from(Event)) or 0, "contexts": sessions.CONTEXTS, "docs": str(paths.documents())}


class SessionIn(BaseModel):
    title: str = ""
    context: str = "estudo"
    module_id: int | None = None


@api.post("/session")
def start_session(body: SessionIn, s: S) -> dict[str, Any]:
    if settings.get(s, "private"):
        raise ValueError("O modo privado está ativo. Desative-o para iniciar uma sessão.")
    return sessions.describe(s, sessions.start(s, redact(body.title), body.context, body.module_id))


@api.delete("/session")
def stop_session(s: S) -> dict[str, Any]:
    row = sessions.stop(s)
    if row is None:
        raise ValueError("Não há sessão ativa.")
    return sessions.describe(s, row)


@api.get("/sessions")
def list_sessions(s: S, limit: int = Query(50, le=500), offset: int = 0) -> list[dict[str, Any]]:
    return [sessions.describe(s, x) for x in s.scalars(select(StudySession).order_by(StudySession.id.desc()).limit(limit).offset(offset))]


@api.delete("/sessions/{sid}")
def delete_session(sid: int, s: S) -> dict[str, int]:
    row = s.get(StudySession, sid)
    if row is None:
        raise LookupError("Sessão inexistente.")
    n = reports.delete_events(s, ids=list(s.scalars(select(Event.id).where(Event.session_id == sid))))
    s.delete(row)
    s.flush()
    sessions.sync(s)
    complete.forget()
    return {"deleted": n}


@api.get("/sessions/{sid}/replay")
def replay(sid: int, s: S) -> dict[str, Any]:
    """Linha do tempo somente para leitura: nada é reexecutado."""
    row = s.get(StudySession, sid)
    if row is None:
        raise LookupError("Sessão inexistente.")
    end = row.ended_at or time.time()
    events = [event_dict(e) for e in s.scalars(select(Event).where(Event.session_id == sid).order_by(Event.ts).limit(5000))]
    by_id = {e["id"]: e for e in events}
    for e in events:
        fix = by_id.get(e["resolved_by"])
        e["resolution_seconds"] = round(fix["ts"] - e["ts"]) if fix else None
    notes = [records.to_dict(r) for r in s.scalars(select(Record).where(Record.kind == "nota", Record.created_at >= row.started_at, Record.created_at <= end))]
    scores = [{"skill": SKILLS[h.skill][0], "score": h.score, "ts": h.ts, "reason": h.reason} for h in s.scalars(select(db.ScoreHistory).where(db.ScoreHistory.ts >= row.started_at, db.ScoreHistory.ts <= end + 5).order_by(db.ScoreHistory.ts))]
    return {"session": sessions.describe(s, row), "events": events, "notes": notes, "scores": scores}


# --- eventos ---

@api.get("/events")
def list_events(s: S, limit: int = Query(50, le=500), offset: int = 0, outcome: str = "", tool: str = "", errors: bool = False) -> dict[str, Any]:
    q = select(Event)
    if outcome:
        q = q.where(Event.outcome == outcome)
    if tool:
        q = q.where(Event.tool == tool)
    if errors:
        q = q.where(Event.outcome.not_in(NEUTRAL))
    total = s.scalar(select(func.count()).select_from(q.subquery())) or 0
    return {"total": total, "items": [event_dict(e) for e in s.scalars(q.order_by(Event.id.desc()).limit(limit).offset(offset))], "outcomes": OUTCOMES}


@api.get("/events/{eid}/why")
def why(eid: int, s: S) -> dict[str, Any]:
    ev = s.get(Event, eid)
    if ev is None:
        raise LookupError("Evento inexistente.")
    return diagnose_event(s, ev).dict()


@api.get("/why")
def why_last(s: S) -> dict[str, Any]:
    ev = s.scalar(select(Event).where(Event.outcome != "sucesso").order_by(Event.id.desc()).limit(1))
    if ev is None:
        raise LookupError("Nenhum erro registrado.")
    return diagnose_event(s, ev).dict()


class TextIn(BaseModel):
    text: str = Field(max_length=20000)


@api.post("/why")
def why_text(body: TextIn) -> dict[str, Any]:
    return diagnose_text(redact(body.text)).dict()


class Ids(BaseModel):
    ids: list[int] = Field(max_length=5000)


@api.post("/events/delete")
def delete_events(body: Ids, s: S) -> dict[str, int]:
    n = reports.delete_events(s, ids=body.ids)
    complete.forget()
    return {"deleted": n}


class Outcome(BaseModel):
    outcome: str


@api.patch("/events/{eid}")
def reclassify(eid: int, body: Outcome, s: S) -> dict[str, Any]:
    """Revisão manual: corrige a classificação e as evidências ligadas a ela."""
    ev = s.get(Event, eid)
    if ev is None:
        raise LookupError("Evento inexistente.")
    if body.outcome not in OUTCOMES:
        raise ValueError("Classificação desconhecida.")
    was_correctable = ev.outcome in CORRECTABLE
    ev.outcome, ev.confidence, ev.reviewed = body.outcome, 1.0, True
    touched: set[str] = set()
    if body.outcome != "sucesso":
        rows = list(s.scalars(select(Evidence).where(Evidence.source == "comando", Evidence.source_id == eid, Evidence.indicator == "pratica")))
        touched |= {r.skill for r in rows}
        for r in rows:
            s.delete(r)
    if was_correctable and body.outcome not in CORRECTABLE and ev.resolved_by:
        rows = list(s.scalars(select(Evidence).where(Evidence.source == "comando", Evidence.source_id == ev.resolved_by, Evidence.indicator == "correcao", Evidence.detail.like(f"%(evento #{eid})"))))
        touched |= {r.skill for r in rows}
        for r in rows:
            s.delete(r)
        ev.resolved_by = None
    changes = refresh(s, touched, f"revisão manual do evento #{eid}")
    return {"event": event_dict(ev), "changes": changes}


@api.get("/errors")
def errors(s: S, days: int = 30) -> list[dict[str, Any]]:
    return recurring(s, days)


# --- competências ---

@api.get("/radar")
def get_radar(s: S, at: float | None = None) -> dict[str, Any]:
    return {"skills": radar(s, at), "min_evidences": MIN_EVIDENCES, "indicators": INDICATORS}


@api.get("/skills/{skill}")
def get_skill(skill: str, s: S) -> dict[str, Any]:
    return learning.skill_detail(s, skill)


@api.delete("/evidences/{eid}")
def delete_evidence(eid: int, s: S) -> dict[str, Any]:
    row = s.get(Evidence, eid)
    if row is None:
        raise LookupError("Evidência inexistente.")
    skill = row.skill
    s.delete(row)
    return {"changes": refresh(s, {skill}, "evidência contestada pelo usuário")}


@api.get("/recommendations")
def get_recommendations(s: S) -> list[dict[str, Any]]:
    return learning.recommendations(s)


@api.get("/tree")
def get_tree(s: S) -> dict[str, Any]:
    return learning.tree(s)


@api.get("/graph")
def get_graph(s: S, until: float | None = None) -> dict[str, Any]:
    return learning.graph(s, until)


@api.get("/progress")
def get_progress(s: S, days: int = Query(90, le=3650)) -> dict[str, Any]:
    return learning.progress(s, days)


@api.get("/catalog")
def catalog() -> dict[str, Any]:
    return {"skills": [{"id": k, "name": v[0], "category": v[1]} for k, v in SKILLS.items()], "concepts": {k: v[0] for k, v in CONCEPTS.items()},
            "templates": [{"id": k, "name": v[0], "text": v[1]} for k, v in devtools.TEMPLATES.items()], "scenarios": [{"id": k, "name": v[0], "technique": v[1], "rule": v[2]} for k, v in security.SCENARIOS.items()],
            "modes": learning.MODES, "contexts": sessions.CONTEXTS}


# --- aprendizado ---

@api.get("/help/{tool}")
def get_help(tool: str) -> dict[str, Any]:
    return helpdoc.lookup(tool)


@api.get("/review")
def review_queue(s: S, limit: int = Query(20, le=100), skill: str | None = None) -> dict[str, Any]:
    return review.queue(s, limit, skill)


class AnswerIn(BaseModel):
    id: str
    option: int | None = None
    confident: bool = True


@api.post("/review")
def review_answer(body: AnswerIn, s: S) -> dict[str, Any]:
    out = review.answer(s, body.id, body.option, body.confident)
    hub.publish("pontuacao", changes=out["changes"])
    return out


@api.get("/challenges")
def list_challenges(s: S) -> list[dict[str, Any]]:
    return challenges.listing(s)


@api.post("/challenges/{cid}/start")
def start_challenge(cid: str, s: S) -> dict[str, Any]:
    return challenges.describe(challenges.start(s, cid))


@api.post("/attempts/{aid}/{action}")
def attempt_action(aid: int, action: str, s: S) -> dict[str, Any]:
    if action == "check":
        out = challenges.check(s, aid)
        hub.publish("pontuacao", changes=out["changes"])
        return out
    actions = {"hint": challenges.hint, "reset": challenges.reset, "quit": challenges.give_up}
    if action not in actions:
        raise LookupError("Ação inexistente.")
    return {"attempt": challenges.describe(actions[action](s, aid))}


class MentorIn(BaseModel):
    question: str = Field("", max_length=8000)
    mode: str = "mentor"


@api.post("/mentor")
def ask_mentor(body: MentorIn, s: S) -> dict[str, Any]:
    out = learning.mentor(s, body.question, body.mode)
    if not settings.get(s, "private"):
        if body.question.strip():
            records.create(s, "chat", "você", {"role": "user", "body": body.question, "mode": body.mode})
        records.create(s, "chat", "mentor", {"role": "mentor", "body": out["text"], "mode": body.mode, "source": out["source"]})
    return out


class CodeIn(BaseModel):
    code: str = Field(max_length=100_000)
    language: str = "python"
    task: str = "explicar"


CODE_TASKS = {"explicar": "Explique o que o código faz, passo a passo, e o raciocínio por trás.", "erros": "Encontre erros e riscos de segurança. Explique cada um e mostre a correção.",
              "refatorar": "Proponha uma refatoração e justifique cada mudança.", "testes": "Escreva testes unitários e explique o que cada um garante.", "documentar": "Escreva a documentação do código.",
              "desempenho": "Analise a complexidade e possíveis gargalos.", "exercicio": "Crie um exercício curto que pratique os mesmos conceitos, sem a solução."}


@api.post("/code")
def code_mentor(body: CodeIn) -> dict[str, Any]:
    if body.task not in CODE_TASKS:
        raise ValueError("Tarefa desconhecida.")
    findings = devtools.analyze_text(body.code, "trecho.py" if body.language == "python" else "trecho.txt")
    try:
        r = ai.ask(f"{CODE_TASKS[body.task]} Linguagem: {body.language}.", body.code, "programacao", 1500)
        return {"findings": findings, "text": r["text"], "source": r["model"], "ai_error": None}
    except ai.AiError as exc:
        return {"findings": findings, "text": "", "source": "análise local", "ai_error": str(exc)}


# --- registros ---

class RecordIn(BaseModel):
    title: str | None = None
    data: dict[str, Any] = Field(default_factory=dict)
    parent_id: int | None = None


@api.get("/records/{kind}")
def list_records(kind: str, s: S, parent: int | None = None, limit: int = Query(500, le=2000), offset: int = 0) -> list[dict[str, Any]]:
    if kind not in records.KINDS:
        raise LookupError("Tipo inexistente.")
    return [records.to_dict(r) for r in records.listing(s, kind, parent, limit, offset)]


@api.post("/records/{kind}")
def create_record(kind: str, body: RecordIn, s: S) -> dict[str, Any]:
    return records.to_dict(records.create(s, kind, body.title or "", body.data, body.parent_id))


@api.put("/record/{rid}")
def update_record(rid: int, body: RecordIn, s: S) -> dict[str, Any]:
    r = records.update(s, rid, body.title, body.data)
    if r.kind == "atividade" and r.data["status"] == "concluida":
        _activity_evidence(s, r)
    return records.to_dict(r)


def _activity_evidence(s: Session, r: Record) -> None:
    """Conclusão declarada vale como resolução independente só com evidência e lições escritas."""
    from ..scoring import add_evidence

    s.query(Evidence).filter(Evidence.source == "atividade", Evidence.source_id == r.id).delete()
    if len(r.data["evidence"].strip()) >= 30 and len(r.data["lessons"].strip()) >= 30:
        for k in r.data["skills"]:
            add_evidence(s, k, "independencia", 0.2 if r.data["used_writeup"] else 0.8, f"atividade:{r.id}", "atividade", r.id, f"{r.data['platform']}: {r.title}" + (" (com writeup)" if r.data["used_writeup"] else ""))
    hub.publish("pontuacao", changes=refresh(s, set(r.data["skills"]), f"atividade: {r.title}"))


@api.delete("/record/{rid}")
def delete_record(rid: int, s: S) -> dict[str, bool]:
    r = s.get(Record, rid)
    if r is None:
        raise LookupError("Registro inexistente.")
    touched = set()
    if r.kind == "atividade":
        for e in list(s.scalars(select(Evidence).where(Evidence.source == "atividade", Evidence.source_id == rid))):
            touched.add(e.skill)
            s.delete(e)
    s.delete(r)
    refresh(s, touched, "atividade removida")
    return {"ok": True}


@api.get("/search")
def search(q: str, s: S) -> list[dict[str, Any]]:
    return records.search(s, q)


# --- segurança ---

@api.get("/soc")
def soc(s: S, hours: int = Query(24, ge=1, le=720)) -> dict[str, Any]:
    return security.soc_scan(s, hours)


class XmlIn(BaseModel):
    xml: str
    parent_id: int | None = None


@api.post("/nmap")
def import_nmap(body: XmlIn, s: S) -> dict[str, int]:
    return security.import_nmap(s, body.xml, body.parent_id)


@api.get("/engagement/{rid}/report")
def engagement_report(rid: int, s: S, format: str = "") -> dict[str, str]:
    md = security.engagement_report(s, rid)
    r = s.get(Record, rid)
    assert r is not None
    return {"path": reports.export_document(r.title, md, format)} if format else {"markdown": md}


@api.get("/attack")
def attack(s: S) -> dict[str, Any]:
    return security.attack(s)


@api.post("/attack/download")
def attack_download(s: S) -> dict[str, Any]:
    return security.attack_download(s)


@api.get("/cve/{cve_id}")
def cve(cve_id: str, s: S, refresh: bool = False) -> dict[str, Any]:
    return security.cve(s, cve_id, refresh)


@api.post("/cve/{cve_id}/translate")
def cve_translate(cve_id: str) -> dict[str, str]:
    with db.session() as s:
        text = security.cve(s, cve_id)["description"]
    return {"text": ai.ask("Traduza para português do Brasil a descrição da vulnerabilidade, mantendo nomes de produtos e versões.", text, "seguranca")["text"]}


@api.get("/purple/{scenario}")
def purple(scenario: str, seed: int = 1) -> list[dict[str, Any]]:
    return security.purple_events(scenario, seed)


class RuleIn(BaseModel):
    rule: str = Field(max_length=2000)
    seed: int = 1


@api.post("/purple/{scenario}")
def purple_run(scenario: str, body: RuleIn) -> dict[str, Any]:
    return security.purple_run(scenario, body.seed, body.rule)


# --- desenvolvimento ---

class ForgeIn(BaseModel):
    name: str
    template: str
    parent: str = ""
    git: bool = True
    venv: bool = False


@api.post("/forge")
def forge(body: ForgeIn, s: S) -> dict[str, Any]:
    out = devtools.forge(body.name, body.template, body.parent, body.git, body.venv)
    records.create(s, "projeto", body.name, {"path": out["path"], "template": body.template, "description": devtools.TEMPLATES[body.template][1], "skills": ["python", "devsec"]})
    return out


@api.get("/project-stats/{rid}")
def project_stats(rid: int, s: S) -> dict[str, Any]:
    r = s.get(Record, rid)
    if r is None or r.kind != "projeto":
        raise LookupError("Projeto inexistente.")
    return devtools.project_stats(r.data["path"]) if r.data["path"] else {"exists": False}


class PathIn(BaseModel):
    path: str


@api.post("/code-review")
def code_review(body: PathIn, s: S) -> dict[str, Any]:
    if not body.path.strip():
        raise ValueError("Informe o caminho do projeto.")
    return devtools.review(body.path, settings.get(s, "offline"))


# --- relatórios e dados ---

class ImageIn(BaseModel):
    name: str
    data: str = Field(max_length=40_000_000)


@api.post("/export/image")
def export_image(body: ImageIn) -> dict[str, str]:
    return {"path": reports.save_image(body.name, body.data)}


@api.get("/portfolio")
def portfolio(s: S, format: str = "") -> dict[str, Any]:
    data, md = reports.portfolio(s)
    return {"path": reports.export_document("portfolio", md, format, data)} if format else {"markdown": md}


@api.get("/report")
def report(s: S, days: int = 7, format: str = "") -> dict[str, str]:
    md = redact(reports.progress_report(s, days))
    return {"path": reports.export_document("relatorio-estudo", md, format)} if format else {"markdown": md}


@api.post("/obsidian")
def obsidian(s: S) -> dict[str, Any]:
    return reports.obsidian(s)


@api.post("/data/export")
def data_export(s: S) -> dict[str, str]:
    return {"path": reports.export_all(s)}


class WipeIn(BaseModel):
    confirm: str
    everything: bool = False


@api.post("/data/wipe")
def data_wipe(body: WipeIn) -> dict[str, bool]:
    if body.confirm != "APAGAR":
        raise ValueError("Digite APAGAR para confirmar.")
    with db.session() as s:
        reports.wipe(s, body.everything)
    reports.compact()
    complete.forget()
    hub.publish("recarregar")
    return {"ok": True}


class DestIn(BaseModel):
    path: str = ""


@api.post("/backup")
def backup(body: DestIn) -> dict[str, str]:
    return {"path": reports.backup(body.path)}


@api.post("/restore")
def restore(body: DestIn) -> dict[str, str]:
    previous = reports.restore(body.path)
    with db.session() as s:
        sessions.sync(s)
    complete.forget()
    hub.publish("recarregar")
    return {"previous": previous}


# --- configuração ---

@api.get("/settings")
def get_settings(s: S) -> dict[str, Any]:
    return settings.everything(s)


class ValueIn(BaseModel):
    value: Any


@api.put("/settings/{key}")
def put_setting(key: str, body: ValueIn, s: S) -> dict[str, Any]:
    value = settings.put(s, key, body.value)
    s.flush()
    if key in ("paused", "private", "offline", "ai"):
        sessions.sync(s)
    if key == "weights":
        hub.publish("pontuacao", changes=refresh(s, set(SKILLS), "pesos alterados"))
    else:
        hub.publish("recarregar")
    return {"value": value}


@api.get("/ai")
def ai_status() -> dict[str, Any]:
    return ai.status()


class KeyIn(BaseModel):
    key: str = Field(max_length=500)


@api.put("/ai/{provider}/key")
def ai_key(provider: str, body: KeyIn, s: S) -> dict[str, bool]:
    if provider not in settings.get(s, "ai")["providers"]:
        raise LookupError("Provedor inexistente.")
    ai.set_key(provider, body.key.strip())
    return {"has_key": bool(ai.get_key(provider))}


@api.get("/ai/{provider}/models")
def ai_models(provider: str) -> list[str]:
    return ai.models(provider)


@api.post("/ai/test")
def ai_test() -> dict[str, str]:
    return ai.ask("Responda apenas: conexão confirmada.", max_tokens=200)


@api.get("/doctor")
def doctor(request: Request) -> list[dict[str, Any]]:
    from ..doctor import checks

    obs: Observer = request.app.state.observer
    return [*checks(), {"name": "Fila do observer", "ok": not (obs.dropped or obs.failed), "detail": f"{obs.queue.qsize()} na fila, {obs.dropped} descartados, {obs.failed} com falha", "fix": "Consulte journalctl --user -u kalyps-observer"}]


# --- aplicação ---

async def _maintenance() -> None:
    while True:
        try:
            await asyncio.to_thread(_retention)
        except Exception:
            log.exception("falha na manutenção")
        await asyncio.sleep(6 * 3600)


def _retention() -> None:
    with db.session() as s:
        days = settings.get(s, "retention_days")
        if days:
            reports.delete_events(s, before=time.time() - days * 86400)


@contextlib.asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await asyncio.to_thread(db.init)
    hub.bind(asyncio.get_running_loop())
    app.state.observer = Observer()
    await app.state.observer.start()
    with db.session() as s:
        sessions.recover(s)
    job = asyncio.create_task(_maintenance())
    yield
    job.cancel()
    await app.state.observer.stop()
    hub.bind(None)
    db.dispose()


def ui_dir() -> Path:
    override = os.environ.get("KALYPS_UI")
    here = Path(__file__).resolve()
    candidates = [Path(override)] if override else [here.parents[1] / "ui", here.parents[3] / "apps/dashboard/dist"]
    return next((c for c in candidates if (c / "index.html").is_file()), candidates[0])


def create_app() -> FastAPI:
    app = FastAPI(title="KALYPS", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(CORSMiddleware, allow_origins=ORIGINS, allow_methods=["*"], allow_headers=["authorization", "content-type"])
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "testserver"])  # impede DNS rebinding

    @app.exception_handler(ValueError)
    async def _bad(_: Request, exc: ValueError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, 400)

    @app.exception_handler(LookupError)
    async def _missing(_: Request, exc: LookupError) -> JSONResponse:
        return JSONResponse({"detail": str(exc.args[0]) if exc.args else "Não encontrado."}, 404)

    @app.exception_handler(PermissionError)
    async def _denied(_: Request, exc: PermissionError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, 403)

    @app.exception_handler(OSError)
    async def _os(_: Request, exc: OSError) -> JSONResponse:
        return JSONResponse({"detail": f"Falha de arquivo: {exc.strerror or exc}"}, 400)

    @app.exception_handler(ai.AiError)
    async def _ai(_: Request, exc: ai.AiError) -> JSONResponse:
        return JSONResponse({"detail": str(exc)}, 409)

    @app.websocket("/ws")
    async def ws(sock: WebSocket) -> None:
        origin = sock.headers.get("origin", "")
        if origin and origin not in ORIGINS and origin.split("://")[-1] != sock.headers.get("host"):
            await sock.close(4403)
            return
        await sock.accept()
        try:  # o token vai na primeira mensagem para não aparecer em URL ou log
            if not _valid(await asyncio.wait_for(sock.receive_text(), 5)):
                await sock.close(4401)
                return
        except (TimeoutError, WebSocketDisconnect):
            return
        q = hub.subscribe()
        reader = asyncio.create_task(sock.receive_text())
        try:
            await sock.send_json({"type": "pronto"})
            while True:
                getter = asyncio.create_task(q.get())
                done, _ = await asyncio.wait({getter, reader}, return_when=asyncio.FIRST_COMPLETED)
                if reader in done:
                    getter.cancel()
                    if reader.exception():
                        return
                    reader = asyncio.create_task(sock.receive_text())
                    if getter not in done:
                        continue
                await sock.send_json(getter.result())
        except (WebSocketDisconnect, RuntimeError):
            pass
        finally:
            reader.cancel()
            hub.unsubscribe(q)

    app.include_router(api)
    ui = ui_dir()
    if ui.is_dir():
        app.mount("/", StaticFiles(directory=ui, html=True), name="ui")
    return app


def serve() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    os.umask(0o077)
    paths.token()
    port = paths.port()
    paths.write_private(paths.data() / "port", str(port))
    paths.write_private(paths.runtime() / "pid", str(os.getpid()))
    uvicorn.run(create_app(), host="127.0.0.1", port=port, log_level="warning", access_log=False, ws_max_size=65536, timeout_graceful_shutdown=2)
