"""Interpretação de comandos e resultados.

Um código de saída diferente de zero não é tratado como falha de conhecimento:
cada caso recebe uma categoria e um grau de confiança, revisáveis pelo usuário.
"""

import difflib
import os
import re
import shlex
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

from .catalog import SUBCOMMAND_TOOLS, TOOL_SKILLS

OUTCOMES: dict[str, str] = {
    "sucesso": "Sucesso",
    "sem_correspondencia": "Resultado esperado sem correspondências",
    "interrompido": "Interrupção voluntária",
    "sintaxe": "Erro de sintaxe",
    "permissao": "Erro de permissão",
    "dependencia": "Dependência ausente",
    "conectividade": "Falha de conectividade",
    "configuracao": "Erro de configuração",
    "ambiente": "Falha do ambiente",
    "nao_encontrado": "Arquivo ou recurso inexistente",
    "ja_existe": "Arquivo ou recurso já existente",
    "experimento": "Experimento intencional",
    "conceitual": "Dificuldade conceitual",
    "indefinido": "Causa não determinada",
}
# Resultados que contam como "erro a corrigir" (exclui o que não é falha do usuário).
CORRECTABLE = {"sintaxe", "permissao", "dependencia", "configuracao", "nao_encontrado", "ja_existe", "conceitual", "indefinido"}
NEUTRAL = {"sucesso", "sem_correspondencia", "interrompido", "experimento"}

_WRAPPERS = {"sudo", "doas", "time", "nohup", "env", "command", "builtin", "exec", "nice", "noglob", "stdbuf", "watch", "xargs", "proxychains", "proxychains4", "timeout"}
_WRAPPER_VALUE_FLAGS = {"-u", "-g", "-n", "-I", "-P", "-L", "-s", "-k", "-d"}
_KEYWORDS = {"if", "then", "else", "elif", "fi", "for", "while", "until", "do", "done", "case", "esac", "in", "{", "}", "(", ")", "[[", "]]", "!", "function", "select"}
_OPERATORS = {"|", "|&", "||", "&&", ";", "&", ";;", "\n"}


@dataclass
class Segment:
    tool: str
    shape: str
    op: str  # operador que antecede o segmento
    args: list[str] = field(default_factory=list)
    root: bool = False  # executado com sudo ou doas

    @property
    def skills(self) -> list[str]:
        return TOOL_SKILLS.get(self.tool, ([], 0.0))[0]

    @property
    def weight(self) -> float:
        return TOOL_SKILLS.get(self.tool, ([], 0.0))[1]


def _tokens(command: str) -> list[str]:
    command = re.sub(r"\\\n", " ", command)
    lex = shlex.shlex(command.replace("\n", " ; "), posix=True, punctuation_chars="|&;()<>")
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        return list(lex)
    except ValueError:
        return command.split()


def _segment(words: list[str], op: str) -> Segment | None:
    if words and words[0] in ("for", "select", "case", "function"):
        return None
    i, root = 0, False
    while i < len(words):
        w = words[i]
        if w in _KEYWORDS or re.match(r"^[A-Za-z_]\w*\+?=", w):
            i += 1
        elif os.path.basename(w) in _WRAPPERS and i + 1 < len(words):
            tool = os.path.basename(w)
            root = root or tool in ("sudo", "doas")
            i += 1
            while i < len(words) and words[i].startswith("-"):
                i += 2 if words[i] in _WRAPPER_VALUE_FLAGS else 1
            if tool == "timeout" and i < len(words) and re.match(r"^[\d.]+[smhd]?$", words[i]):
                i += 1
        else:
            break
    if i >= len(words):
        return None
    tool = os.path.basename(words[i])
    if not re.match(r"^[\w.+\[\]:-]{1,80}$", tool):
        return None
    if re.match(r"^python3\.\d+$", tool):
        tool = "python3"
    args = words[i + 1:]
    parts = [tool]
    if tool in SUBCOMMAND_TOOLS:
        sub = next((a for a in args if not a.startswith("-") and re.match(r"^[a-z][\w-]{0,30}$", a)), None)
        if sub:
            parts.append(sub)
    flags = sorted({re.split(r"[=:]", a)[0][:30] for a in args if re.match(r"^[-+][\w-]", a) and not re.match(r"^-\d+$", a)})
    return Segment(tool, " ".join(parts + flags)[:300], op, args, root)


@lru_cache(maxsize=512)
def parse(command: str) -> tuple[Segment, ...]:
    out: list[Segment] = []
    words: list[str] = []
    op, skip = "", False
    for tok in [*_tokens(command), ";"]:
        if tok in _OPERATORS or (tok and set(tok) <= set("|&;")):
            if (seg := _segment(words, op)) is not None:
                out.append(seg)
            words, op, skip = [], tok, False
        elif tok and set(tok) <= set("<>&"):
            skip = True  # o próximo termo é o alvo do redirecionamento
        elif skip:
            skip = False
        elif tok and set(tok) <= set("()"):
            continue
        else:
            words.append(tok)
    return tuple(out)


