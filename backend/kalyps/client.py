"""Cliente HTTP mínimo da CLI (só biblioteca padrão, para iniciar rápido)."""

import json
import urllib.error
import urllib.request
from typing import Any

from . import paths


class ApiError(Exception):
    pass


class Offline(ApiError):
    pass


_opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # loopback nunca passa por proxy


def call(method: str, path: str, body: Any = None, timeout: float = 90) -> Any:
    try:
        token = (paths.data() / "token").read_text().strip()
    except FileNotFoundError:
        raise Offline("O serviço do KALYPS ainda não foi iniciado.") from None
    req = urllib.request.Request(f"http://127.0.0.1:{paths.port()}/api{path}", method=method, data=None if body is None else json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    try:
        with _opener.open(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as exc:
        try:
            detail = json.loads(exc.read()).get("detail")
        except ValueError:
            detail = None
        raise ApiError(detail if isinstance(detail, str) else f"Erro {exc.code} no serviço local.") from None
    except (urllib.error.URLError, OSError):
        raise Offline("O serviço do KALYPS não está em execução. Use 'kalyps start'.") from None
