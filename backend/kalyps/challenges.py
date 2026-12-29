"""Desafios com ambiente descartável e validação automática.

O laboratório roda em bubblewrap: sem rede, sem acesso à sua pasta pessoal e com o
sistema somente leitura. Só o diretório do desafio é gravável.
"""

import ipaddress
import json
import os
import random
import re
import shutil
import stat
import subprocess
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import paths
from .catalog import SKILLS
from .db import Attempt
from .scoring import add_evidence, refresh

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


def _answer(d: Path) -> str:
    f = d / "resposta.txt"
    if f.is_symlink() or not f.is_file() or f.stat().st_size > 10_000:
        return ""
    return f.read_text(errors="replace").strip()


def _check_answer(d: Path, exp: Expected) -> Check:
    got = _answer(d)
    if not got:
        return False, "Grave sua resposta em resposta.txt."
    return (True, "Resposta correta.") if got.lower() == str(exp["answer"]).lower() else (False, "A resposta ainda não está correta.")


def _check_lines(d: Path, exp: Expected) -> Check:
    got = {ln.strip() for ln in _answer(d).splitlines() if ln.strip()}
    want = set(exp["lines"])
    if not got:
        return False, "Grave um item por linha em resposta.txt."
    return (True, "Lista correta.") if got == want else (False, f"{len(got & want)} de {len(want)} itens corretos e {len(got - want)} a mais.")


def _ip(r: random.Random) -> str:
    return f"203.0.113.{r.randint(2, 250)}"


def _s_perm(d: Path, r: random.Random) -> Expected:
    for name in ("chave.txt", "publico.txt", "backup.sh"):
        (d / name).write_text(f"conteudo de exemplo {r.randint(100, 999)}\n")
        (d / name).chmod(0o777)
    return {}


def _c_perm(d: Path, _: Expected) -> Check:
    want = {"chave.txt": 0o600, "publico.txt": 0o644, "backup.sh": 0o750}
    bad = [n for n, m in want.items() if not (d / n).is_file() or stat.S_IMODE((d / n).lstat().st_mode) != m]
    return (True, "Permissões corretas.") if not bad else (False, f"Ainda incorretos: {', '.join(bad)}.")


def _s_files(d: Path, r: random.Random) -> Expected:
    names = []
    for i in range(24):
        sub = d / "dados" / f"p{i % 6}"
        sub.mkdir(parents=True, exist_ok=True)
        f = sub / f"arq{r.randint(1000, 9999)}_{i}.{r.choice(['log', 'txt', 'tmp'])}"
        big = r.random() < 0.4
        f.write_bytes(b"x" * (r.randint(2100, 5000) if big else r.randint(10, 1500)))
        if big and f.suffix == ".log":
            names.append(f.name)
    f = d / "dados/p0/registro_final.log"
    f.write_bytes(b"x" * 4096)
    return {"lines": [*names, f.name]}


def _s_regex(d: Path, r: random.Random) -> Expected:
    good = [f"INC-{r.randint(2020, 2026)}-{r.randint(0, 9999):04d}" for _ in range(6)]
    noise = [f"INC-{r.randint(10, 99)}-{r.randint(0, 9999):04d}", f"inc-2024-{r.randint(0, 9999):04d}", f"INC-2024-{r.randint(0, 999):03d}", f"XINC-2023-{r.randint(0, 9999):04d}"]
    rows = [f"chamado {x} registrado" for x in good + noise]
    r.shuffle(rows)
    (d / "chamados.txt").write_text("\n".join(rows) + "\n")
    return {"lines": sorted(set(good))}


def _s_logs(d: Path, r: random.Random) -> Expected:
    ips = [f"198.51.100.{n}" for n in r.sample(range(2, 250), 5)]
    counts = [r.randint(40, 60), *[r.randint(3, 25) for _ in range(4)]]
    rows = [f"sshd[{r.randint(900, 9999)}]: Failed password for {r.choice(['root', 'admin', 'aluno'])} from {ip} port {r.randint(1025, 65000)} ssh2" for ip, n in zip(ips, counts, strict=True) for _ in range(n)]
    rows += [f"sshd[{r.randint(900, 9999)}]: Accepted publickey for aluno from 198.51.100.{r.randint(2, 250)} port {r.randint(1025, 65000)} ssh2" for _ in range(70)]
    r.shuffle(rows)
    (d / "auth.log").write_text("\n".join(f"Mar 10 {8 + i // 60:02d}:{i % 60:02d}:00 lab {x}" for i, x in enumerate(rows)) + "\n")
    return {"answer": ips[0]}


