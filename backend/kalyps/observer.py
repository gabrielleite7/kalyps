"""kalyps-observer: recebe eventos do ZSH por socket Unix e os processa fora do terminal.

Protocolo: campos separados por 0x1f, registros terminados por 0x1e.
  E shell inicio duracao_ms saida pipestatus cwd comando   evento concluído
  O shell texto                                            saída capturada por 'kalyps run'
  S cwd linha                                              pedido de sugestão -> G sufixo
O comando bruto existe só em memória até a sanitização.
"""

import asyncio
import contextlib
import logging
import os
import re
import socket
import struct
import time
from collections import OrderedDict
from difflib import SequenceMatcher
from pathlib import Path
from typing import Any

from sqlalchemy import select

from . import db, hub, paths, sessions
from .classify import CORRECTABLE, classify, confirmed, parse, responsible, suggest_command
from .complete import suggest
from .db import Event
from .diagnose import diagnose_event
from .sanitize import anonymize_home, redact_command, redact_output
from .scoring import add_evidence, refresh
from .settings import get

log = logging.getLogger("kalyps.observer")
QUEUE_LIMIT = 500
RECORD_LIMIT = 64 * 1024
_RUN_PREFIX = re.compile(r"^\s*kalyps\s+run\s+(?:--stdout\s+)?(?:--\s+)?")
_outputs: OrderedDict[str, str] = OrderedDict()


def _ignored(cwd: str, dirs: list[str]) -> bool:
    here = Path(cwd)
    return any(here == (p := Path(d).expanduser()) or p in here.parents for d in dirs)


def process(shell: str, ts: float, duration_ms: int, exit_code: int, pipestatus: list[int], cwd: str, raw: str) -> dict[str, Any] | None:
    """Sanitiza, classifica, persiste e pontua um comando. Devolve None quando ignorado."""
    if not raw.strip() or raw.startswith(" "):
        return None
    captured = None
    if m := _RUN_PREFIX.match(raw):
        raw, captured = raw[m.end():], _outputs.pop(shell, None)
    with db.session() as s:
        current = sessions.active(s)
        if current is None or not sessions.observing(s) or _ignored(cwd, get(s, "ignored_dirs")):
            return None
        command = redact_command(raw)
        segments = parse(command)
        if any(seg.tool in get(s, "ignored_tools") for seg in segments) or (segments and segments[0].tool in ("kalyps", "ajuda")):
            return None
        shell, ts = shell[:40], min(ts, time.time())
        if s.scalar(select(Event.id).where(Event.shell == shell, Event.ts == ts, Event.command == command).limit(1)):
            return None  # retransmissão
        seg = responsible(segments, exit_code, pipestatus)
        outcome, confidence = classify(seg, exit_code, captured, current.context, cwd)
        repeated = s.scalar(select(Event.id).where(Event.session_id == current.id, Event.command == command).limit(1)) is not None
        ev = Event(
            session_id=current.id, shell=shell, ts=ts, duration_ms=max(0, duration_ms), exit_code=exit_code,
            tool=seg.tool if seg else "?", shape=seg.shape if seg else "?", command=command, cwd=anonymize_home(cwd)[:500],
            skills=sorted({k for x in segments for k in x.skills}), outcome=outcome, confidence=confidence, duplicate=repeated, output=captured,
        )
        s.add(ev)
        current.last_event_at = ts
        s.flush()
        touched = _evidence(s, ev, confirmed(segments, exit_code, pipestatus))
        changes = refresh(s, touched, f"comando #{ev.id}: {ev.tool}")
        diagnosis = diagnose_event(s, ev).dict() if outcome in CORRECTABLE else None
        message = {"event": event_dict(ev), "changes": changes, "diagnosis": diagnosis}
    hub.publish("evento", **message)
    return message


