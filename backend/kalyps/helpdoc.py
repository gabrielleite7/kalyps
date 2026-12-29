"""KALYPS Help: documentação instalada primeiro, sem inventar parâmetros."""

import os
import re
import shutil
import subprocess
from functools import lru_cache
from typing import Any

from .catalog import CONCEPTS, HELP, TOOL_SKILLS

_NAME = re.compile(r"^[A-Za-z0-9][\w.+-]{0,60}$")


def _run(args: list[str], timeout: float = 6, **env: str) -> str:
    try:
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout, env={**os.environ, **env}, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return r.stdout if r.returncode == 0 else ""


_LOCALES = {"pt": {"LC_ALL": "pt_BR.UTF-8", "LANGUAGE": "pt_BR:pt"}, "en": {"LC_ALL": "C.UTF-8", "LANGUAGE": "C"}}


@lru_cache(maxsize=64)
def _man(tool: str, lang: str) -> str:
    """Man page no idioma pedido; vazio se só existir em outro idioma."""
    if not _NAME.match(tool) or not shutil.which("man"):
        return ""
    path = _run(["man", "-w", tool], **_LOCALES[lang]).strip().split("\n")[0]
    if not path or (lang == "pt") != ("/pt" in path):
        return ""
    text = _run(["man", "-P", "cat", "--", tool], **_LOCALES[lang], MANWIDTH="110", MAN_KEEP_FORMATTING="", GROFF_NO_SGR="1")
    return re.sub(r"\x1b\[[\d;]*m", "", re.sub(r".\x08", "", text))


def man_text(tool: str) -> tuple[str, str]:
    """(texto, idioma) para resumo e sintaxe; prefere português."""
    if text := _man(tool, "pt"):
        return text, "pt"
    text = _man(tool, "en")
    return text, "en" if text else ""


@lru_cache(maxsize=64)
def man_flags(tool: str) -> tuple[tuple[str, str, str], ...]:
    """(parâmetro, texto, idioma). A versão original define o que existe, pois traduções
    instaladas podem ser antigas; a versão em português só fornece o texto quando disponível."""
    original, translated = _parse_flags(_man(tool, "en")), _parse_flags(_man(tool, "pt"))
    if not original:
        return tuple((f, t, "pt") for f, t in translated.items())
    return tuple((f, translated.get(f, t), "pt" if f in translated else "en") for f, t in original.items())


def _parse_flags(text: str) -> dict[str, str]:
    lines = text.split("\n")
    found: dict[str, str] = {}
    for i, line in enumerate(lines):
        m = re.match(r"^( {2,12})(--?[A-Za-z0-9?][\w-]*.*)$", line)
        if not m:
            continue
        head = re.split(r"\s{2,}", m[2], maxsplit=1)
        spec = re.sub(r"\s+", " ", head[0])
        desc = [head[1]] if len(head) > 1 else []
        for nxt in lines[i + 1:i + 8]:
            indent = len(nxt) - len(nxt.lstrip())
            if not nxt.strip() or indent <= len(m[1]):
                if desc:
                    break
                if nxt.strip():
                    break
                continue
            desc.append(nxt.strip())
        body = re.sub(r"\s+", " ", " ".join(desc)).replace("‐ ", "")
        for flag in re.findall(r"(?:^|[\s,|/\[])(--?[A-Za-z0-9?][\w-]*)", " " + spec):
            if flag not in found and body:
                found[flag] = body[:260]
    return found


def _version(tool: str) -> str | None:
    """Versão pelo dpkg; não executa a ferramenta."""
    path = shutil.which(tool)
    if not path:
        return None
    for candidate in {path, os.path.realpath(path), path.replace("/usr/bin", "/bin")}:
        owner = _run(["dpkg-query", "-S", candidate]).split(":")[0].strip()
        if owner:
            return f"{owner} {_run(['dpkg-query', '-W', '-f=${Version}', owner])}".strip()
    return "instalada fora do dpkg"


def lookup(tool: str) -> dict[str, Any]:
    tool = tool.strip()
    if not _NAME.match(tool):
        raise ValueError("Nome de ferramenta inválido.")
    curated = HELP.get(tool)
    text, lang = man_text(tool)
    installed = shutil.which(tool)
    if not (curated or text or installed or tool in TOOL_SKILLS):
        raise LookupError(f"Não encontrei documentação local para '{tool}'.")
    flags_pt = curated.flags if curated else {}
    documented = man_flags(tool)
    flags = [{"flag": f, "text": t, "lang": "pt", "source": "base local"} for f, t in flags_pt.items()]
    flags += [{"flag": f, "text": t, "lang": g, "source": "man page"} for f, t, g in documented if f not in flags_pt]
    summary = ""
    if m := re.search(r"^(?:NAME|NOME)\n(.+?)(?:\n\n|\n[A-Z])", text, re.S | re.M):
        summary = re.sub(r"\s+", " ", m[1]).strip()
    syntax = curated.syntax if curated else ""
    if not syntax and (m := re.search(r"^(?:SYNOPSIS|SINOPSE)\n(.+?)\n\n", text, re.S | re.M)):
        syntax = re.sub(r"\n\s+", "\n", m[1]).strip()[:600]
    refs = [f"man {tool}"] if text else []
    if os.path.isdir(f"/usr/share/doc/{tool}"):
        refs.append(f"/usr/share/doc/{tool}")
    return {
        "tool": tool, "installed": bool(installed), "version": _version(tool), "what": curated.what if curated else summary,
        "what_lang": "pt" if curated else lang, "when": curated.when if curated else None, "syntax": syntax, "flags": flags,
        "examples": [{"command": c, "text": t} for c, t in curated.examples] if curated else [],
        "errors": [{"error": e, "text": t} for e, t in curated.errors] if curated else [],
        "concepts": [{"id": c, "title": CONCEPTS[c][0], "text": CONCEPTS[c][3]} for c in (curated.concepts if curated else [])],
        "skills": TOOL_SKILLS.get(tool, ([], 0))[0], "references": refs, "sources": [n for n, ok in (("man page", text), ("base local", curated)) if ok],
    }