def _s_cidr(d: Path, r: random.Random) -> Expected:
    prefix = r.randint(25, 29)
    host = ipaddress.ip_interface(f"10.{r.randint(0, 255)}.{r.randint(0, 255)}.{r.randint(1, 254)}/{prefix}")
    (d / "enunciado.txt").write_text(f"Endereço: {host}\nInforme em resposta.txt, separados por espaço: rede broadcast hosts_utilizaveis\n")
    return {"answer": f"{host.network.network_address} {host.network.broadcast_address} {host.network.num_addresses - 2}"}


def _s_dns(d: Path, r: random.Random) -> Expected:
    mx = _ip(r)
    (d / "zona.txt").write_text(f"""$ORIGIN lab.test.
@     3600 IN NS   ns1
@     3600 IN MX   20 reserva
@     3600 IN MX   10 correio
www   300  IN CNAME web
web   300  IN A    {_ip(r)}
ns1   3600 IN A    {_ip(r)}
correio 300 IN CNAME servidor7
reserva 300 IN A   {_ip(r)}
servidor7 300 IN A {mx}
""")
    return {"answer": mx}


def _s_http(d: Path, r: random.Random) -> Expected:
    missing = r.sample(["HttpOnly", "Secure", "SameSite"], 2)
    attrs = "; ".join(a for a in ("HttpOnly", "Secure", "SameSite=Lax") if a.split("=")[0] not in missing)
    (d / "resposta_http.txt").write_text(f"HTTP/1.1 200 OK\r\nServer: lab\r\nContent-Type: text/html; charset=utf-8\r\nSet-Cookie: sessao=exemplo{r.randint(100, 999)}; Path=/; {attrs}\r\nX-Content-Type-Options: nosniff\r\n\r\n<h1>Laboratório</h1>\n")
    return {"lines": missing}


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


def _run_student(d: Path, argv: list[str], stdin: str) -> tuple[str, str]:
    try:
        r = subprocess.run(sandbox(d, argv), input=stdin, capture_output=True, text=True, errors="replace", timeout=8)
    except subprocess.TimeoutExpired:
        return "", "Seu programa passou de 8 segundos."
    except OSError as exc:
        return "", f"O isolamento (bubblewrap) não iniciou: {exc}"
    return r.stdout, (r.stderr.strip().splitlines() or [""])[-1][:300] if r.returncode else ""


def _s_python(d: Path, _: random.Random) -> Expected:
    (d / "LEIA.txt").write_text("Crie contador.py. Ele lê linhas 'usuario;acao' da entrada padrão, ignora linhas inválidas\n(sem exatamente um ';') e imprime 'usuario total', do maior total para o menor; empates em ordem alfabética.\n")
    return {}


def _c_python(d: Path, _: Expected) -> Check:
    if not (d / "contador.py").is_file():
        return False, "O arquivo contador.py ainda não existe."
    r = random.Random()
    users = [f"u{r.randint(10, 99)}{c}" for c in "abcd"]
    rows = [f"{r.choice(users)};{r.choice(['login', 'sudo'])}" for _ in range(40)] + ["invalida", "a;b;c", ""]
    r.shuffle(rows)
    count: dict[str, int] = {}
    for row in rows:
        if row.count(";") == 1:
            count[row.split(";")[0]] = count.get(row.split(";")[0], 0) + 1
    want = [f"{u} {n}" for u, n in sorted(count.items(), key=lambda x: (-x[1], x[0]))]
    out, err = _run_student(d, ["python3", "contador.py"], "\n".join(rows) + "\n")
    if err:
        return False, f"O programa falhou: {err}"
    return (True, "Saída correta com dados novos.") if out.split("\n")[:-1] == want or out.strip().split("\n") == want else (False, "A saída não corresponde ao esperado para os dados de teste.")


