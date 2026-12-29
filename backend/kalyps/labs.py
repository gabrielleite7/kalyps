"""Desafios da trilha, do zero ao avançado. Todos os dados são fictícios e sorteados a cada tentativa."""

import base64
import gzip
import hashlib
import io
import ipaddress
import json
import os
import random
import tarfile
import time
import zipfile
from pathlib import Path

from .labkit import Challenge, Check, Expected, check_answer, check_lines, lab_file, run_student

WORDS = ("lobo", "cobalto", "farol", "granito", "ciano", "vulcao", "neblina", "atlas", "quartzo", "falcao", "bussola", "ancora")
USERS = ("ana", "bruno", "carla", "diego", "elisa", "fabio", "gabi", "heitor", "iris", "joao")


def _write(d: Path, name: str, rows: list[str] | str) -> None:
    f = d / name
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(rows if isinstance(rows, str) else "\n".join(rows) + "\n")


def _code(r: random.Random) -> str:
    return f"{r.choice(WORDS)}-{r.randint(1000, 9999)}"


def _hosts(r: random.Random, n: int, net: str = "192.0.2") -> list[str]:
    return [f"{net}.{i}" for i in r.sample(range(2, 250), n)]


# --- Terminal Linux ------------------------------------------------------------------------

def _s_first(d: Path, r: random.Random) -> Expected:
    code = _code(r)
    _write(d, "LEIA.txt", ["Bem-vindo ao laboratório!", "", f"A palavra de hoje é: {code}"])
    return {"answer": code}


def _s_walk(d: Path, r: random.Random) -> Expected:
    code, rooms = _code(r), ["sala", "corredor", "porao", "sotao"]
    for a in rooms:
        for b in ("norte", "sul", "leste"):
            _write(d, f"casa/{a}/{b}/nada.txt", "Aqui não há nada.\n")
    _write(d, f"casa/{r.choice(rooms)}/{r.choice(('norte', 'sul', 'leste'))}/tesouro.txt", code + "\n")
    return {"answer": code}


def _s_hidden(d: Path, r: random.Random) -> Expected:
    code = _code(r)
    for i in range(4):
        _write(d, f"mochila/item{i}.txt", "Só um caderno.\n")
    _write(d, f"mochila/.{r.choice(WORDS)}", code + "\n")
    return {"answer": code}


def _s_tidy(d: Path, r: random.Random) -> Expected:
    names = [f"{w}{r.randint(1, 99)}.{e}" for w, e in zip(r.sample(WORDS, 9), ("md", "py", "log") * 3, strict=True)]
    for n in names:
        _write(d, n, f"conteudo de {n}\n")
    return {"names": names}


def _c_tidy(d: Path, exp: Expected) -> Check:
    where = {"md": "docs", "py": "src", "log": "logs"}
    bad = [n for n in exp["names"] if (d / n).exists() or lab_file(d, f"projeto/{where[n.rsplit('.', 1)[1]]}/{n}") != f"conteudo de {n}\n"]
    return (True, "Tudo no lugar.") if not bad else (False, f"{len(bad)} de {len(exp['names'])} arquivos ainda fora do lugar, por exemplo {bad[0]}.")


def _s_links(d: Path, r: random.Random) -> Expected:
    (d / "atalhos").mkdir()
    broken = []
    for i, w in enumerate(r.sample(WORDS, 10)):
        if i % 2:
            _write(d, f"alvos/{w}.txt", "ok\n")
        else:
            broken.append(w)
        (d / "atalhos" / w).symlink_to(f"../alvos/{w}.txt")
    return {"lines": broken}


def _s_nested(d: Path, r: random.Random) -> Expected:
    code = _code(r)
    inner = gzip.compress(f"A senha do cofre é {code}\n".encode())
    with tarfile.open(d / "encomenda.tar.gz", "w:gz") as t:
        for name, data in (("caixa/leia.txt", b"O bilhete esta comprimido.\n"), ("caixa/bilhete.gz", inner)):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            t.addfile(info, io.BytesIO(data))
    return {"answer": code}


def _s_suid(d: Path, r: random.Random) -> Expected:
    normal = ["/usr/bin/passwd", "/usr/bin/su", "/usr/bin/sudo", "/usr/bin/mount", "/usr/bin/chsh"]
    odd = [f"/opt/{r.choice(WORDS)}/bin/copiar", f"/usr/local/bin/{r.choice(WORDS)}", "/usr/bin/find"]
    rows = [f"-rwsr-xr-x root root {r.randint(20000, 90000)} {p}" for p in normal + odd]
    rows += [f"-rwxr-xr-x root root {r.randint(20000, 90000)} /usr/bin/{x}" for x in ("ls", "cat", "grep", "tar", "awk")]
    rows.append(f"-rwxr-xr-x root root {r.randint(20000, 90000)} /opt/lab/bin/servicos")
    r.shuffle(rows)
    _write(d, "inventario.txt", rows)
    _write(d, "padrao.txt", normal)
    return {"lines": odd}


# --- Texto e busca -------------------------------------------------------------------------

def _s_count(d: Path, r: random.Random) -> Expected:
    n = r.randint(12, 40)
    rows = [f"ERRO falha ao gravar item {r.randint(1, 999)}" for _ in range(n)] + [f"INFO item {r.randint(1, 999)} gravado" for _ in range(r.randint(50, 90))]
    r.shuffle(rows)
    _write(d, "app.log", rows)
    return {"answer": str(n)}


def _s_unique(d: Path, r: random.Random) -> Expected:
    who = r.sample(USERS, r.randint(5, 9))
    rows = who + [r.choice(who) for _ in range(40)]
    r.shuffle(rows)
    _write(d, "acessos.txt", rows)
    return {"answer": str(len(who))}


def _s_column(d: Path, r: random.Random) -> Expected:
    people = [(u, r.choice(("TI", "RH", "Financeiro"))) for u in r.sample(USERS, 9)] + [("tiago", "TI"), ("tina", "RH")]
    r.shuffle(people)
    _write(d, "pessoas.csv", ["nome,setor,email", *[f"{u},{s},{u}@lab.test" for u, s in people]])
    return {"lines": [f"{u}@lab.test" for u, s in people if s == "TI"]}


def _s_diff(d: Path, r: random.Random) -> Expected:
    old, gone = r.sample(USERS, 8), 3
    _write(d, "contas_ativas.txt", old)
    _write(d, "funcionarios.txt", r.sample(old[gone:], len(old) - gone))
    return {"lines": old[:gone]}


def _s_bytes(d: Path, r: random.Random) -> Expected:
    ips = _hosts(r, 5)
    rows = [(ip, r.randint(100, 9000)) for ip in ips for _ in range(r.randint(8, 14))]
    rows.append((ips[0], 200_000 + r.randint(1, 999)))
    r.shuffle(rows)
    _write(d, "trafego.log", [f"{ip} GET /arquivo{r.randint(1, 50)} 200 {n}" for ip, n in rows])
    return {"answer": f"{ips[0]} {sum(n for ip, n in rows if ip == ips[0])}"}


# --- Bash ----------------------------------------------------------------------------------

def _doc(text: str):  # noqa: ANN202
    return lambda d, r: (_write(d, "LEIA.txt", text + "\n"), {})[1]


def _c_hello(d: Path, _: Expected) -> Check:
    out, err = run_student(d, ["bash", "-c", 'bash ola.sh Ana; bash ola.sh "Maria Clara"'], "")
    return (True, "O script cumprimentou os dois nomes.") if out == "Olá, Ana!\nOlá, Maria Clara!\n" else (False, f"Esperado 'Olá, Ana!' e 'Olá, Maria Clara!'. {err}".strip())


def _c_sum(d: Path, _: Expected) -> Check:
    nums = [random.randint(1, 500) for _ in range(random.randint(5, 15))]
    out, err = run_student(d, ["bash", "soma.sh"], "\n".join(map(str, nums)) + "\n")
    return (True, "Soma correta com números novos.") if out.strip() == str(sum(nums)) else (False, f"A soma não confere com os números de teste. {err}".strip())


def _c_rotate(d: Path, _: Expected) -> Check:
    script = 'S=$PWD/rotaciona.sh; mkdir /tmp/t; cd /tmp/t; for i in 1 2 3 4 5; do echo v$i > app.log; bash "$S" || exit 1; done; for f in app.log app.log.1 app.log.2 app.log.3 app.log.4; do [ -e $f ] && echo "$f:$(cat $f)" || echo "$f:-"; done'
    out, err = run_student(d, ["bash", "-c", script], "")
    if out.split() == ["app.log:", "app.log.1:v5", "app.log.2:v4", "app.log.3:v3", "app.log.4:-"]:
        return True, "A rotação manteve as três cópias mais novas."
    return False, f"Depois de cinco rotações, as cópias não estão na ordem esperada. {err}".strip()