def _evidence(s: Any, ev: Event, good: list[Any]) -> set[str]:
    touched: set[str] = set()
    day = time.strftime("%Y-%m-%d", time.localtime(ev.ts))
    for seg in {x.shape: x for x in good}.values():
        for skill in seg.skills:
            known = s.scalar(select(db.Evidence.id).where(
                db.Evidence.skill == skill, db.Evidence.indicator == "pratica", db.Evidence.key == seg.shape[:300],
                db.Evidence.ts >= time.mktime(time.strptime(day, "%Y-%m-%d"))).limit(1))
            if known is None:
                add_evidence(s, skill, "pratica", 1.0, seg.shape, "comando", ev.id, f"Uso correto de {seg.shape}", seg.weight, ev.ts)
                touched.add(skill)
    if not good:
        return touched
    tools = {x.tool for x in good}
    pending = s.scalars(select(Event).where(
        Event.session_id == ev.session_id, Event.shell == ev.shell, Event.id < ev.id, Event.ts > ev.ts - 900,
        Event.outcome.in_(CORRECTABLE), Event.resolved_by.is_(None)).order_by(Event.id.desc()).limit(10))
    for failed in pending:
        fixed = failed.tool if failed.tool in tools else (suggest_command(failed.tool) if failed.exit_code == 127 else None)
        if fixed not in tools or failed.command == ev.command and failed.outcome == "indefinido" or not _retry(failed, ev, fixed):
            continue
        failed.resolved_by = ev.id
        skills = {k for x in good if x.tool == fixed for k in x.skills} | {"problemas"}
        for skill in skills:
            add_evidence(s, skill, "correcao", 1.0, f"{fixed}:{failed.outcome}", "comando", ev.id, f"Corrigiu '{failed.outcome}' em {failed.tool} (evento #{failed.id})", ts=ev.ts)
        touched |= skills
    return touched


def _retry(failed: Event, ev: Event, fixed: str) -> bool:
    """Usar a mesma ferramenta para outra coisa não corrige nada: é preciso repetir a tentativa."""
    old = failed.command.replace(failed.tool, fixed, 1)
    targets = {w for w in old.split() if len(w) > 2 and not w.startswith("-")} - {fixed, "sudo"}
    return bool(targets & set(ev.command.split())) or SequenceMatcher(None, old, ev.command).ratio() >= 0.7


def event_dict(ev: Event) -> dict[str, Any]:
    return {c.key: getattr(ev, c.key) for c in Event.__table__.columns}


class Observer:
    def __init__(self) -> None:
        self.queue: asyncio.Queue[tuple[Any, ...]] = asyncio.Queue(maxsize=QUEUE_LIMIT)
        self.dropped = 0
        self.failed = 0
        self._server: asyncio.Server | None = None
        self._worker: asyncio.Task[None] | None = None

    async def start(self) -> None:
        path = paths.socket_file()
        path.unlink(missing_ok=True)
        old = os.umask(0o177)
        try:
            self._server = await asyncio.start_unix_server(self._client, path=str(path), limit=RECORD_LIMIT)
        finally:
            os.umask(old)
        self._worker = asyncio.create_task(self._consume())

    async def stop(self) -> None:
        if self._server:
            self._server.close()
        if self._worker:
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(self.queue.join(), 3)
            self._worker.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._worker
        paths.socket_file().unlink(missing_ok=True)
        paths.observing_flag().unlink(missing_ok=True)

    async def _client(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            sock = writer.get_extra_info("socket")
            _, uid, _ = struct.unpack("3i", sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            if uid != os.getuid():
                return
            while True:
                record = (await reader.readuntil(b"\x1e"))[:-1].decode("utf-8", "replace").split("\x1f")
                if record[0] == "S" and len(record) == 3:
                    try:
                        suffix = await asyncio.to_thread(suggest, record[2], record[1])
                    except Exception:
                        log.exception("falha ao sugerir")
                        suffix = ""
                    writer.write(f"G\x1f{suffix}\x1e".encode())
                    await writer.drain()
                else:
                    self.accept(record)
        except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, ConnectionError):
            pass
        finally:
            writer.close()

    def accept(self, f: list[str]) -> None:
        try:
            if f[0] == "O" and len(f) == 3:
                _outputs[f[1]] = redact_output(f[2])
                while len(_outputs) > 32:
                    _outputs.popitem(last=False)
            elif f[0] == "E" and len(f) == 8:
                item = (f[1], float(f[2]), int(f[3]), int(f[4]), [int(x) for x in f[5].split()], f[6], f[7])
                self.queue.put_nowait(item)
            else:
                log.warning("registro desconhecido descartado (%d campos)", len(f))
        except asyncio.QueueFull:
            self.dropped += 1
            log.warning("fila cheia: %d eventos descartados", self.dropped)
        except ValueError:
            log.warning("registro malformado descartado")

    async def _consume(self) -> None:
        while True:
            item = await self.queue.get()
            try:
                for attempt in range(4):
                    try:
                        await asyncio.to_thread(process, *item)
                        break
                    except Exception as exc:  # banco ocupado: tenta de novo sem perder o evento
                        if "locked" not in str(exc) or attempt == 3:
                            raise
                        await asyncio.sleep(0.5 * 2**attempt)
            except Exception:
                self.failed += 1
                log.exception("evento não processado")
            finally:
                self.queue.task_done()