def _s_bash(d: Path, _: random.Random) -> Expected:
    (d / "LEIA.txt").write_text("Crie verifica.sh. Ele recebe um caminho como argumento e imprime:\n  arquivo, diretorio ou inexistente\nSaia com código 0 nos dois primeiros casos e 1 no último. O caminho pode conter espaços.\n")
    return {}


def _c_bash(d: Path, _: Expected) -> Check:
    if not (d / "verifica.sh").is_file():
        return False, "O arquivo verifica.sh ainda não existe."
    script = 'mkdir -p "/tmp/um dir"; : > "/tmp/um arq"; for p in "/tmp/um dir" "/tmp/um arq" "/tmp/nada aqui"; do bash verifica.sh "$p"; echo "=$?"; done'
    out, err = _run_student(d, ["bash", "-c", script], "")
    if out.split() == ["diretorio", "=0", "arquivo", "=0", "inexistente", "=1"]:
        return True, "O script tratou os três casos, inclusive caminhos com espaço."
    return False, f"Resultado diferente do esperado. {err}".strip()


def _s_config(d: Path, r: random.Random) -> Expected:
    (d / "sshd_config").write_text(f"Port {r.choice([22, 2222])}\nPermitRootLogin yes\nPasswordAuthentication yes\nPermitEmptyPasswords yes\nPubkeyAuthentication yes\nX11Forwarding yes\nMaxAuthTries 10\n")
    return {}


def _c_config(d: Path, _: Expected) -> Check:
    f = d / "sshd_config"
    conf: dict[str, str] = {}
    for line in f.read_text(errors="replace").splitlines() if f.is_file() and not f.is_symlink() else []:
        parts = line.split("#")[0].split()
        if len(parts) >= 2:
            conf.setdefault(parts[0].lower(), parts[1].lower())  # o sshd usa a primeira ocorrência
    want = {"permitrootlogin": "no", "passwordauthentication": "no", "permitemptypasswords": "no", "pubkeyauthentication": "yes", "x11forwarding": "no"}
    bad = [k for k, v in want.items() if conf.get(k) != v]
    if not conf.get("maxauthtries", "99").isdigit() or int(conf.get("maxauthtries", "99")) > 4:
        bad.append("maxauthtries")
    return (True, "Configuração endurecida.") if not bad else (False, f"Revise: {', '.join(bad)}.")


def _s_monitor(d: Path, r: random.Random) -> Expected:
    pid = r.randint(3000, 9000)
    rows = [f"root {r.randint(1, 900)} 0.{r.randint(0, 9)} /usr/lib/systemd/systemd-{x}" for x in ("journald", "logind", "udevd")]
    rows += [f"aluno {r.randint(1000, 2900)} {r.randint(1, 9)}.0 /usr/bin/{x}" for x in ("zsh", "firefox", "python3")]
    rows.append(f"www-data {pid} {r.randint(85, 99)}.0 /tmp/.cache-{r.randint(10, 99)}/kworker")
    r.shuffle(rows)
    (d / "processos.txt").write_text("USER PID CPU COMMAND\n" + "\n".join(rows) + "\n")
    return {"answer": str(pid)}


def _s_incident(d: Path, r: random.Random) -> Expected:
    ip, user = _ip(r), r.choice(["backup", "deploy", "suporte"])
    rows = [f"02:1{i}:0{r.randint(0, 9)} sshd Failed password for {user} from {ip}" for i in range(6)]
    rows += [f"02:17:11 sshd Accepted password for {user} from {ip}", f"02:18:40 sudo {user} : COMMAND=/usr/sbin/useradd -m svc_{r.randint(10, 99)}", "02:19:02 useradd new user created"]
    rows += [f"01:{r.randint(10, 59)}:00 sshd Accepted publickey for aluno from 192.0.2.10", "02:30:00 CRON session opened for user root"]
    (d / "linha_do_tempo.log").write_text("\n".join(sorted(rows)) + "\n")
    return {"answer": f"{user} {ip}"}