# --- Python --------------------------------------------------------------------------------

def _python(d: Path, name: str, stdin: str, want: str, ok: str) -> Check:
    if not lab_file(d, name):
        return False, f"O arquivo {name} ainda não existe."
    out, err = run_student(d, ["python3", name], stdin)
    if err:
        return False, f"O programa falhou: {err}"
    return (True, ok) if out.split() == want.split() else (False, "A saída não corresponde ao esperado para os dados de teste.")


def _c_double(d: Path, _: Expected) -> Check:
    n = random.randint(2, 900)
    return _python(d, "dobro.py", f"{n}\n", str(n * 2), "O programa dobrou um número novo.")


def _c_stats(d: Path, _: Expected) -> Check:
    v = [random.randint(1, 200) for _ in range(random.randint(4, 12))]
    return _python(d, "medidas.py", "\n".join(map(str, v)) + "\n", f"{min(v)} {max(v)} {sum(v) / len(v):.2f}", "As três medidas conferem com dados novos.")


def _c_json(d: Path, _: Expected) -> Check:
    hosts = [{"host": ip, "portas": random.sample([21, 22, 80, 443, 2222], random.randint(0, 4))} for ip in _hosts(random.Random(), 9)] + [{"host": "lab-sem-portas"}, {"host": "lab-ssh", "portas": [22]}]
    return _python(d, "ssh_abertos.py", json.dumps(hosts), "\n".join(sorted(h["host"] for h in hosts if 22 in h.get("portas", []))), "Lista correta, inclusive com um item sem portas.")


def _c_window(d: Path, _: Expected) -> Check:
    r = random.Random()
    noisy, slow, few = _hosts(r, 3)
    t0 = r.randint(1_700_000_000, 1_700_900_000)
    # `slow` tem muitos eventos, mas nunca cinco em 60 s; a janela cruza a virada do minuto
    rows = [(t0 + 50 + i * 4, noisy) for i in range(5)] + [(t0 + i * 20, slow) for i in range(12)] + [(t0 + i, few) for i in range(4)]
    r.shuffle(rows)
    return _python(d, "detector.py", "\n".join(f"{t} {ip}" for t, ip in rows) + "\n", noisy, "O detector achou só a origem insistente.")


# --- Redes ---------------------------------------------------------------------------------

PORTS = {"ssh": 22, "dns": 53, "http": 80, "https": 443, "ftp": 21, "smtp": 25, "rdp": 3389, "smb": 445, "mysql": 3306}


def _s_ports(d: Path, r: random.Random) -> Expected:
    names = r.sample(sorted(PORTS), 4)
    _write(d, "servicos.txt", names)
    return {"answer": " ".join(str(PORTS[n]) for n in names)}


def _s_private(d: Path, r: random.Random) -> Expected:
    b = lambda: r.randint(1, 254)  # noqa: E731
    private = [f"10.{b()}.{b()}.{b()}", f"172.{r.randint(16, 31)}.{b()}.{b()}", f"192.168.{b()}.{b()}"]
    public = [f"172.{r.randint(32, 60)}.{b()}.{b()}", f"11.{b()}.{b()}.{b()}", f"192.{r.randint(170, 200)}.{b()}.{b()}", f"8.8.{b()}.{b()}"]
    rows = private + public
    r.shuffle(rows)
    _write(d, "enderecos.txt", rows)
    return {"lines": private}


def _s_route(d: Path, r: random.Random) -> Expected:
    a, b = r.randint(1, 250), r.randint(1, 250)
    gw = [f"192.0.2.{x}" for x in r.sample(range(2, 250), 4)]
    rows = [f"0.0.0.0/0 via {gw[0]}", f"10.{a}.0.0/16 via {gw[1]}", f"10.{a}.{b}.0/24 via {gw[2]}", f"10.0.0.0/8 via {gw[3]}"]
    r.shuffle(rows)
    _write(d, "rotas.txt", rows)
    _write(d, "destino.txt", f"10.{a}.{b}.{r.randint(1, 254)}\n")
    return {"answer": gw[2]}


def _s_scan(d: Path, r: random.Random) -> Expected:
    scanner, busy, *others = _hosts(r, 5)
    rows = [f"IP {scanner}.{r.randint(40000, 60000)} > 192.0.2.250.{p}: Flags [S], length 0" for p in r.sample(range(1, 1024), 45)]
    rows += [f"IP {busy}.{r.randint(40000, 60000)} > 192.0.2.250.443: Flags [S], length 0" for _ in range(80)]
    rows += [f"IP {ip}.{r.randint(40000, 60000)} > 192.0.2.250.{p}: Flags [P.], length {r.randint(60, 900)}" for ip in others for p in (80, 443, 22)]
    r.shuffle(rows)
    _write(d, "captura.txt", [f"10:{i // 60:02d}:{i % 60:02d}.{r.randint(100, 999)} {x}" for i, x in enumerate(rows)])
    return {"answer": scanner}


def _s_vlsm(d: Path, r: random.Random) -> Expected:
    base = f"10.{r.randint(0, 250)}.{r.randint(0, 250)}"
    _write(d, "enunciado.txt", [f"Rede disponível: {base}.0/24", "Divida na ordem, sem desperdiçar, a partir do início da rede:", f"1. alunos: {r.randint(70, 120)} hosts", f"2. servidores: {r.randint(35, 60)} hosts", f"3. gestao: {r.randint(15, 28)} hosts", "Escreva um CIDR por linha em resposta.txt."])
    return {"lines": [f"{base}.0/25", f"{base}.128/26", f"{base}.192/27"]}


# --- Web -----------------------------------------------------------------------------------

def _s_url(d: Path, r: random.Random) -> Expected:
    host, port = f"{r.choice(WORDS)}.lab.test", r.choice((8080, 8443, 9000, 3000))
    _write(d, "url.txt", f"https://{host}:{port}/loja/item?id={r.randint(1, 99)}&ref=443#topo\n")
    return {"answer": f"{host} {port}"}


def _s_404(d: Path, r: random.Random) -> Expected:
    paths_ = [f"/{w}.php" for w in r.sample(WORDS, 5)]
    rows = [(p, 404) for p, n in zip(paths_, (r.randint(30, 40), 12, 9, 7, 3), strict=True) for _ in range(n)] + [(paths_[1], 200) for _ in range(60)]
    r.shuffle(rows)
    _write(d, "access.log", [f'{r.choice(_hosts(r, 3))} - - [10/Mar/2026:10:{i // 60:02d}:{i % 60:02d}] "GET {p} HTTP/1.1" {c} {r.randint(100, 900)}' for i, (p, c) in enumerate(rows)])
    return {"answer": paths_[0]}


