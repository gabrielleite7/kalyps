"""Error Intelligence: explica um resultado registrado. Nunca altera o sistema."""

import re
import shutil
import time
from dataclasses import asdict, dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .catalog import CONCEPTS, HELP
from .classify import NEUTRAL, OUTCOMES, match_output, parse, suggest_command
from .db import Event

_TRANSLATIONS: list[tuple[str, str]] = [
    (r"permission denied", "permissão negada"), (r"operation not permitted", "operação não permitida"),
    (r"command not found", "comando não encontrado"), (r"no such file or directory", "arquivo ou diretório inexistente"),
    (r"connection refused", "conexão recusada"), (r"connection timed out", "tempo de conexão esgotado"),
    (r"could not resolve host(?:name)?", "não foi possível resolver o nome do host"),
    (r"temporary failure in name resolution", "falha temporária na resolução de nomes"),
    (r"name or service not known", "nome ou serviço desconhecido"), (r"network is unreachable", "rede inalcançável"),
    (r"no route to host", "sem rota até o host"), (r"no space left on device", "sem espaço no dispositivo"),
    (r"syntax error near unexpected token", "erro de sintaxe perto do símbolo inesperado"), (r"syntax error", "erro de sintaxe"),
    (r"invalid option", "opção inválida"), (r"unrecognized option", "opção não reconhecida"), (r"unknown option", "opção desconhecida"),
    (r"missing operand", "falta operando"), (r"no module named", "nenhum módulo chamado"), (r"is a directory", "é um diretório"),
    (r"not a directory", "não é um diretório"), (r"file exists", "o arquivo já existe"), (r"cannot access", "não foi possível acessar"),
    (r"read-only file system", "sistema de arquivos somente leitura"), (r"requires root privileges", "exige privilégios de root"),
    (r"certificate verify failed", "falha ao verificar o certificado"), (r"unterminated", "não terminado"),
    (r"cannot open", "não foi possível abrir"), (r"failed", "falhou"), (r"not found", "não encontrado"),
]

# categoria -> (causa, explicação, alternativas, conceito)
_GUIDE: dict[str, tuple[str, str, list[str], str]] = {
    "sintaxe": ("parâmetro, aspas ou estrutura do comando fora do formato aceito", "A ferramenta não conseguiu interpretar a linha e, em geral, não chegou a executar nada.",
                ["Confira os parâmetros com 'ajuda {tool}'.", "Verifique aspas, colchetes e espaços."], "quoting"),
    "permissao": ("acesso insuficiente ao arquivo ou à operação", "O kernel comparou seu usuário e grupos com as permissões do recurso e negou o acesso.",
                  ["Veja dono e permissões com 'ls -l' ou 'stat'.", "Veja seus grupos com 'id'.", "Use sudo só se a operação for realmente administrativa."], "permissoes"),
    "dependencia": ("programa, biblioteca ou módulo não instalado, ou fora do PATH", "O shell ou o programa procurou um componente e não o encontrou.",
                    ["Procure o pacote com 'apt search {tool}'.", "Confira o PATH com 'echo $PATH'.", "Em Python, use um ambiente virtual."], "path"),
    "conectividade": ("destino inacessível, porta fechada ou falha de DNS", "A falha ocorreu na comunicação, não necessariamente no comando.",
                      ["Teste a resolução com 'dig'.", "Confira a rota com 'ip route'.", "Confirme se o serviço está escutando com 'ss -tln'."], "tcp-ip"),
    "configuracao": ("configuração inválida ou recusada", "O programa executou, mas encontrou um valor que não aceita.",
                     ["Leia a linha indicada na mensagem.", "Compare com o exemplo da documentação."], "depuracao"),
    "ambiente": ("recurso do sistema esgotado ou processo encerrado", "A causa está no ambiente (memória, disco, limite), não no seu conhecimento da ferramenta.",
                 ["Verifique disco com 'df -h' e memória com 'free -h'.", "Consulte 'journalctl -p err -b'."], "processos"),
    "nao_encontrado": ("caminho ou recurso inexistente", "O nome informado não corresponde a nada no diretório atual ou no destino.",
                       ["Confirme o diretório com 'pwd' e o conteúdo com 'ls'.", "Use TAB para completar caminhos."], "caminhos"),
    "ja_existe": ("já existe algo com esse nome", "O comando não sobrescreve o que já existe, então nada foi alterado.",
                  ["Veja o que existe com 'ls -ld'.", "Escolha outro nome ou use o que já está lá."], "caminhos"),
    "conceitual": ("dificuldade recorrente com o assunto", "Você marcou este resultado como dificuldade de conceito.", ["Revise o conceito indicado e pratique um desafio relacionado."], "depuracao"),
    "indefinido": ("não determinada só pelo código de saída", "O hook do ZSH não vê a saída do comando, então não há evidência suficiente para afirmar a causa.",
                   ["Repita com 'kalyps run -- <comando>' para registrar a mensagem de erro.", "Ou cole a mensagem: 'kalyps why < erro.txt'."], "exit-codes"),
    "sem_correspondencia": ("nenhuma correspondência encontrada", "Não é erro: a ferramenta usa este código para dizer que a busca ou comparação não encontrou o que procurava.",
                            ["Amplie o padrão, por exemplo com 'grep -i'."], "exit-codes"),
    "interrompido": ("comando interrompido por você", "Um sinal (como Ctrl+C) encerrou o processo.", ["Nenhuma correção é necessária."], "processos"),
    "experimento": ("experimento intencional", "A sessão está em modo de experimento; o resultado não afeta sua avaliação.", ["Anote o que você esperava e o que ocorreu."], "depuracao"),
    "sucesso": ("sem erro", "O comando terminou normalmente.", [], "exit-codes"),
}