def _s_review(d: Path, r: random.Random) -> Expected:
    head = ["import sqlite3", "import subprocess", ""] + [f"LIMITE_{i} = {r.randint(1, 99)}" for i in range(r.randint(1, 6))] + [""]
    body = ["def buscar(db: sqlite3.Connection, nome: str):", "    return db.execute('SELECT * FROM usuarios WHERE nome = ?', (nome,)).fetchall()", "", "def buscar_antigo(db: sqlite3.Connection, nome: str):",
            "    return db.execute(f\"SELECT * FROM usuarios WHERE nome = '{nome}'\").fetchall()", "", "def ping(host: str):", "    return subprocess.run(['ping', '-c', '1', host], check=False)", "",
            "def ping_rapido(host: str):", "    return subprocess.run('ping -c 1 ' + host, shell=True, check=False)"]
    code = head + body
    (d / "app.py").write_text("\n".join(code) + "\n")
    return {"lines": [str(i) for i, ln in enumerate(code, 1) if "{nome}" in ln or "shell=True" in ln]}


CHALLENGES: dict[str, Challenge] = {
    "permissoes": Challenge("Cofre de permissões", "Permissões Linux", 1, ("linux",), "Ajuste: chave.txt só o dono lê e escreve; publico.txt o dono escreve e todos leem; backup.sh o dono tudo, o grupo lê e executa, outros nada.", "Os três modos exatos.", ("Some r=4, w=2 e x=1 para cada classe.", "chave.txt precisa de rw para o dono e nada para os demais.", "Os modos são três algarismos: dono, grupo, outros. backup.sh começa com 7 e termina com 0."), "chmod 600 chave.txt, chmod 644 publico.txt e chmod 750 backup.sh aplicam o menor privilégio a cada arquivo.", _s_perm, _c_perm),
    "arquivos": Challenge("Agulha no palheiro", "Manipulação de arquivos", 1, ("linux", "bash"), "Em dados/, liste em resposta.txt o nome (sem caminho) de todo arquivo .log maior que 2000 bytes.", "Lista exata, um nome por linha.", ("find filtra por nome, tipo e tamanho.", "-size usa sufixos: 'c' significa bytes e '+' significa maior que.", "-printf '%f\\n' imprime só o nome."), "find dados -type f -name '*.log' -size +2000c -printf '%f\\n' > resposta.txt", _s_files, _check_lines),
    "regex": Challenge("Chamados válidos", "Expressões regulares", 2, ("bash",), "Em chamados.txt, extraia os identificadores no formato INC-AAAA-NNNN (ano com 4 dígitos, número com 4 dígitos), sem duplicatas.", "Somente os identificadores válidos.", ("grep -o imprime só o trecho que casou.", "Use {4} para exigir quatro dígitos.", "\\b evita casar no meio de outra palavra."), "grep -oE '\\bINC-[0-9]{4}-[0-9]{4}\\b' chamados.txt | sort -u > resposta.txt", _s_regex, _check_lines),
    "logs": Challenge("Quem está insistindo?", "Análise de logs", 2, ("blue", "bash"), "Em auth.log, descubra o IP com mais falhas de senha.", "O IP em resposta.txt.", ("Separe primeiro só as falhas.", "Extraia o campo do IP e conte ocorrências.", "sort | uniq -c | sort -rn ordena por contagem."), "grep 'Failed password' auth.log | grep -oE '([0-9]+\\.){3}[0-9]+' | sort | uniq -c | sort -rn | head -1", _s_logs, _check_answer),
    "cidr": Challenge("Recorte de rede", "Redes", 2, ("redes",), "Leia enunciado.txt e calcule rede, broadcast e quantidade de hosts utilizáveis.", "Três valores separados por espaço.", ("O prefixo diz quantos bits são de rede.", "Tamanho do bloco = 2^(32 - prefixo).", "A rede é o múltiplo do bloco igual ou abaixo do último octeto."), "Com os bits de host em zero obtém-se a rede; em um, o broadcast. Hosts = 2^bits - 2.", _s_cidr, _check_answer),
    "dns": Challenge("Rota do correio", "DNS", 2, ("protocolos",), "Pela zona.txt, qual IPv4 recebe os e-mails de lab.test preferencialmente?", "O IPv4 em resposta.txt.", ("Procure os registros MX.", "Menor número de prioridade é preferido.", "O nome encontrado é um CNAME: siga até o registro A."), "MX 10 correio, correio é CNAME de servidor7, e servidor7 tem o registro A.", _s_dns, _check_answer),
    "http": Challenge("Cookie desprotegido", "HTTP", 2, ("web", "protocolos"), "Em resposta_http.txt, quais atributos de proteção faltam no cookie? Opções: HttpOnly, Secure, SameSite.", "Um atributo por linha em resposta.txt.", ("Leia o cabeçalho Set-Cookie.", "Os atributos vêm depois do valor, separados por ponto e vírgula."), "HttpOnly bloqueia leitura por script, Secure exige HTTPS e SameSite limita o envio entre sites.", _s_http, _check_lines),
    "python": Challenge("Contador de eventos", "Python", 3, ("python", "problemas"), "Crie contador.py conforme LEIA.txt.", "O programa é executado com dados novos a cada verificação.", ("Percorra sys.stdin linha a linha.", "collections.Counter faz a contagem.", "Ordene com key=lambda x: (-x[1], x[0])."), "Validar a linha antes de contar evita que entrada malformada derrube a ferramenta.", _s_python, _c_python),
    "bash": Challenge("Verificador de caminhos", "Bash", 2, ("bash", "problemas"), "Crie verifica.sh conforme LEIA.txt.", "O script é testado com caminhos que contêm espaços.", ("Os testes -f e -d distinguem arquivo e diretório.", "Use sempre \"$1\" entre aspas.", "exit 1 define o código de saída."), "if [ -f \"$1\" ]; then echo arquivo; elif [ -d \"$1\" ]; then echo diretorio; else echo inexistente; exit 1; fi", _s_bash, _c_bash),
    "sshd": Challenge("Endurecendo o SSH", "Configuração segura", 2, ("engenharia", "blue"), "Corrija sshd_config: sem root, sem senha, sem senha vazia, sem X11 e no máximo 4 tentativas, mantendo a autenticação por chave.", "Todas as diretivas corretas.", ("As diretivas usam yes ou no.", "O sshd considera a primeira ocorrência de cada diretiva.", "MaxAuthTries deve ser 4 ou menos."), "Autenticação somente por chave elimina força bruta de senha; negar root reduz o impacto.", _s_config, _c_config),
    "monitor": Challenge("Processo disfarçado", "Monitoramento", 2, ("blue", "soc"), "Em processos.txt, qual PID é o mais suspeito?", "O PID em resposta.txt.", ("Observe o caminho do executável.", "Threads do kernel não executam a partir de /tmp.",), "kworker é nome de thread do kernel. Um binário com esse nome em diretório oculto de /tmp, com CPU alta, é disfarce (ATT&CK T1036).", _s_monitor, _check_answer),
    "incidente": Challenge("Madrugada agitada", "Investigação de incidentes", 3, ("soc", "forense"), "Em linha_do_tempo.log, identifique a conta comprometida e o IP de origem.", "conta e IP separados por espaço em resposta.txt.", ("Procure sucesso logo depois de várias falhas.", "Veja o que a conta fez em seguida.",), "Falhas repetidas, um sucesso da mesma origem e criação de usuário indicam força bruta seguida de persistência (T1110, T1136).", _s_incident, _check_answer),
    "revisao": Challenge("Olho no código", "Revisão de código", 3, ("devsec", "web"), "Em app.py, liste os números das linhas com injeção.", "Um número por linha em resposta.txt.", ("Há funções seguras e inseguras lado a lado; compare.", "Procure entrada concatenada em SQL e em comando do shell."), "Use consulta parametrizada no SQL e lista de argumentos sem shell no subprocess.", _s_review, _check_lines),
}