SEC_HEADERS = {"Content-Security-Policy": "default-src 'self'", "Strict-Transport-Security": "max-age=31536000", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer"}


def _s_headers(d: Path, r: random.Random) -> Expected:
    missing = r.sample(sorted(SEC_HEADERS), 2)
    _write(d, "resposta.http", ["HTTP/1.1 200 OK", "Server: lab", *[f"{k}: {v}" for k, v in SEC_HEADERS.items() if k not in missing], "Content-Type: text/html", "", "<h1>Lab</h1>"])
    return {"lines": missing}


def _s_jwt(d: Path, r: random.Random) -> Expected:
    b64 = lambda o: base64.urlsafe_b64encode(json.dumps(o).encode()).rstrip(b"=").decode()  # noqa: E731
    alg, role = r.choice(("none", "HS256", "RS256")), r.choice(("leitor", "editor", "admin", "auditor"))
    _write(d, "token.txt", f"{b64({'alg': alg, 'typ': 'JWT'})}.{b64({'sub': r.choice(USERS), 'papel': role, 'exp': 1900000000 + r.randint(1, 999)})}.{'' if alg == 'none' else 'YXNzaW5hdHVyYS1maWN0aWNpYQ'}\n")
    return {"answer": f"{alg} {role}"}


def _s_attack(d: Path, r: random.Random) -> Expected:
    sqli, trav, xss, *ok = _hosts(r, 7)
    rows = [f"{sqli} /produto?id=1%27%20UNION%20SELECT%20nome,senha%20FROM%20contas--", f"{trav} /baixar?arquivo=..%2F..%2F..%2Fetc%2Fpasswd", f"{xss} /busca?q=%3Cscript%3Ealert(1)%3C%2Fscript%3E"]
    rows += [f"{ip} /{r.choice(('produto?id=', 'busca?q=select%20', 'pagina?n='))}{r.randint(1, 99)}" for ip in ok for _ in range(8)]
    r.shuffle(rows)
    _write(d, "requisicoes.log", rows)
    return {"answer": sqli}


# --- Criptografia e codificação ------------------------------------------------------------

def _s_b64(d: Path, r: random.Random) -> Expected:
    code = _code(r)
    _write(d, "mensagem.txt", base64.b64encode(code.encode()).decode() + "\n")
    return {"answer": code}


def _s_hash(d: Path, r: random.Random) -> Expected:
    names, sums = [f"{w}.conf" for w in r.sample(WORDS, 6)], []
    bad = r.choice(names)
    for n in names:
        text = f"valor={r.randint(1000, 9999)}\n"
        sums.append(f"{hashlib.sha256(text.encode()).hexdigest()}  {n}")
        _write(d, n, text.replace("valor", "Valor") if n == bad else text)
    _write(d, "SHA256SUMS", sums)
    return {"answer": bad}


def _s_caesar(d: Path, r: random.Random) -> Expected:
    code, k = r.choice(WORDS), r.randint(3, 22)
    text = f"a palavra secreta do laboratorio de hoje e {code}"
    _write(d, "cifra.txt", "".join(chr((ord(c) - 97 + k) % 26 + 97) if c.isalpha() else c for c in text) + "\n")
    return {"answer": code}


def _s_weak(d: Path, r: random.Random) -> Expected:
    pool = [f"{w}{y}" for w in WORDS for y in (1, 12, 123, 2024, 2025)]
    r.shuffle(pool)
    who, strong = r.sample(USERS, 5), r.randrange(5)
    weak = {}
    rows = []
    for i, u in enumerate(who):
        salt = f"{r.getrandbits(32):08x}"
        pw = f"{r.getrandbits(96):024x}" if i == strong else pool[i]
        if i != strong:
            weak[u] = pw
        rows.append(f"{u}:{salt}:{hashlib.sha256((salt + pw).encode()).hexdigest()}")
    _write(d, "hashes.txt", rows)
    _write(d, "palavras.txt", sorted(pool))
    return {"lines": list(weak)}


def _s_xor(d: Path, r: random.Random) -> Expected:
    code, k = f"KALYPS{{{_code(r)}}}", r.randint(1, 255)
    _write(d, "cifrado.hex", bytes(b ^ k for b in code.encode()).hex() + "\n")
    return {"answer": code}


# --- Blue Team e SOC -----------------------------------------------------------------------

def _s_shadow(d: Path, r: random.Random) -> Expected:
    who = r.sample(USERS, 6)
    rows = [f"sudo: {u} : TTY=pts/0 ; USER=root ; COMMAND=/usr/bin/{c}" for u in who for c in ("apt update", "systemctl status ssh", "less /var/log/syslog")]
    rows += [f"sudo: {u} : TTY=pts/1 ; USER=root ; COMMAND=/usr/bin/{r.choice(('cat', 'less', 'cp'))} /etc/shadow" for u in who[:2]]
    rows.append(f"sudo: {who[3]} : TTY=pts/1 ; USER=root ; COMMAND=/usr/bin/ls /etc/shadow-maint")
    r.shuffle(rows)
    _write(d, "sudo.log", [f"Mar 10 {8 + i // 6:02d}:{(i % 6) * 10:02d}:00 lab {x}" for i, x in enumerate(rows)])
    return {"lines": who[:2]}


def _s_failcount(d: Path, r: random.Random) -> Expected:
    n = r.randint(15, 45)
    rows = [f"sshd[{r.randint(900, 9999)}]: Failed password for {r.choice(USERS)} from 198.51.100.{r.randint(2, 250)}" for _ in range(n)] + [f"sshd[{r.randint(900, 9999)}]: Accepted password for {r.choice(USERS)} from 192.0.2.{r.randint(2, 250)}" for _ in range(30)]
    r.shuffle(rows)
    _write(d, "auth.log", rows)
    return {"answer": str(n)}


def _s_beacon(d: Path, r: random.Random) -> Expected:
    evil, *normal = [f"203.0.113.{i}" for i in r.sample(range(2, 250), 5)]
    t0 = 1_760_000_000 + r.randint(0, 9999)
    rows = [(t0 + i * 300 + r.randint(-2, 2), evil, r.randint(210, 220)) for i in range(24)]
    rows += [(t0 + r.randint(0, 7200), ip, r.randint(500, 90000)) for ip in normal for _ in range(r.randint(20, 40))]
    _write(d, "conexoes.txt", ["epoch destino bytes", *[f"{t} {ip} {n}" for t, ip, n in sorted(rows)]])
    return {"answer": evil}


def _s_rule(d: Path, r: random.Random) -> Expected:
    _write(d, "exemplos_maliciosos.txt", ["powershell.exe -nop -w hidden -enc SQBFAFgA", "POWERSHELL -EncodedCommand JABjAGwA", "powershell.exe -NoProfile -EnC aQBlAHgA"])
    _write(d, "exemplos_normais.txt", ["powershell.exe -File C:\\scripts\\backup.ps1", "powershell.exe -Command Get-Service", "notepad.exe C:\\docs\\encontro.txt", "powershell.exe -File C:\\enc\\relatorio.ps1"])
    return {}


def _c_rule(d: Path, _: Expected) -> Check:
    rule = lab_file(d, "regra.txt").strip()
    if not rule or "\n" in rule:
        return False, "Grave em regra.txt uma única expressão regular estendida."
    blob = base64.b64encode(os.urandom(12)).decode().rstrip("=").replace("+", "A").replace("/", "B")
    bad = [f"powershell.exe -enc {blob}", f"PowerShell -NoP -EncodedCommand {blob}", f"C:\\Windows\\System32\\powershell.exe -ENC {blob}"]
    good = [r"powershell.exe -File C:\enc\rotina.ps1", "powershell.exe -Command Get-Date", "code.exe -encoding utf8 nota.txt", r"powershell.exe -File C:\scripts\encerrar.ps1"]
    out, err = run_student(d, ["grep", "-niE", "-e", rule], "\n".join(bad + good) + "\n")
    hit = {int(x.split(":", 1)[0]) for x in out.splitlines() if x.split(":", 1)[0].isdigit()}
    missed, noise = 3 - len(hit & {1, 2, 3}), len(hit - {1, 2, 3})
    return (True, "A regra pegou os três casos novos, sem falso positivo.") if not missed and not noise else (False, f"Nos dados de teste: {missed} ataque(s) perdido(s) e {noise} alerta(s) falso(s). {err}".strip())


# --- Forense -------------------------------------------------------------------------------

def _s_magic(d: Path, r: random.Random) -> Expected:
    names = [f"{w}.txt" for w in r.sample(WORDS, 6)]
    for n in names:
        (d / n).write_bytes(f"nota comum {r.randint(1, 999)}\n".encode())
    (d / names[0]).write_bytes(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR" + r.randbytes(80))
    return {"answer": names[0]}


def _s_recent(d: Path, r: random.Random) -> Expected:
    names, now = [f"{w}.cfg" for w in r.sample(WORDS, 8)], time.time()
    for i, n in enumerate(names):
        _write(d, f"evidencias/{n}", f"parametro={r.randint(1, 99)}\n")
        os.utime(d / "evidencias" / n, (now - 100, now - 86400 * (i + 1) * 3))
    return {"answer": names[0]}


def _s_strings(d: Path, r: random.Random) -> Expected:
    host = f"{r.choice(WORDS)}-{r.randint(10, 99)}.exemplo.test"
    noise = lambda: bytes(r.choice(range(1, 9)) for _ in range(900))  # noqa: E731
    (d / "amostra.bin").write_bytes(noise() + b"\x00/lib64/ld-linux.so\x00" + noise() + f"\x00http://{host}/painel\x00".encode() + noise())
    return {"answer": host}


def _s_carve(d: Path, r: random.Random) -> Expected:
    code, buf = _code(r), io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("bilhete.txt", code + "\n")
    (d / "foto.png").write_bytes(b"\x89PNG\r\n\x1a\n" + r.randbytes(3000) + b"IEND\xaeB`\x82" + buf.getvalue())
    return {"answer": code}


# --- Código seguro -------------------------------------------------------------------------

def _s_secret(d: Path, r: random.Random) -> Expected:
    code = ["import os", "", *[f"OPCAO_{i} = {r.randint(1, 9)}" for i in range(r.randint(1, 7))], 'BANCO = os.environ["BANCO_URL"]', f'SENHA = "{r.choice(WORDS)}{r.randint(100, 999)}"', 'TITULO = "Troque sua senha aqui"', "", "def iniciar():", "    return BANCO"]
    _write(d, "config.py", code)
    return {"answer": str(next(i for i, ln in enumerate(code, 1) if ln.startswith("SENHA")))}


def _s_deps(d: Path, r: random.Random) -> Expected:
    libs = r.sample(WORDS, 6)
    fixed = {n: (r.randint(1, 4), r.randint(10, 13), 0) for n in libs}
    now, bad = {}, libs[:3]
    for n, (a, b, c) in fixed.items():
        now[n] = (a, r.randint(2, 9), r.randint(0, 9)) if n in bad else (a, b + r.randint(0, 3), c + r.randint(0, 5))
    v = lambda t: ".".join(map(str, t))  # noqa: E731
    _write(d, "dependencias.txt", [f"{n}=={v(t)}" for n, t in now.items()])
    _write(d, "corrigido_em.txt", [f"{n} {v(t)}" for n, t in sorted(fixed.items())])
    return {"lines": bad}


_VULN = '''import sys
from pathlib import Path

BASE = Path("publico")


def ler(nome: str) -> str:
    return (BASE / nome).read_text()


if __name__ == "__main__":
    print(ler(sys.argv[1]), end="")
'''


def _s_traversal(d: Path, r: random.Random) -> Expected:
    _write(d, "servidor.py", _VULN)
    _write(d, "publico/aviso.txt", "Aviso do laboratório\n")
    _write(d, "publico/sub/nota.txt", "Nota interna\n")
    _write(d, "privado.txt", "NAO DEVE VAZAR\n")
    _write(d, "publico_antigo/velho.txt", "NAO DEVE VAZAR\n")
    return {}


def _c_traversal(d: Path, _: Expected) -> Check:
    script = 'python3 servidor.py aviso.txt; python3 servidor.py sub/nota.txt; for p in ../privado.txt ../publico_antigo/velho.txt "$PWD/privado.txt" sub/../../privado.txt; do python3 servidor.py "$p" 2>&1; [ $? -ne 0 ] || echo ACEITOU; done'
    out, err = run_student(d, ["bash", "-c", script], "")
    if not out.startswith("Aviso do laboratório\nNota interna\n"):
        return False, f"Os arquivos legítimos precisam continuar funcionando. {err}".strip()
    if "VAZAR" in out or "ACEITOU" in out:
        return False, "Ainda há um caminho que escapa da pasta publico ou termina sem erro."
    return True, "O programa atende os arquivos legítimos e recusa os quatro caminhos maliciosos."


# --- Configuração e nuvem ------------------------------------------------------------------

def _s_firewall(d: Path, r: random.Random) -> Expected:
    p = r.sample([22, 80, 443, 3306, 5432, 8080], 4)
    rows = [f"permitir tcp {p[0]} de 10.0.0.0/8", f"permitir tcp {p[1]} de 0.0.0.0/0", f"negar tcp {p[2]} de 0.0.0.0/0", f"permitir tcp {p[3]} de 192.168.0.0/16"]
    r.shuffle(rows)
    _write(d, "regras.txt", rows)
    return {"answer": str(p[1])}


def _s_compose(d: Path, r: random.Random) -> Expected:
    names = r.sample(WORDS, 5)
    kinds = ['"8080:80"', '"127.0.0.1:5432:5432"', '"0.0.0.0:9000:9000"', '"127.0.0.1:6379:6379"', None]
    rows = ["services:"]
    pairs = list(zip(names, kinds, strict=True))
    r.shuffle(pairs)
    for n, k in pairs:
        rows += [f"  {n}:", f"    image: lab/{n}:1.0", *(["    ports:", f"      - {k}"] if k else [])]
    _write(d, "docker-compose.yml", rows)
    return {"lines": [names[0], names[2]]}


def _statements(d: Path) -> list[dict]:
    doc = json.loads(lab_file(d, "politica.json"))
    st = doc["Statement"]
    return st if isinstance(st, list) else [st]


def _s_bucket(d: Path, r: random.Random) -> Expected:
    _write(d, "politica.json", json.dumps({"Version": "2012-10-17", "Statement": [
        {"Sid": "AppLeitura", "Effect": "Allow", "Principal": {"AWS": "arn:aws:iam::111122223333:role/app"}, "Action": "s3:GetObject", "Resource": "arn:aws:s3:::lab-dados/*"},
        {"Sid": f"Temp{r.randint(10, 99)}", "Effect": "Allow", "Principal": "*", "Action": "s3:GetObject", "Resource": "arn:aws:s3:::lab-dados/*"}]}, indent=2) + "\n")
    return {}


def _public(p: object) -> bool:
    return p == "*" or (isinstance(p, dict) and any("*" in (v if isinstance(v, list) else [v]) for v in p.values()))


def _c_bucket(d: Path, _: Expected) -> Check:
    try:
        st = _statements(d)
        if any(x["Effect"] == "Allow" and _public(x.get("Principal")) for x in st):
            return False, "Ainda existe uma permissão para qualquer pessoa (Principal \"*\")."
        kept = any(x["Effect"] == "Allow" and x.get("Principal") == {"AWS": "arn:aws:iam::111122223333:role/app"} and x["Action"] == "s3:GetObject" for x in st)
    except (ValueError, KeyError, TypeError, AttributeError):
        return False, "politica.json não é um JSON de política válido."
    return (True, "Acesso público removido, aplicação preservada.") if kept else (False, "A aplicação perdeu a leitura que precisava.")


def _s_iam(d: Path, r: random.Random) -> Expected:
    b, p = f"lab-{r.choice(WORDS)}", r.choice(("relatorios", "entradas", "imagens"))
    _write(d, "politica.json", json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "s3:*", "Resource": "*"}]}, indent=2) + "\n")
    _write(d, "LEIA.txt", ["O serviço só precisa LER objetos (s3:GetObject)", f"na pasta {p}/ do bucket {b}.", "Reescreva politica.json com o menor privilégio."])
    return {"resource": f"arn:aws:s3:::{b}/{p}/*"}


