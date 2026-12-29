"""Configuração por usuário: serviço systemd, bloco no ~/.zshrc e remoção reversível."""

import os
import re
import shutil
import signal
import subprocess
import sys
import time
from pathlib import Path

from . import paths

BEGIN, END = "# >>> kalyps >>>", "# <<< kalyps <<<"
UNIT = "kalyps-observer.service"
_BLOCK = re.compile(rf"\n*{re.escape(BEGIN)}\n.*?{re.escape(END)}\n?", re.S)


def hook_file() -> Path:
    here = Path(__file__).resolve()
    for c in (Path("/usr/share/kalyps/kalyps.zsh"), here.parents[1] / "share/kalyps.zsh", here.parents[2] / "shell/zsh/kalyps.zsh"):
        if c.is_file() and (str(here).startswith("/usr/") or not str(c).startswith("/usr/")):
            return c
    raise FileNotFoundError("kalyps.zsh não encontrado na instalação")


def zshrc() -> Path:
    return Path(os.environ.get("ZDOTDIR") or paths.home()) / ".zshrc"


def _backup(rc: Path) -> Path:
    folder = paths.data() / "backups"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    dest = folder / f"zshrc-{time.strftime('%Y%m%d-%H%M%S')}"
    shutil.copy2(rc, dest)
    return dest


def _write_rc(rc: Path, text: str) -> None:
    target = rc.resolve()  # preserva link simbólico de dotfiles
    tmp = target.with_name(target.name + ".kalyps-tmp")
    tmp.write_text(text, encoding="utf-8", errors="surrogateescape")
    if target.exists():
        shutil.copymode(target, tmp)
    os.replace(tmp, target)


def enable_zsh() -> str:
    rc, hook = zshrc(), hook_file()
    old = rc.read_text(encoding="utf-8", errors="surrogateescape") if rc.exists() else ""
    saved = _backup(rc) if rc.exists() else None
    line = f'[ -r "{hook}" ] && . "{hook}"'
    base = _BLOCK.sub("\n", old).rstrip("\n")
    _write_rc(rc, (base + "\n\n" if base else "") + f"{BEGIN}\n{line}\n{END}\n")
    return f"Bloco adicionado a {rc}" + (f"; cópia anterior em {saved}" if saved else "")


def disable_zsh() -> str:
    rc = zshrc()
    if not rc.exists():
        return "Não há ~/.zshrc."
    old = rc.read_text(encoding="utf-8", errors="surrogateescape")
    if BEGIN not in old:
        return "O ~/.zshrc não contém o bloco do KALYPS."
    saved = _backup(rc)
    _write_rc(rc, _BLOCK.sub("\n", old).rstrip("\n") + "\n")
    return f"Bloco removido de {rc}; cópia anterior em {saved}"


def systemctl(*args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(["systemctl", "--user", *args], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return subprocess.CompletedProcess(args, 1, "", str(exc))


def has_unit() -> bool:
    return systemctl("cat", UNIT).returncode == 0


def start_service() -> str:
    from .client import ApiError, call

    def up() -> bool:
        try:
            call("GET", "/status", timeout=2)
            return True
        except ApiError:
            return False

    if up():
        return "O serviço já está em execução."
    if has_unit() and not os.environ.get("KALYPS_DATA"):
        r = systemctl("start", UNIT)
        if r.returncode:
            raise RuntimeError(f"systemd: {r.stderr.strip()}")
    else:
        with open(paths.data() / "kalyps.log", "ab") as out:
            subprocess.Popen([sys.executable, "-m", "kalyps", "serve"], stdout=out, stderr=out, stdin=subprocess.DEVNULL, start_new_session=True,
                             env={**os.environ, "PYTHONPATH": str(Path(__file__).resolve().parents[1])}, cwd="/")
    for _ in range(75):
        if up():
            return "Serviço iniciado."
        time.sleep(0.2)
    raise RuntimeError("O serviço não respondeu em 15 segundos. Veja: journalctl --user -u kalyps-observer")


def stop_service() -> str:
    if has_unit() and not os.environ.get("KALYPS_DATA"):
        r = systemctl("stop", UNIT)
        return "Serviço encerrado." if r.returncode == 0 else f"systemd: {r.stderr.strip()}"
    file = paths.runtime() / "pid"
    try:
        pid = int(file.read_text())
        args = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
        if b"serve" not in args or not any(b"kalyps" in a for a in args):
            raise ProcessLookupError
        os.kill(pid, signal.SIGTERM)
        for _ in range(50):
            if not Path(f"/proc/{pid}").exists():
                break
            time.sleep(0.1)
    except (OSError, ValueError):
        return "O serviço não está em execução."
    file.unlink(missing_ok=True)
    return "Serviço encerrado."


def setup(zsh: bool, service: bool = True) -> list[str]:
    out = []
    if service:
        systemctl("daemon-reload")
        if has_unit():
            r = systemctl("enable", UNIT)
            out.append("Serviço habilitado para iniciar com sua sessão." if r.returncode == 0 else f"Não foi possível habilitar o serviço: {r.stderr.strip()}")
            systemctl("restart", UNIT)
        out.append(start_service())
    if zsh:
        out.append(enable_zsh())
    return out


def uninstall(purge: bool) -> list[str]:
    out = [disable_zsh()]
    if has_unit():
        systemctl("disable", "--now", UNIT)
        out.append("Serviço desativado.")
    else:
        out.append(stop_service())
    (Path(os.environ.get("XDG_CONFIG_HOME") or paths.home() / ".config") / "autostart/KALYPS.desktop").unlink(missing_ok=True)
    share = paths.data()
    manifest = share / "install-manifest"  # só existe na instalação por usuário
    if manifest.exists():
        for line in manifest.read_text().splitlines():
            p = Path(line)
            if p.is_dir() and not p.is_symlink():
                shutil.rmtree(p, ignore_errors=True)
            else:
                p.unlink(missing_ok=True)
        manifest.unlink()
        systemctl("daemon-reload")
        out.append("Arquivos do aplicativo removidos.")
    elif Path("/usr/share/kalyps").exists():
        out.append("Para remover o pacote: sudo apt remove kalyps")
    if purge:
        from .ai import set_key

        for provider in ("nvidia", "local", "custom"):
            try:
                set_key(provider, "")
            except RuntimeError:
                break
        shutil.rmtree(share)
        out.append("Dados locais apagados (inclusive backups).")
    else:
        out.append(f"Seus dados foram preservados em {share}.")
    return out