def responsible(segments: tuple[Segment, ...], exit_code: int, pipestatus: list[int]) -> Segment | None:
    """Segmento que explica o resultado: o que falhou ou, no sucesso, o mais relevante."""
    if not segments:
        return None
    if exit_code == 0:
        return max(segments, key=lambda s: s.weight)
    if len(pipestatus) > 1 and len(pipestatus) <= len(segments):
        tail = segments[-len(pipestatus):]
        for seg, code in zip(reversed(tail), reversed(pipestatus), strict=True):
            if code:
                return seg
    return segments[-1]


def confirmed(segments: tuple[Segment, ...], exit_code: int, pipestatus: list[int]) -> list[Segment]:
    """Segmentos cujo sucesso é conhecido com certeza."""
    if not segments:
        return []
    if len(pipestatus) > 1 and len(pipestatus) <= len(segments):
        tail = segments[-len(pipestatus):]
        good = [s for s, c in zip(tail, pipestatus, strict=True) if c == 0]
        head = segments[: -len(pipestatus)]
        if exit_code == 0 and tail[0].op == "&&" and all(s.op in ("", "&&") for s in head):
            good += head
        return good
    if exit_code != 0:
        return []
    if all(s.op in ("", "&&") for s in segments):
        return list(segments)
    # após ';' ou '||' só o último resultado é conhecido
    return [segments[-1]] if segments[-1].op != "||" else []


_NO_MATCH = {"grep": 1, "egrep": 1, "fgrep": 1, "rg": 1, "diff": 1, "cmp": 1, "test": 1, "[": 1, "pgrep": 1, "pkill": 1, "pidof": 1, "which": 1, "false": 1}
_SYNTAX_EXIT = {"grep", "egrep", "rg", "sort", "sed", "awk", "curl", "tar", "find", "diff", "python3", "python", "bash", "zsh", "ip", "jq", "tcpdump", "ps"}
_CURL = {6: "conectividade", 7: "conectividade", 28: "conectividade", 35: "conectividade", 52: "conectividade", 56: "conectividade", 2: "sintaxe", 3: "sintaxe", 22: "nao_encontrado", 23: "ambiente", 60: "configuracao", 67: "permissao"}

_OUTPUT_RULES: list[tuple[str, str]] = [
    (r"permission denied|operation not permitted|permissão negada|operação não permitida|requires root|must be root|you don't have permission|access denied|acesso negado|insufficient permissions|are you root", "permissao"),
    (r"command not found|comando não encontrado|modulenotfounderror|no module named|cannot open shared object|unable to locate package|não é possível encontrar o pacote|externally-managed-environment", "dependencia"),
    (r"could not resolve|temporary failure in name resolution|connection refused|conexão recusada|network is unreachable|no route to host|connection timed out|connection reset|name or service not known", "conectividade"),
    (r"no space left|cannot allocate memory|out of memory|read-only file system|too many open files|input/output error", "ambiente"),
    (r"syntaxerror|syntax error|parse error|unexpected token|unrecognized option|invalid option|unknown option|opção inválida|opção não reconhecida|usage:|uso:|unterminated|missing operand|falta operando|illegal option|indentationerror", "sintaxe"),
    (r"file exists|already exists|arquivo existe|já existe", "ja_existe"),
    (r"no such file or directory|arquivo ou diretório inexistente|cannot access|não foi possível acessar|not found|filenotfounderror|does not exist", "nao_encontrado"),
    (r"invalid configuration|bad configuration|configuration error|config.*(?:error|invalid)|unprotected private key|certificate verify failed|self.signed certificate", "configuracao"),
]


def match_output(output: str) -> tuple[str, str] | None:
    """(categoria, linha original) da primeira mensagem reconhecida."""
    for line in reversed([ln.strip() for ln in output.splitlines() if ln.strip()][-40:]):
        for pattern, category in _OUTPUT_RULES:
            if re.search(pattern, line, re.I):
                return category, line[:400]
    return None


_MODE = re.compile(r"[0-7]{1,5}|[ugoa]*([-+=]([rwxXst]*|[ugo]))+(,[ugoa]*([-+=]([rwxXst]*|[ugo]))+)*")
_READERS = {"cat", "head", "tail", "less", "wc", "sort", "ls", "cd", "cp", "mv", "rm", "grep", "stat", "file", "chmod", "chown"}
_APT_ROOT = {"install", "remove", "purge", "update", "upgrade", "full-upgrade", "autoremove"}