def _c_iam(d: Path, exp: Expected) -> Check:
    try:
        allow = [x for x in _statements(d) if x["Effect"] == "Allow"]
        acts = {a for x in allow for a in (x["Action"] if isinstance(x["Action"], list) else [x["Action"]])}
        res = {a for x in allow for a in (x["Resource"] if isinstance(x["Resource"], list) else [x["Resource"]])}
    except (ValueError, KeyError, TypeError, AttributeError):
        return False, "politica.json não é um JSON de política válido."
    if acts != {"s3:GetObject"}:
        return False, "Permita somente a ação s3:GetObject."
    return (True, "Menor privilégio aplicado.") if res == {exp["resource"]} else (False, "O recurso ainda não é exatamente a pasta pedida, com /* no final.")


# --- Reconhecimento e pentest --------------------------------------------------------------

def _s_nmap(d: Path, r: random.Random) -> Expected:
    names = r.sample(sorted(PORTS), 6)
    states = ["open"] * 3 + ["closed", "filtered", "closed"]
    rows = sorted((PORTS[n], s, n) for n, s in zip(names, states, strict=True))
    _write(d, "varredura.txt", ["Nmap scan report for alvo.lab.test (192.0.2.10)", "Host is up (0.0010s latency).", "", "PORT     STATE    SERVICE", *[f"{f'{p}/tcp':<9}{s:<9}{n}" for p, s, n in rows]])
    return {"lines": [str(p) for p, s, _ in rows if s == "open"]}


def _s_scope(d: Path, r: random.Random) -> Expected:
    a = r.randint(0, 200)
    net = ipaddress.ip_network(f"10.{a}.8.0/22")
    ok = [str(net[r.randint(1, 1000)]) for _ in range(3)]
    out = [f"10.{a}.{r.randint(12, 200)}.{r.randint(1, 250)}", f"10.{a + 1}.8.{r.randint(1, 250)}", f"10.{a}.{r.randint(1, 7)}.{r.randint(1, 250)}"]
    skip = str(net[r.randint(1001, 1020)])
    rows = [*dict.fromkeys(ok), *out, skip]
    r.shuffle(rows)
    _write(d, "escopo.txt", [f"Autorizado: {net}", f"Excluído por contrato: {skip}"])
    _write(d, "alvos.txt", rows)
    return {"lines": list(dict.fromkeys(ok))}