def lab_dir(attempt_id: int) -> Path:
    return paths.data() / "labs" / str(attempt_id)


def _prepare(at: Attempt) -> None:
    d = lab_dir(at.id)
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True, mode=0o700)
    at.expected = CHALLENGES[at.challenge].setup(d, random.Random(os.urandom(16)))


def listing(s: Session) -> list[dict[str, Any]]:
    attempts = list(s.scalars(select(Attempt).order_by(Attempt.id)))
    out = []
    for cid, c in CHALLENGES.items():
        mine = [a for a in attempts if a.challenge == cid]
        live = next((a for a in reversed(mine) if a.status == "ativo"), None)
        out.append({"id": cid, "title": c.title, "category": c.category, "level": c.level, "skills": [SKILLS[k][0] for k in c.skills], "goal": c.goal, "done": c.done, "requires": c.requires,
                    "hints_total": len(c.hints), "solved": sum(a.status == "concluido" for a in mine), "attempt": describe(live) if live else None})
    return out


def describe(a: Attempt) -> dict[str, Any]:
    c = CHALLENGES[a.challenge]
    return {"id": a.id, "challenge": a.challenge, "title": c.title, "goal": c.goal, "status": a.status, "started_at": a.started_at, "finished_at": a.finished_at, "checks": a.checks,
            "hints": list(c.hints[: a.hints_used]), "hints_total": len(c.hints), "dir": str(lab_dir(a.id)), "explain": c.explain if a.status != "ativo" else None}


