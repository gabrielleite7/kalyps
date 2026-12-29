"""Peças comuns dos desafios: definição, leitura segura do laboratório e execução isolada."""

import os
import random
import subprocess
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

Expected = dict[str, Any]
Check = tuple[bool, str]


@dataclass(frozen=True)
class Challenge:
    title: str
    category: str
    level: int
    skills: tuple[str, ...]
    goal: str
    done: str
    hints: tuple[str, ...]
    explain: str
    setup: Callable[[Path, random.Random], Expected]
    check: Callable[[Path, Expected], Check]
    requires: str = "Terminal básico"


def lab_file(d: Path, name: str) -> str:
    """Lê um arquivo do laboratório sem sair dele: links simbólicos e arquivos grandes são ignorados."""
    f = d / name
    if not f.is_file() or f.stat().st_size > 10_000 or f.resolve() != d.resolve() / name:
        return ""
    return f.read_text(errors="replace")


def _answer(d: Path) -> str:
    return lab_file(d, "resposta.txt").strip()


def check_answer(d: Path, exp: Expected) -> Check:
    got = _answer(d)
    if not got:
        return False, "Grave sua resposta em resposta.txt."
    return (True, "Resposta correta.") if got.lower() == str(exp["answer"]).lower() else (False, "A resposta ainda não está correta.")


def check_lines(d: Path, exp: Expected) -> Check:
    got = {ln.strip() for ln in _answer(d).splitlines() if ln.strip()}
    want = set(exp["lines"])
    if not got:
        return False, "Grave um item por linha em resposta.txt."
    return (True, "Lista correta.") if got == want else (False, f"{len(got & want)} de {len(want)} itens corretos e {len(got - want)} a mais.")


def sandbox(lab: Path, argv: list[str], interactive: bool = False) -> list[str]:
    ro: list[str] = []
    for p in ("/bin", "/sbin", "/lib", "/lib64"):
        if os.path.islink(p):
            ro += ["--symlink", os.readlink(p), p]
        elif os.path.isdir(p):
            ro += ["--ro-bind", p, p]
    for p in ("/etc/alternatives", "/etc/ld.so.cache", "/etc/passwd", "/etc/group", "/etc/zsh", "/etc/bash.bashrc", "/etc/terminfo"):
        ro += ["--ro-bind-try", p, p]
    return [
        "bwrap", "--unshare-all", "--die-with-parent", *([] if interactive else ["--new-session"]), "--ro-bind", "/usr", "/usr", *ro,
        "--proc", "/proc", "--dev", "/dev", "--tmpfs", "/tmp", "--dir", "/home/aluno", "--bind", str(lab), "/home/aluno/lab", "--chdir", "/home/aluno/lab",
        "--clearenv", "--setenv", "HOME", "/home/aluno", "--setenv", "PATH", "/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin", "--setenv", "LANG", "C.UTF-8",
        "--setenv", "TERM", os.environ.get("TERM", "xterm-256color"), "--setenv", "PS1", "[kalyps-lab] \\w $ ", *argv]


def run_student(d: Path, argv: list[str], stdin: str) -> tuple[str, str]:
    try:
        r = subprocess.run(sandbox(d, argv), input=stdin, capture_output=True, text=True, errors="replace", timeout=8)
    except subprocess.TimeoutExpired:
        return "", "Seu programa passou de 8 segundos."
    except OSError as exc:
        return "", f"O isolamento (bubblewrap) não iniciou: {exc}"
    return r.stdout, (r.stderr.strip().splitlines() or [""])[-1][:300] if r.returncode else ""