def _inspect(seg: Segment, exit_code: int, cwd: str | None) -> tuple[str, float] | None:
    """Confere só a existência e as permissões dos caminhos citados; nunca lê o conteúdo."""
    names = [a for a in seg.args if not a.startswith("-")]
    if seg.tool == "chmod" and names and exit_code == 1 and not any(a.startswith(("--reference", "-")) for a in seg.args) and not _MODE.fullmatch(names[0]):
        return "sintaxe", 0.9
    if seg.tool in ("apt", "apt-get") and exit_code == 100 and not seg.root and _APT_ROOT & set(names):
        return "permissao", 0.7
    if not cwd or seg.root:
        return None
    here = Path(cwd)
    if seg.tool == "git" and exit_code == 128 and "-C" not in seg.args and not {"init", "clone"} & set(names[:1]):
        return None if any((p / ".git").exists() for p in (here, *here.parents)) else ("nao_encontrado", 0.85)
    if exit_code not in (1, 2) or seg.tool not in _READERS | {"mkdir", "touch"}:
        return None
    targets = names[1:] if seg.tool in ("grep", "chmod", "chown") else names
    if seg.tool in ("cp", "mv") and len(targets) > 1:
        targets = targets[:-1]
    for name in targets:
        if re.search(r"[*?\[\]{}$`]", name):
            continue
        path = here / Path(name).expanduser() if name.startswith("~") else here / name
        try:
            exists = os.path.lexists(path) or bool(path.stat())
        except FileNotFoundError:
            exists = False
        except (OSError, ValueError, RuntimeError):
            return "permissao", 0.7
        if seg.tool in ("mkdir", "touch"):
            if exists:
                if seg.tool == "mkdir":
                    return "ja_existe", 0.85
                continue
            if not path.parent.exists():
                return "nao_encontrado", 0.8
            if not os.access(path.parent, os.W_OK):
                return "permissao", 0.8
        elif not exists:
            return "nao_encontrado", 0.8
        elif seg.tool in ("chmod", "chown"):
            if path.stat().st_uid != os.getuid():
                return "permissao", 0.8
        elif not os.access(path.parent if seg.tool == "rm" else path, os.W_OK if seg.tool == "rm" else os.R_OK):
            return "permissao", 0.8
    return None


def classify(seg: Segment | None, exit_code: int, output: str | None = None, context: str = "estudo", cwd: str | None = None) -> tuple[str, float]:
    """Categoria do resultado e confiança (0 a 1)."""
    if exit_code == 0:
        return "sucesso", 0.95
    if exit_code in (130, 143, 146, 148, 147):
        return "interrompido", 0.95
    tool = seg.tool if seg else ""
    if exit_code == 141:  # SIGPIPE, comum em '| head'
        return "sucesso", 0.8
    if _NO_MATCH.get(tool) == exit_code and not (output and match_output(output)):
        return "sem_correspondencia", 0.9
    if context == "experimento":
        return "experimento", 0.9
    if output and (found := match_output(output)):
        return found[0], 0.85
    if exit_code == 127:
        return ("sintaxe", 0.75) if suggest_command(tool) else ("dependencia", 0.8)
    if exit_code == 126:
        return "permissao", 0.8
    if exit_code in (137, 139, 134, 135):
        return "ambiente", 0.6
    if tool == "curl" and exit_code in _CURL:
        return _CURL[exit_code], 0.9
    if tool == "wget" and exit_code == 4:
        return "conectividade", 0.85
    if tool == "ping" and exit_code in (1, 2):
        return "conectividade", 0.75
    if tool in ("ssh", "scp", "sftp") and exit_code == 255:
        return "conectividade", 0.6
    if tool == "systemctl" and exit_code == 3:
        return "sem_correspondencia", 0.85
    if tool == "systemctl" and exit_code == 5:
        return "nao_encontrado", 0.85
    if tool == "dig" and exit_code == 9:
        return "conectividade", 0.85
    if seg and (found := _inspect(seg, exit_code, cwd)):
        return found
    if tool in _SYNTAX_EXIT and exit_code == 2:
        return "sintaxe", 0.5
    if tool in ("rm", "chmod", "chown", "mkdir", "touch", "cp", "mv", "cat", "cd") and exit_code == 1:
        return "nao_encontrado" if tool in ("cat", "cd", "cp", "mv", "rm") else "permissao", 0.4
    return "indefinido", 0.2


@lru_cache(maxsize=1)
def _path_commands() -> tuple[str, ...]:
    names: set[str] = set()
    for d in os.environ.get("PATH", "/usr/bin:/bin").split(":"):
        try:
            names.update(os.listdir(d))
        except OSError:
            continue
    return tuple(sorted(names))


@lru_cache(maxsize=256)
def suggest_command(name: str) -> str | None:
    """Comando instalado muito parecido com o digitado (provável erro de digitação)."""
    if name == "cd..":
        return "cd .."
    if len(name) < 3:  # curto demais para semelhança: só letras trocadas, como 'sl'
        return next((c for c in _path_commands() if c in TOOL_SKILLS and c != name and sorted(c) == sorted(name)), None)
    pool = [c for c in _path_commands() if abs(len(c) - len(name)) <= 1 and (c[0] == name[0] or sorted(c) == sorted(name))]
    known = [c for c in pool if c in TOOL_SKILLS]
    for candidates in (known, pool):
        if hit := difflib.get_close_matches(name, candidates, 1, 0.74):
            return hit[0]
    return None
