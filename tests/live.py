"""Auxiliares: serviço real em processo separado e ZSH interativo em pseudo-terminal."""

import os
import pty
import re
import select
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
HOOK = ROOT / "shell/zsh/kalyps.zsh"


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class Service:
    def __init__(self, base: Path):
        self.base = base
        (base / "home").mkdir(parents=True, exist_ok=True)
        binary = base / "bin"
        binary.mkdir(exist_ok=True)
        cli = binary / "kalyps"
        cli.write_text(f'#!/bin/sh\nexec env PYTHONPATH="{ROOT}/backend" {sys.executable} -m kalyps "$@"\n')
        cli.chmod(0o755)
        self.env = {**{k: v for k, v in os.environ.items() if not k.startswith(("KALYPS", "TIA"))}, "HOME": str(base / "home"), "ZDOTDIR": str(base / "home"), "KALYPS_DATA": str(base / "data"),
                    "KALYPS_RUNTIME": str(base / "run"), "KALYPS_DOCS": str(base / "docs"), "KALYPS_PORT": str(free_port()), "PATH": f"{binary}:{os.environ['PATH']}", "TERM": "xterm-256color",
                    "LANG": "C.UTF-8", "PYTHONPATH": str(ROOT / "backend"), "PYTHON_KEYRING_BACKEND": "keyring.backends.null.Keyring", "NO_COLOR": "1"}
        self.proc: subprocess.Popen | None = None

    def start(self) -> None:
        self.proc = subprocess.Popen([sys.executable, "-m", "kalyps", "serve"], env=self.env, stdout=open(self.base / "log", "ab"), stderr=subprocess.STDOUT)
        for _ in range(100):
            if self.cli("status").returncode == 0:
                return
            time.sleep(0.1)
        raise RuntimeError((self.base / "log").read_text())

    def stop(self, sig: int = signal.SIGTERM) -> None:
        if self.proc:
            self.proc.send_signal(sig)
            self.proc.wait(10)
            self.proc = None

    def cli(self, *args: str, **kw) -> subprocess.CompletedProcess:
        return subprocess.run([str(self.base / "bin/kalyps"), *args], env=self.env, capture_output=True, text=True, timeout=60, stdin=kw.pop("stdin", subprocess.DEVNULL), **kw)

    def api(self, method: str, path: str, body=None):
        from kalyps import client

        old = {k: os.environ.get(k) for k in ("KALYPS_DATA", "KALYPS_PORT")}
        os.environ.update({k: self.env[k] for k in old})
        try:
            return client.call(method, path, body)
        finally:
            for k, v in old.items():
                os.environ.pop(k, None) if v is None else os.environ.__setitem__(k, v)

    def events(self, n: int, wait: float = 6) -> list[dict]:
        """Espera até haver n eventos; devolve do mais antigo ao mais novo."""
        end = time.time() + wait
        while True:
            items = self.api("GET", "/events?limit=500")["items"]
            if len(items) >= n or time.time() > end:
                return items[::-1]
            time.sleep(0.05)


class Zsh:
    PROMPT = "PRONTO>"

    def __init__(self, svc: Service, rc: str = "", cwd: str | None = None):
        home = Path(svc.env["HOME"])
        (home / ".zshrc").write_text(f"PS1='{self.PROMPT}'\nunsetopt zle_bracketed_paste 2>/dev/null\n{rc}\n. {HOOK}\n")
        self.pid, self.fd = pty.fork()
        if self.pid == 0:
            os.chdir(cwd or home)
            os.execvpe("zsh", ["zsh", "-i"], svc.env)
        self.out = ""
        self.wait(self.PROMPT)

    def wait(self, marker: str, timeout: float = 10) -> str:
        buf, end = "", time.time() + timeout
        while time.time() < end:
            if select.select([self.fd], [], [], 0.05)[0]:
                try:
                    buf += os.read(self.fd, 65536).decode("utf-8", "replace")
                except OSError:
                    break
                if marker in re.sub(r"\x1b\[[0-9;?]*[A-Za-z]", "", buf):
                    self.out += buf
                    return buf
        self.out += buf
        raise TimeoutError(f"não vi {marker!r} em {buf!r}")

    def raw(self, text: str) -> None:
        os.write(self.fd, text.encode())

    def run(self, line: str) -> str:
        self.raw(line + "\r")
        return self.wait(self.PROMPT)

    def close(self) -> None:
        try:
            os.kill(self.pid, signal.SIGHUP)
            os.waitpid(self.pid, 0)
        except (ProcessLookupError, ChildProcessError):
            pass
        os.close(self.fd)