def _s_smb(d: Path, r: random.Random) -> Expected:
    ips, rows = _hosts(r, 9), []
    for i, ip in enumerate(ips):
        state = "open" if i < 3 else r.choice(("closed", "filtered"))
        rows.append(f"Host: {ip} ()\tPorts: 22/open/tcp//ssh///, 445/{state}/tcp//microsoft-ds///, 4450/open/tcp//desconhecido///")
    r.shuffle(rows)
    _write(d, "rede.gnmap", rows)
    return {"lines": ips[:3]}


def _s_cvss(d: Path, r: random.Random) -> Expected:
    ids = [f"ACHADO-{i}" for i in r.sample(range(100, 999), 5)]
    rows = [(ids[0], 8.1, True, True), (ids[1], 9.8, False, False), (ids[2], 9.1, False, True), (ids[3], 7.5, True, False), (ids[4], 7.2, True, True)]
    r.shuffle(rows)
    _write(d, "achados.json", json.dumps([{"id": i, "cvss": c, "explorada_ativamente": k, "exposta_na_internet": e} for i, c, k, e in rows], indent=2) + "\n")
    _write(d, "LEIA.txt", ["Regra de prioridade da equipe, nesta ordem:", "1. exploradas ativamente", "2. expostas na internet", "3. maior CVSS"])
    return {"answer": ids[0]}


def _s_wifi(d: Path, r: random.Random) -> Expected:
    mac = lambda: ":".join(f"{r.randint(0, 255):02X}" for _ in range(6))  # noqa: E731
    twin, ssid = mac(), f"Lab-{r.choice(WORDS)}"
    rows = [f"{mac()}  {ssid:<16}WPA2-ENT  canal {c}  -{r.randint(50, 70)} dBm" for c in (1, 6, 11)] + [f"{twin}  {ssid:<16}ABERTA    canal 6  -{r.randint(28, 38)} dBm", f"{mac()}  {'Visitantes':<16}ABERTA    canal 11  -{r.randint(40, 70)} dBm", f"{mac()}  {'Cafeteria':<16}WPA2-PSK  canal 1  -{r.randint(60, 80)} dBm"]
    r.shuffle(rows)
    _write(d, "redes.txt", rows)
    return {"answer": twin}


def _s_groups(d: Path, r: random.Random) -> Expected:
    u = r.sample(USERS, 7)
    rows = [f"Domain Admins: {u[0]}, @Operadores", f"Operadores: {u[1]}, @Plantao", f"Plantao: {u[2]}, {u[3]}", f"Suporte: {u[4]}, {u[5]}, @Estagio", f"Estagio: {u[6]}, {u[4]}"]
    r.shuffle(rows)
    _write(d, "grupos.txt", rows)
    return {"lines": u[:4]}


def _s_kerberos(d: Path, r: random.Random) -> Expected:
    who = r.sample(USERS, 5)
    rows = [f"EventID=4769 conta={who[0]} servico=svc_{w} cifra=0x17" for w in r.sample(WORDS, 10)]
    rows += [f"EventID=4769 conta={u} servico=svc_{r.choice(WORDS)} cifra=0x12" for u in who[1:] for _ in range(12)]
    rows += [f"EventID=4769 conta={who[1]} servico=svc_legado cifra=0x17" for _ in range(14)] + [f"EventID=4624 conta={u} tipo=3" for u in who for _ in range(5)]
    r.shuffle(rows)
    _write(d, "eventos.txt", rows)
    return {"answer": who[0]}


# --- Documentação --------------------------------------------------------------------------

def _s_report(d: Path, _: random.Random) -> Expected:
    _write(d, "LEIA.txt", ["Um teste autorizado achou: o painel de administração do laboratório aceita a senha padrão.", "", "Escreva achado.md com estas seções, cada uma iniciada por '## ' e com ao menos 40 caracteres de texto:", "Resumo, Impacto, Evidência, Recomendação"])
    return {}


def _c_report(d: Path, _: Expected) -> Check:
    parts, name = {}, ""
    for ln in lab_file(d, "achado.md").splitlines():
        if ln.startswith("## "):
            name = ln[3:].strip().lower()
            parts[name] = ""
        elif name:
            parts[name] += ln.strip() + " "
    short = [n for n in ("Resumo", "Impacto", "Evidência", "Recomendação") if len(parts.get(n.lower(), "").strip()) < 40]
    return (True, "As quatro seções estão presentes. A validação confere a estrutura, não a qualidade do texto.") if not short else (False, f"Faltam ou estão curtas: {', '.join(short)}.")