@dataclass
class Diagnosis:
    event_id: int | None
    command: str | None
    tool: str
    exit_code: int | None
    category: str
    category_label: str
    original: str | None
    translation: str | None
    cause: str
    explanation: str
    fixes: list[str]
    concept: str
    concept_title: str
    occurrences: int
    review: str | None
    confidence: float

    def dict(self) -> dict[str, Any]:
        return asdict(self)


def translate(line: str) -> str | None:
    out = line
    for pattern, repl in _TRANSLATIONS:
        out = re.sub(pattern, repl, out, flags=re.I)
    return out if out != line else None


def _concept(tool: str, category: str) -> str:
    """Errar a sintaxe do chmod pede rever permissões; digitar um nome errado, o PATH."""
    if category == "sintaxe":
        if tool in HELP and HELP[tool].concepts:
            return HELP[tool].concepts[0]
        if suggest_command(tool) and not shutil.which(tool):
            return "path"
    return _GUIDE[category][3]


def _build(tool: str, category: str, confidence: float, output: str | None, **kw: Any) -> Diagnosis:
    cause, explanation, fixes, _ = _GUIDE[category]
    concept = _concept(tool, category)
    found = match_output(output) if output else None
    line = found[1] if found else None
    fixes = [f.format(tool=tool or "<ferramenta>") for f in fixes]
    exit_code = kw.get("exit_code")
    if (exit_code == 127 or kw.get("missing")) and (alt := suggest_command(tool)):
        cause = f"provável erro de digitação: '{tool}' não existe, mas '{alt}' está instalado"
        fixes = [f"Execute '{alt}' no lugar de '{tool}'."]
    if tool == "git" and category == "nao_encontrado" and exit_code == 128:
        cause, fixes = "a pasta atual não faz parte de um repositório Git", ["Entre na pasta do projeto com 'cd'.", "Para começar um repositório novo aqui, use 'git init'."]
    if tool == "chmod" and category == "sintaxe" and not line:
        cause, fixes = "modo de permissão inválido", ["Em números, use só dígitos de 0 a 7, como 'chmod 640 arquivo'.", "Em letras, combine u, g, o com r, w, x, como 'chmod u+x arquivo'."]
    haystack = f"{line or ''} código {exit_code} "
    for key, text in HELP[tool].errors if tool in HELP else []:
        if key.lower() in haystack.lower() or haystack.lower().find(key.lower().replace("código de saída", "código") + " ") >= 0:
            explanation = text[0].upper() + text[1:]
            confidence = confidence if category == "indefinido" else max(confidence, 0.9)
            if HELP[tool].concepts and concept not in HELP[tool].concepts:
                concept = HELP[tool].concepts[0]
            break
    n = kw.get("occurrences", 0)
    return Diagnosis(
        event_id=kw.get("event_id"), command=kw.get("command"), tool=tool, exit_code=exit_code, category=category,
        category_label=OUTCOMES[category], original=line, translation=translate(line) if line else None, cause=cause,
        explanation=explanation, fixes=fixes, concept=concept, concept_title=CONCEPTS[concept][0], occurrences=n,
        review=f"Este tipo de erro já ocorreu {n} vezes; revise '{CONCEPTS[concept][0]}' com 'kalyps revisar'." if n >= 3 and category not in NEUTRAL else None,
        confidence=round(confidence, 2),
    )


def diagnose_event(s: Session, ev: Event) -> Diagnosis:
    n = s.scalar(select(func.count()).select_from(Event).where(Event.tool == ev.tool, Event.outcome == ev.outcome, Event.id < ev.id)) or 0
    return _build(ev.tool, ev.outcome, ev.confidence, ev.output, event_id=ev.id, command=ev.command, exit_code=ev.exit_code, occurrences=n)


def diagnose_text(text: str) -> Diagnosis:
    found = match_output(text)
    first = text.split(":", 1)[0].strip()
    # zsh escreve "command not found: x"; bash, "x: command not found"
    if m := re.search(r"(?:command not found|comando não encontrado): ([\w.+-]+)", text, re.I) or re.search(r"([\w.+-]+): (?:command not found|comando não encontrado)", text, re.I):
        return _build(m[1], "dependencia", 0.8, text, missing=True)
    segs = parse(first)
    return _build(segs[0].tool if segs else "", found[0] if found else "indefinido", 0.8 if found else 0.2, text)


def recurring(s: Session, days: int = 30, limit: int = 20) -> list[dict[str, Any]]:
    rows = s.execute(
        select(Event.tool, Event.outcome, func.count().label("n"), func.max(Event.ts), func.max(Event.id), func.sum(Event.resolved_by.is_not(None)))
        .where(Event.outcome.not_in(NEUTRAL), Event.ts > time.time() - days * 86400)
        .group_by(Event.tool, Event.outcome).order_by(func.count().desc()).limit(limit)).all()
    return [{"tool": t, "category": o, "category_label": OUTCOMES[o], "count": n, "last": ts, "event_id": eid, "resolved": int(r or 0),
             "concept": _concept(t, o), "concept_title": CONCEPTS[_concept(t, o)][0]} for t, o, n, ts, eid, r in rows]