def start(s: Session, cid: str) -> Attempt:
    if cid not in CHALLENGES:
        raise LookupError("Desafio inexistente.")
    live = s.scalar(select(Attempt).where(Attempt.challenge == cid, Attempt.status == "ativo"))
    if live:
        return live
    at = Attempt(challenge=cid, expected={}, hints_used=0, checks=0, status="ativo", started_at=time.time())
    s.add(at)
    s.flush()
    _prepare(at)
    return at


def _live(s: Session, attempt_id: int) -> Attempt:
    at = s.get(Attempt, attempt_id)
    if at is None or at.status != "ativo":
        raise LookupError("Não há tentativa ativa com esse número.")
    return at


def reset(s: Session, attempt_id: int) -> Attempt:
    at = _live(s, attempt_id)
    _prepare(at)
    return at


def hint(s: Session, attempt_id: int) -> Attempt:
    at = _live(s, attempt_id)
    at.hints_used = min(at.hints_used + 1, len(CHALLENGES[at.challenge].hints))
    return at


def give_up(s: Session, attempt_id: int) -> Attempt:
    at = _live(s, attempt_id)
    at.status, at.finished_at = "encerrado", time.time()
    shutil.rmtree(lab_dir(at.id), ignore_errors=True)
    return at


def check(s: Session, attempt_id: int) -> dict[str, Any]:
    at = _live(s, attempt_id)
    c = CHALLENGES[at.challenge]
    at.checks += 1
    try:
        ok, message = c.check(lab_dir(at.id), at.expected)
    except OSError as exc:
        ok, message = False, f"Não consegui ler o laboratório: {exc}"
    changes: list[dict[str, Any]] = []
    if ok:
        at.status, at.finished_at = "concluido", time.time()
        for skill in dict.fromkeys((*c.skills, "problemas")):
            add_evidence(s, skill, "validado", 1.0, at.challenge, "desafio", at.id, f"Desafio '{c.title}' validado", c.level)
            independent = 1 - at.hints_used / (len(c.hints) + 1)
            add_evidence(s, skill, "independencia", independent, at.challenge, "desafio", at.id, f"'{c.title}' com {at.hints_used} pista(s)", c.level / 2)
        changes = refresh(s, {*c.skills, "problemas"}, f"desafio: {c.title}")
        shutil.rmtree(lab_dir(at.id), ignore_errors=True)
    return {"ok": ok, "message": message, "attempt": describe(at), "changes": changes}


def dump(at: Attempt) -> str:
    return json.dumps(describe(at), ensure_ascii=False)


assert all(re.match(r"^[a-z]+$", k) for k in CHALLENGES)