C, A, L = Challenge, check_answer, check_lines
LABS: dict[str, Challenge] = {
    # Terminal Linux
    "primeiro": C("Primeiro contato", "Terminal Linux", 0, ("linux",), "Leia LEIA.txt e grave a palavra do dia em resposta.txt.", "A palavra exata em resposta.txt.", ("ls mostra os arquivos da pasta.", "cat LEIA.txt mostra o conteúdo.", "echo texto > arquivo grava o texto no arquivo."), "cat lê o arquivo e o sinal > envia a saída do echo para resposta.txt, criando o arquivo.", _s_first, A),
    "navegar": C("Caça ao tesouro", "Terminal Linux", 0, ("linux",), "Em algum lugar dentro de casa/ existe um tesouro.txt. Copie o conteúdo dele para resposta.txt.", "O conteúdo do tesouro em resposta.txt.", ("cd entra em uma pasta e cd .. volta.", "ls -R lista também o que há nas subpastas.", "find casa -name tesouro.txt mostra o caminho completo."), "find percorre as subpastas por você. Com o caminho em mãos, cp caminho resposta.txt resolve.", _s_walk, A),
    "oculto": C("O que não aparece", "Terminal Linux", 0, ("linux",), "Um arquivo da pasta mochila/ não aparece no ls comum. Grave o conteúdo dele em resposta.txt.", "O conteúdo do arquivo oculto.", ("No Linux, nomes que começam com ponto ficam ocultos.", "ls -a mostra todos.",), "O ponto inicial só esconde da listagem; não protege nada. ls -a revela.", _s_hidden, A),
    "organizar": C("Mesa arrumada", "Terminal Linux", 1, ("linux",), "Crie projeto/docs, projeto/src e projeto/logs e mova: .md para docs, .py para src e .log para logs.", "Todos os arquivos movidos, sem cópia sobrando.", ("mkdir -p cria a pasta e as que faltam no caminho.", "mv *.md destino/ move vários de uma vez."), "mkdir -p projeto/{docs,src,logs} e depois mv com um curinga para cada extensão.", _s_tidy, _c_tidy),
    "atalhos": C("Atalhos quebrados", "Terminal Linux", 2, ("linux",), "Em atalhos/ há links simbólicos. Liste em resposta.txt o nome dos que apontam para um alvo que não existe.", "Um nome por linha.", ("ls -l mostra para onde cada link aponta.", "find tem um teste para link quebrado: -xtype l."), "find atalhos -xtype l -printf '%f\\n' > resposta.txt. -xtype avalia o alvo do link, não o link.", _s_links, L),
    "encomenda": C("Caixa dentro da caixa", "Terminal Linux", 2, ("linux",), "Abra encomenda.tar.gz até achar a senha do cofre e grave só a senha em resposta.txt.", "A senha exata.", ("tar -xzf extrai um .tar.gz.", "Um arquivo .gz sozinho se lê com zcat.",), "tar -xzf encomenda.tar.gz e zcat caixa/bilhete.gz. tar junta arquivos; gzip comprime um só.", _s_nested, A),
    "suid": C("Privilégio esquecido", "Terminal Linux", 3, ("linux", "blue"), "inventario.txt lista binários do servidor e padrao.txt os que podem ter SUID. Liste os caminhos com SUID fora do padrão.", "Um caminho por linha.", ("O SUID aparece como s no lugar do x do dono: -rws.", "Separe o quinto campo das linhas com s na quarta posição.", "grep -vxFf padrao.txt remove as linhas idênticas às do padrão."), "Um binário com SUID roda com os poderes do dono. Um find com SUID de root, por exemplo, entrega o sistema (ATT&CK T1548.001).", _s_suid, L),
    # Texto e busca
    "contar": C("Quantos erros?", "Texto e busca", 0, ("bash", "linux"), "Conte quantas linhas de app.log têm a palavra ERRO e grave o número em resposta.txt.", "Só o número.", ("grep mostra as linhas que contêm um texto.", "grep -c conta em vez de mostrar."), "grep -c ERRO app.log > resposta.txt", _s_count, A),
    "distintos": C("Sem repetição", "Texto e busca", 1, ("bash",), "acessos.txt tem um nome por linha, com repetições. Quantas pessoas diferentes acessaram?", "Só o número.", ("uniq só junta repetições vizinhas.", "Ordene antes com sort.", "wc -l conta linhas."), "sort -u acessos.txt | wc -l. O pipe | passa a saída de um comando para o próximo.", _s_unique, A),
    "colunas": C("Coluna certa", "Texto e busca", 1, ("bash",), "Em pessoas.csv, liste os e-mails de quem é do setor TI.", "Um e-mail por linha.", ("cut -d, -f3 pega a terceira coluna.", "Cuidado: procurar só por TI pode achar outras linhas. Inclua as vírgulas."), "grep ',TI,' pessoas.csv | cut -d, -f3. Com awk: awk -F, '$2==\"TI\"{print $3}' pessoas.csv", _s_column, L),
    "comparar": C("Contas órfãs", "Texto e busca", 2, ("bash", "blue"), "Liste quem está em contas_ativas.txt mas não está em funcionarios.txt.", "Um nome por linha.", ("comm compara dois arquivos ordenados.", "comm -23 mostra só o que existe no primeiro."), "comm -23 <(sort contas_ativas.txt) <(sort funcionarios.txt). Conta ativa de quem já saiu é porta aberta.", _s_diff, L),
    "volume": C("Quem baixou tanto?", "Texto e busca", 3, ("bash", "blue"), "Em trafego.log, o último campo são bytes. Qual IP somou mais bytes, e quanto?", "IP e total, separados por espaço.", ("awk guarda somas em um vetor: s[$1] += $NF.", "No bloco END, percorra o vetor e imprima.", "sort -k2 -n ordena pela segunda coluna."), "awk '{s[$1]+=$NF} END{for(i in s) print i, s[i]}' trafego.log | sort -k2 -rn | head -1", _s_bytes, A),
    # Bash
    "ola": C("Olá, script", "Scripts em Bash", 0, ("bash",), "Crie ola.sh. Ele recebe um nome e imprime: Olá, NOME!", "Testado com nomes simples e compostos.", ("$1 é o primeiro argumento.", "echo \"Olá, $1!\""), "echo \"Olá, $1!\" já é um script. As aspas mantêm nomes com espaço inteiros.", _doc("Crie ola.sh.\n  bash ola.sh Ana   deve imprimir   Olá, Ana!"), _c_hello),
    "somar": C("Soma na entrada", "Scripts em Bash", 1, ("bash", "problemas"), "Crie soma.sh. Ele lê um número por linha da entrada padrão e imprime a soma.", "Testado com números novos.", ("while read n; do ...; done lê linha a linha.", "total=$((total + n)) faz a conta."), "total=0; while read -r n; do total=$((total + n)); done; echo \"$total\"", _doc("Crie soma.sh. Exemplo: printf '2\\n3\\n' | bash soma.sh   imprime   5"), _c_sum),
    "rodizio": C("Rodízio de logs", "Scripts em Bash", 3, ("bash", "problemas"), "Crie rotaciona.sh, que rotaciona app.log na pasta atual mantendo três cópias, conforme LEIA.txt.", "Testado com cinco rotações seguidas.", ("Comece pelo mais antigo: .2 vira .3 antes de .1 virar .2.", "Teste se o arquivo existe antes de mover.", "': > app.log' recria o arquivo vazio."), "for i in 2 1; do [ -e app.log.$i ] && mv app.log.$i app.log.$((i+1)); done; mv app.log app.log.1; : > app.log", _doc("A cada execução de rotaciona.sh, na pasta atual:\n  app.log.2 vira app.log.3 (o .3 anterior é descartado)\n  app.log.1 vira app.log.2\n  app.log vira app.log.1\n  um novo app.log vazio é criado\nNas primeiras execuções algumas cópias ainda não existem. Saia com código 0."), _c_rotate),
    # Python
    "dobro": C("Primeiro programa", "Python", 0, ("python",), "Crie dobro.py. Ele lê um número inteiro da entrada e imprime o dobro.", "Testado com um número novo.", ("input() lê uma linha como texto.", "int(texto) converte para número."), "print(int(input()) * 2). Sem o int, o Python repetiria o texto em vez de multiplicar.", _doc("Crie dobro.py. Exemplo: echo 21 | python3 dobro.py   imprime   42"), _c_double),
    "medidas": C("Mínimo, máximo e média", "Python", 1, ("python",), "Crie medidas.py. Ele lê um inteiro por linha e imprime mínimo, máximo e média com duas casas.", "Testado com números novos.", ("sys.stdin pode ser percorrido linha a linha.", "min, max, sum e len resolvem as contas.", "f'{x:.2f}' formata com duas casas."), "v = [int(x) for x in sys.stdin]; print(min(v), max(v), f'{sum(v)/len(v):.2f}')", _doc("Crie medidas.py. Exemplo: para 2, 4 e 9 (um por linha) imprime   2 9 5.00"), _c_stats),
    "json": C("Inventário em JSON", "Python", 2, ("python", "problemas"), "Crie ssh_abertos.py, que lê um inventário em JSON e lista os hosts com a porta 22, conforme LEIA.txt.", "Testado com um inventário novo.", ("json.load(sys.stdin) lê a entrada inteira.", "Um host pode vir sem a chave portas: use .get.",), "for h in sorted(x['host'] for x in json.load(sys.stdin) if 22 in x.get('portas', [])): print(h)", _doc('Crie ssh_abertos.py. A entrada padrão é uma lista JSON:\n  [{"host": "192.0.2.5", "portas": [22, 80]}, {"host": "192.0.2.9"}]\nImprima, em ordem alfabética, um host por linha com a porta 22. A chave portas pode faltar.'), _c_json),
    "janela": C("Detector de insistência", "Python", 3, ("python", "blue", "problemas"), "Crie detector.py, que aponta IPs com cinco ou mais eventos em qualquer janela de 60 segundos, conforme LEIA.txt.", "Testado com três comportamentos diferentes.", ("Agrupe os horários por IP e ordene.", "Compare cada horário com o quarto seguinte.", "Se t[i+4] - t[i] <= 60, há cinco eventos na janela."), "Agrupar por minuto do relógio perde ataques que cruzam a virada. Por isso a janela precisa deslizar.", _doc("Crie detector.py. A entrada tem linhas 'epoch ip', fora de ordem.\nImprima, em ordem alfabética, cada IP com 5 ou mais eventos dentro de 60 segundos\n(diferença entre o primeiro e o quinto menor ou igual a 60)."), _c_window),
    # Redes
    "portas": C("Portas de casa", "Redes", 0, ("redes",), "servicos.txt tem quatro serviços. Grave a porta padrão de cada um, na mesma ordem, separadas por espaço.", "Quatro números em uma linha.", ("Uma porta identifica o serviço dentro do computador.", "HTTP usa 80, HTTPS 443, SSH 22, DNS 53, FTP 21.", "SMTP usa 25, SMB 445, RDP 3389 e MySQL 3306."), "Portas até 1023 são reservadas a serviços conhecidos. Reconhecê-las de cabeça acelera a leitura de qualquer varredura.", _s_ports, A),
    "privados": C("Dentro ou fora?", "Redes", 1, ("redes",), "Em enderecos.txt, liste os endereços IPv4 privados.", "Um endereço por linha.", ("São três faixas: 10.0.0.0/8, 172.16.0.0/12 e 192.168.0.0/16.", "A faixa 172 privada vai só de 172.16 a 172.31."), "Endereços privados não circulam na internet. A pegadinha comum é a faixa 172.16 a 172.31.", _s_private, L),
    "rota": C("Caminho mais específico", "Redes", 2, ("redes",), "Pelas rotas em rotas.txt, qual gateway atende o endereço em destino.txt?", "O IP do gateway.", ("Mais de uma rota pode servir.", "Vence a de prefixo mais longo."), "O roteador escolhe o prefixo mais específico (/24 antes de /16, /8 e da rota padrão /0).", _s_route, A),
    "captura": C("Batendo em todas as portas", "Redes", 3, ("redes", "blue"), "Em captura.txt, descubra o IP que está varrendo portas.", "O IP de origem.", ("Uma varredura toca muitas portas diferentes.", "O IP mais barulhento pode estar só usando o site.", "Conte portas de destino distintas por origem."), "Volume não é varredura: o que denuncia é a variedade de portas com SYN (ATT&CK T1046).", _s_scan, A),
    "subredes": C("Fatiando a rede", "Redes", 3, ("redes",), "Leia enunciado.txt e divida a rede em três sub-redes do menor tamanho possível.", "Três CIDRs, um por linha.", ("Cada sub-rede perde dois endereços: rede e broadcast.", "Escolha a menor potência de 2 que comporte hosts + 2.", "Comece pela maior e siga de onde a anterior parou."), "Alocar da maior para a menor evita buracos: /25 (126 hosts), /26 (62) e /27 (30).", _s_vlsm, L),
    # Web
    "url": C("Anatomia de uma URL", "Segurança Web", 0, ("web", "protocolos"), "Em url.txt, identifique o host e a porta.", "host e porta, separados por espaço.", ("A ordem é esquema://host:porta/caminho?parâmetros#fragmento.", "O número depois dos dois-pontos do host é a porta."), "Sem porta explícita valeria a do esquema: 443 no HTTPS. Aqui ela foi informada.", _s_url, A),
    "naoachou": C("Página que falta", "Segurança Web", 1, ("web", "bash"), "Em access.log, qual caminho mais respondeu 404?", "O caminho, com a barra inicial.", ("404 é o penúltimo campo da linha.", "Filtre os 404 e conte os caminhos repetidos."), "awk '$(NF-1)==404{print $6}' access.log | sort | uniq -c | sort -rn. Muitos 404 podem indicar link quebrado ou busca por arquivos.", _s_404, A),
    "cabecalhos": C("Cabeçalhos ausentes", "Segurança Web", 2, ("web",), "Em resposta.http, quais destes cabeçalhos faltam? Content-Security-Policy, Strict-Transport-Security, X-Content-Type-Options, Referrer-Policy.", "Um cabeçalho por linha, com o nome completo.", ("Os cabeçalhos ficam antes da linha em branco.", "Compare a lista do enunciado com o arquivo."), "CSP limita a origem de scripts, HSTS força HTTPS, nosniff impede adivinhação de tipo e Referrer-Policy controla o vazamento da URL.", _s_headers, L),
    "jwt": C("Por dentro do token", "Segurança Web", 3, ("web", "devsec"), "Decodifique o JWT de token.txt e informe o algoritmo (alg) e o papel do usuário.", "alg e papel, separados por espaço.", ("Um JWT tem três partes separadas por ponto.", "As duas primeiras são JSON em base64url.", "Se o base64 reclamar, complete com = até múltiplo de 4."), "O JWT comum é assinado, não cifrado: qualquer pessoa lê o conteúdo. E um servidor nunca deve aceitar alg none.", _s_jwt, A),
    "ataqueweb": C("Requisição maliciosa", "Segurança Web", 3, ("web", "blue"), "Em requisicoes.log há três ataques. Qual IP tentou injeção de SQL?", "O IP de origem.", ("Os parâmetros estão codificados: %27 é aspas simples e %20 é espaço.", "Nem todo select é ataque.", "UNION SELECT junta o resultado de outra tabela."), "Os outros dois eram travessia de diretório (../) e XSS (<script>). Consulta parametrizada elimina a injeção de SQL.", _s_attack, A),
    # Criptografia
    "base": C("Isto não é cifra", "Criptografia e codificação", 0, ("problemas",), "Decodifique o texto Base64 de mensagem.txt.", "O texto original.", ("Base64 usa letras, números, + e /, às vezes com = no fim.", "base64 -d decodifica."), "base64 -d mensagem.txt. Base64 é codificação, não segurança: não há chave nenhuma.", _s_b64, A),
    "integridade": C("Arquivo adulterado", "Criptografia e codificação", 1, ("linux", "blue"), "Um dos arquivos .conf foi alterado depois de gerado o SHA256SUMS. Qual?", "O nome do arquivo.", ("sha256sum -c confere uma lista.", "Procure a linha que falhou."), "sha256sum -c SHA256SUMS. Uma única letra alterada muda o hash inteiro.", _s_hash, A),
    "cesar": C("Mensagem de César", "Criptografia e codificação", 2, ("problemas",), "cifra.txt usa a cifra de César com deslocamento desconhecido. Qual é a última palavra do texto original?", "Só a palavra.", ("Cada letra anda um número fixo de posições.", "Só há 25 possibilidades: teste todas.", "tr troca um alfabeto por outro."), "Com 25 chaves, a força bruta é instantânea. O tamanho do espaço de chaves importa.", _s_caesar, A),
    "senhafraca": C("Auditoria de senhas", "Criptografia e codificação", 3, ("blue", "python"), "hashes.txt traz usuario:sal:sha256(sal+senha). Liste os usuários do laboratório cuja senha está em palavras.txt.", "Um usuário por linha.", ("Para cada usuário, calcule o hash de sal+palavra.", "hashlib.sha256((sal+palavra).encode()).hexdigest()", "Um usuário tem senha forte e não vai aparecer."), "O sal impede tabelas prontas, mas não salva senha fraca. Sistemas reais devem usar um algoritmo lento, como Argon2 ou bcrypt.", _s_weak, L),
    "xor": C("Chave de um byte", "Criptografia e codificação", 3, ("problemas", "python"), "cifrado.hex foi cifrado com XOR de um único byte. O texto original começa com KALYPS{ . Recupere-o inteiro.", "O texto completo, com as chaves.", ("XOR se desfaz com a mesma chave.", "primeiro byte cifrado XOR ord('K') = chave.", "bytes.fromhex converte o hexadecimal."), "Conhecer um trecho do original revela a chave: chave = cifrado XOR conhecido.", _s_xor, A),
    # Blue Team
    "falhas": C("Senhas erradas", "Blue Team e SOC", 0, ("blue",), "Quantas tentativas de senha falharam em auth.log?", "Só o número.", ("As falhas têm o texto Failed password.", "grep -c conta as linhas."), "grep -c 'Failed password' auth.log. Contar falhas é a base de quase todo alerta de força bruta.", _s_failcount, A),
    "sudolog": C("Quem leu o shadow?", "Blue Team e SOC", 1, ("blue", "linux"), "Em sudo.log, liste os usuários que acessaram o arquivo /etc/shadow.", "Um usuário por linha.", ("Procure por /etc/shadow no fim do comando.", "Há um caminho parecido que não conta.",), "grep '/etc/shadow$' sudo.log. O $ exige o fim da linha e evita o falso positivo.", _s_shadow, L),
    "farol": C("Batimento suspeito", "Blue Team e SOC", 2, ("soc", "redes"), "Em conexoes.txt, qual destino recebe contatos em intervalos regulares, como um programa automático?", "O IP de destino.", ("Pessoas navegam em rajadas; programas, em intervalos.", "Calcule a diferença entre horários seguidos por destino.", "Repare também em tamanhos quase iguais."), "Contato a cada 5 minutos, com tamanho constante, lembra um canal de comando e controle (ATT&CK T1071).", _s_beacon, A),
    "deteccao": C("Escreva a detecção", "Blue Team e SOC", 3, ("soc", "blue"), "Escreva em regra.txt uma expressão regular (grep -iE) que pegue PowerShell com comando codificado, sem alertar nos casos normais.", "Testada com casos novos, maliciosos e normais.", ("O parâmetro é -enc ou -EncodedCommand.", "Exija powershell antes e um espaço antes do hífen.", "Depois do parâmetro vem espaço e um bloco Base64."), "powershell.* -enc(odedcommand)? +[A-Za-z0-9+/=]{8,}. Boa detecção equilibra ataques perdidos e alarmes falsos (ATT&CK T1059.001).", _s_rule, _c_rule),
    # Forense
    "assinatura": C("Lobo em pele de cordeiro", "Forense", 0, ("forense", "linux"), "Todos os arquivos terminam em .txt, mas um é uma imagem PNG. Qual?", "O nome do arquivo.", ("A extensão é só um nome.", "O comando file olha o conteúdo."), "file * identifica pela assinatura nos primeiros bytes: \\x89PNG. Nunca confie na extensão.", _s_magic, A),
    "recente": C("Mexeram aqui", "Forense", 1, ("forense", "linux"), "Em evidencias/, qual arquivo teve o conteúdo modificado por último?", "O nome do arquivo.", ("ls tem uma opção para ordenar por data.", "ls -lt coloca o mais recente em cima."), "ls -t evidencias | head -1. Em caso real, trabalhe em cópia: abrir o original altera o horário de acesso.", _s_recent, A),
    "textos": C("O que o binário conta", "Forense", 2, ("forense",), "amostra.bin contém um endereço web. Qual é o domínio?", "Só o domínio, sem http:// nem caminho.", ("strings extrai textos legíveis de um binário.", "grep -a -o também funciona."), "strings amostra.bin | grep http. É um dos primeiros passos da análise estática, sem executar nada.", _s_strings, A),
    "carving": C("Foto com bagagem", "Forense", 3, ("forense", "problemas"), "Há um ZIP escondido depois do fim de foto.png. Grave em resposta.txt o texto guardado nele.", "O conteúdo de bilhete.txt.", ("O ZIP começa com os bytes PK.", "O índice do ZIP fica no fim, então há programas que o abrem mesmo com dados antes.", "python3 -m zipfile -e foto.png saida"), "O PNG termina em IEND e leitores ignoram o resto, por isso dá para esconder dados ali (ATT&CK T1027.003).", _s_carve, A),
    # Código seguro
    "segredo": C("Senha no código", "Código seguro", 0, ("devsec",), "Em qual linha de config.py há uma senha escrita diretamente no código?", "O número da linha.", ("grep -n mostra o número das linhas.", "Ler de variável de ambiente é o jeito certo; texto fixo, não."), "Segredo no código vai parar no Git e fica no histórico mesmo depois de apagado. Use variável de ambiente ou cofre.", _s_secret, A),
    "dependencias": C("Biblioteca vencida", "Código seguro", 2, ("devsec", "vuln"), "Compare dependencias.txt com corrigido_em.txt e liste os pacotes em versão anterior à corrigida.", "Um nome por linha.", ("Versão não se compara como texto: 1.9 vem antes de 1.10.", "sort -V ordena versões.", "Em Python, compare tuplas de inteiros."), "Comparar como texto diria que 1.9 é maior que 1.10 e deixaria passar uma versão vulnerável.", _s_deps, L),
    "travessia": C("Feche a passagem", "Código seguro", 3, ("devsec", "web", "python"), "servidor.py deixa ler arquivos fora de publico/. Corrija sem quebrar os arquivos legítimos.", "Dois acessos legítimos funcionam e quatro maliciosos falham com erro.", ("Resolva o caminho final com .resolve() antes de abrir.", "is_relative_to confere se ele está dentro da base.", "Comparar só o começo do texto deixaria passar publico_antigo."), "alvo = (BASE / nome).resolve(); se não alvo.is_relative_to(BASE.resolve()), encerre com erro. Bloquear '../' por texto é contornável.", _s_traversal, _c_traversal),
    # Configuração e nuvem
    "firewall": C("Porta para o mundo", "Configuração e nuvem", 0, ("engenharia", "redes"), "Em regras.txt, qual porta está liberada para qualquer origem?", "O número da porta.", ("0.0.0.0/0 significa qualquer endereço.", "Leia também a ação: permitir ou negar."), "0.0.0.0/0 abrange toda a internet. Só deveria aparecer em serviços realmente públicos.", _s_firewall, A),
    "conteiner": C("Contêiner exposto", "Configuração e nuvem", 1, ("cloud", "engenharia"), "Em docker-compose.yml, quais serviços publicam porta em todas as interfaces de rede?", "Um serviço por linha.", ("O formato é [ip:]porta_do_host:porta_do_contêiner.", "Sem IP, o Docker publica em todas as interfaces.",), "\"8080:80\" equivale a 0.0.0.0:8080. Para uso local, escreva 127.0.0.1:8080:80.", _s_compose, L),
    "bucket": C("Bucket público", "Configuração e nuvem", 2, ("cloud", "engenharia"), "politica.json libera um bucket para qualquer pessoa. Remova o acesso público sem tirar o da aplicação.", "JSON válido, sem acesso público e com a aplicação intacta.", ("Principal \"*\" quer dizer qualquer pessoa.", "Apague a instrução inteira e a vírgula que sobra."), "Bucket público por descuido é causa clássica de vazamento (ATT&CK T1530).", _s_bucket, _c_bucket),
    "menorpriv": C("Só o necessário", "Configuração e nuvem", 3, ("cloud", "engenharia"), "politica.json permite tudo em S3. Reescreva com o menor privilégio pedido em LEIA.txt.", "Uma ação e um recurso, exatos.", ("Troque s3:* pela única ação necessária.", "O ARN de objetos é arn:aws:s3:::bucket/pasta/*."), "Action s3:GetObject e Resource restrito à pasta. Se a credencial vazar, o estrago fica contido.", _s_iam, _c_iam),
    # Reconhecimento e pentest
    "lernmap": C("Lendo uma varredura", "Reconhecimento e pentest", 0, ("recon", "redes"), "varredura.txt é a saída de um nmap. Liste as portas abertas.", "Só o número, um por linha.", ("A coluna STATE diz o estado.", "closed e filtered não contam."), "open: há serviço ouvindo. closed: responde, mas sem serviço. filtered: algo descartou o pacote.", _s_nmap, L),
    "escopo": C("Dentro do contrato", "Reconhecimento e pentest", 1, ("pentest", "redes"), "Compare alvos.txt com escopo.txt e liste só os alvos que você está autorizado a testar.", "Um IP por linha.", ("Um /22 cobre quatro blocos /24 seguidos.", "Confira também a exclusão."), "Testar fora do escopo é crime, mesmo sem querer. Conferir alvos é sempre o primeiro passo.", _s_scope, L),
    "smb": C("Compartilhamento à vista", "Reconhecimento e pentest", 2, ("enum", "recon"), "rede.gnmap é uma saída do nmap -oG. Liste os hosts com a porta 445 aberta.", "Um IP por linha.", ("Cada linha é um host.", "Procure ' 445/open', com o espaço antes.", "awk '{print $2}' pega o IP."), "grep ' 445/open' rede.gnmap | awk '{print $2}'. O espaço evita confundir com outras portas.", _s_smb, L),
    "gemeo": C("Gêmeo malvado", "Reconhecimento e pentest", 2, ("wireless", "blue"), "Em redes.txt, um ponto de acesso imita a rede do laboratório. Qual é o BSSID dele?", "O endereço MAC.", ("Compare redes de mesmo nome.", "Repare na segurança e na potência do sinal."), "Mesmo SSID, porém aberta e com sinal mais forte: atrai conexões automáticas (ATT&CK T1557.004).", _s_wifi, A),
    "prioridade": C("O que corrigir primeiro", "Reconhecimento e pentest", 2, ("vuln", "soc"), "Pela regra de LEIA.txt, qual achado de achados.json vem primeiro?", "O identificador do achado.", ("Aplique os critérios na ordem.", "O maior CVSS nem sempre vence."), "Uma falha 8,1 explorada e exposta é mais urgente que uma 9,8 interna que ninguém explora.", _s_cvss, A),
    "grupos": C("Administradores escondidos", "Reconhecimento e pentest", 3, ("ad", "enum"), "grupos.txt mostra grupos do Active Directory; @ indica um grupo dentro de outro. Quem tem, na prática, poder de Domain Admins?", "Um usuário por linha.", ("Comece por Domain Admins e siga cada @.", "Um grupo aninhado pode conter outro."), "O aninhamento concede privilégio sem aparecer no grupo principal. É o que ferramentas de mapeamento de AD procuram.", _s_groups, L),
    "kerberos": C("Coleção de tíquetes", "Reconhecimento e pentest", 3, ("ad", "soc"), "Em eventos.txt, qual conta pediu tíquetes com cifra fraca (0x17) para muitos serviços diferentes?", "O nome da conta.", ("O evento 4769 registra pedido de tíquete de serviço.", "Conte serviços distintos, não eventos."), "Muitos serviços distintos em RC4 (0x17) sugerem Kerberoasting (ATT&CK T1558.003). Repetir um só serviço legado é outro caso.", _s_kerberos, A),
    "relatorio": C("Escreva o achado", "Reconhecimento e pentest", 1, ("docs", "pentest"), "Documente em achado.md a falha descrita em LEIA.txt, com as quatro seções pedidas.", "As quatro seções preenchidas.", ("Comece cada seção com '## Nome'.", "Impacto diz o que alguém conseguiria fazer; Recomendação, como corrigir."), "Um achado sem impacto claro não é corrigido. O relatório é a entrega do pentest.", _s_report, _c_report),
}
