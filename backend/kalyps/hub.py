"""Distribuição de eventos em tempo real para os clientes WebSocket."""

import asyncio
from typing import Any

_clients: set[asyncio.Queue[dict[str, Any]]] = set()
_loop: asyncio.AbstractEventLoop | None = None


def bind(loop: asyncio.AbstractEventLoop | None) -> None:
    global _loop
    _loop = loop


def subscribe() -> asyncio.Queue[dict[str, Any]]:
    q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=200)
    _clients.add(q)
    return q


def unsubscribe(q: asyncio.Queue[dict[str, Any]]) -> None:
    _clients.discard(q)


def _deliver(message: dict[str, Any]) -> None:
    for q in list(_clients):
        if q.full():  # cliente lento: descarta o mais antigo e pede recarga completa
            q.get_nowait()
            message = {"type": "recarregar"}
        q.put_nowait(message)


def publish(kind: str, **data: Any) -> None:
    """Pode ser chamada de qualquer thread."""
    if _loop is not None and not _loop.is_closed():
        _loop.call_soon_threadsafe(_deliver, {"type": kind, **data})
