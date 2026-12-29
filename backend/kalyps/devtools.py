"""Tool Forge e Secure Code Reviewer."""

import ast
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any

from . import paths
from .sanitize import anonymize_home, redact

# id -> (nome, descrição, import extra, corpo de analyze(path))
TEMPLATES: dict[str, tuple[str, str, str, str]] = {
    "logs": ("Analisador de logs", "Conta falhas de autenticação por origem.", "import re\nfrom collections import Counter", '''    pattern = re.compile(r"Failed password .* from (\\S+)")
    counts = Counter(m[1] for line in path.read_text(errors="replace").splitlines() if (m := pattern.search(line)))
    return [f"{n} {ip}" for ip, n in counts.most_common()]'''),
    "pcap": ("Analisador de arquivos PCAP", "Resume uma captura pcap clássica: pacotes e bytes.", "import struct", '''    data = path.read_bytes()
    order = {b"\\xd4\\xc3\\xb2\\xa1": "<", b"\\xa1\\xb2\\xc3\\xd4": ">"}.get(data[:4])
    if order is None:
        raise ValueError("formato não suportado: use pcap clássico")
    offset, packets, size = 24, 0, 0
    while offset + 16 <= len(data):
        length = struct.unpack_from(order + "I", data, offset + 8)[0]
        packets, size, offset = packets + 1, size + length, offset + 16 + length
    return [f"pacotes: {packets}", f"bytes: {size}"]'''),
    "integridade": ("Verificador de integridade", "Calcula o SHA-256 de cada arquivo de um diretório.", "import hashlib", '''    files = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
    return [f"{hashlib.sha256(f.read_bytes()).hexdigest()}  {f}" for f in files]'''),
    "processos": ("Monitor de processos", "Lista processos cujo executável está em um diretório (padrão de uso: /tmp).", "import os", '''    found = []
    for proc in Path("/proc").glob("[0-9]*"):
        try:
            exe = os.readlink(proc / "exe")
        except OSError:
            continue
        if exe.startswith(str(path)):
            found.append(f"{proc.name} {exe}")
    return found'''),
    "inventario": ("Inventário de software", "Lista pacotes de um arquivo dpkg status (ex.: /var/lib/dpkg/status).", "import re", '''    blocks = path.read_text(errors="replace").split("\\n\\n")
    out = []
    for block in blocks:
        fields = dict(re.findall(r"^(Package|Version): (.+)$", block, re.M))
        if len(fields) == 2:
            out.append(f"{fields['Package']} {fields['Version']}")
    return out'''),
    "configuracoes": ("Analisador de configurações", "Aponta diretivas arriscadas em um sshd_config.", "", '''    risky = {"permitrootlogin": "yes", "passwordauthentication": "yes", "permitemptypasswords": "yes", "x11forwarding": "yes"}
    out = []
    for number, line in enumerate(path.read_text().splitlines(), 1):
        parts = line.split("#")[0].split()
        if len(parts) > 1 and risky.get(parts[0].lower()) == parts[1].lower():
            out.append(f"linha {number}: {' '.join(parts)}")
    return out'''),
    "relatorios": ("Gerador de relatórios", "Transforma um JSON de achados em Markdown.", "import json", '''    out = ["# Relatório", ""]
    for item in json.loads(path.read_text()):
        out += [f"## {item['titulo']}", "", f"Severidade: {item['severidade']}", "", item["descricao"], ""]
    return out'''),
    "tls": ("Verificador de certificados TLS", "Mostra a validade de um certificado PEM.", "import subprocess", '''    result = subprocess.run(["openssl", "x509", "-in", str(path), "-noout", "-subject", "-enddate"], capture_output=True, text=True, check=True)
    return result.stdout.splitlines()'''),
    "eventos": ("Classificador de eventos de segurança", "Atribui severidade a linhas de log por regras.", "import re", '''    rules = [("alta", r"accepted password for root|useradd"), ("media", r"failed password|authentication failure"), ("baixa", r"sudo")]
    out = []
    for line in path.read_text(errors="replace").splitlines():
        for severity, pattern in rules:
            if re.search(pattern, line, re.I):
                out.append(f"{severity}: {line}")
                break
    return out'''),
}


def forge(name: str, template: str, parent: str = "", git: bool = True, venv: bool = False) -> dict[str, Any]:
    if not re.match(r"^[a-z][a-z0-9-]{1,40}$", name):
        raise ValueError("Use um nome com letras minúsculas, números e hífens.")
    if template not in TEMPLATES:
        raise LookupError("Modelo inexistente.")
    base = Path(parent).expanduser() if parent else paths.documents() / "Projetos"
    root = base / name
    if root.exists():
        raise ValueError(f"{root} já existe.")
    title, desc, extra, body = TEMPLATES[template]
    pkg = name.replace("-", "_")
    files = {
        "README.md": f"# {name}\n\n{desc}\n\n## Uso\n\n```bash\npython3 -m {pkg} CAMINHO\n```\n\n## Testes\n\n```bash\npython3 -m pytest\n```\n",
        "pyproject.toml": f'[build-system]\nrequires = ["setuptools>=69"]\nbuild-backend = "setuptools.build_meta"\n\n[project]\nname = "{name}"\nversion = "0.1.0"\ndescription = "{desc}"\nrequires-python = ">=3.11"\n\n[project.scripts]\n{name} = "{pkg}.__main__:main"\n\n[tool.setuptools]\npackages = ["{pkg}"]\n\n[tool.pytest.ini_options]\npythonpath = ["."]\n',
        ".gitignore": "__pycache__/\n.venv/\n.env\n*.egg-info/\n",
        f"{pkg}/__init__.py": f'"""{title}."""\n\n__version__ = "0.1.0"\n',
        f"{pkg}/core.py": f'"""{desc}"""\n\n{extra + chr(10) if extra else ""}from pathlib import Path\n\n\ndef analyze(path: Path) -> list[str]:\n{body}\n',
        f"{pkg}/__main__.py": f'"""Linha de comando de {name}."""\n\nimport argparse\nimport sys\nfrom pathlib import Path\n\nfrom {pkg}.core import analyze\n\n\ndef main() -> int:\n    parser = argparse.ArgumentParser(prog="{name}", description="{desc}")\n    parser.add_argument("path", type=Path, help="arquivo ou diretório a analisar")\n    args = parser.parse_args()\n    try:\n        print("\\n".join(analyze(args.path)))\n    except (OSError, ValueError) as exc:\n        print(f"erro: {{exc}}", file=sys.stderr)\n        return 1\n    return 0\n\n\nif __name__ == "__main__":\n    raise SystemExit(main())\n',
        "tests/test_core.py": _forge_test(template, pkg),
    }
    for rel, content in files.items():
        f = root / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(content, encoding="utf-8")
    notes = []
    if git and shutil.which("git"):
        r = subprocess.run(["git", "init", "-q", "-b", "main", str(root)], capture_output=True, text=True)
        notes.append("Repositório Git iniciado." if r.returncode == 0 else f"git init falhou: {r.stderr.strip()[:200]}")
    if venv:
        r = subprocess.run([shutil.which("python3") or sys.executable, "-m", "venv", str(root / ".venv")], capture_output=True, text=True, timeout=120)
        notes.append("Ambiente virtual criado em .venv." if r.returncode == 0 else f"venv falhou: {r.stderr.strip()[:200]}")
    return {"path": str(root), "files": sorted(files), "notes": notes}


def _forge_test(template: str, pkg: str) -> str:
    cases = {
        "logs": ('"Failed password for root from 10.0.0.1 port 1 ssh2\\n"', '["1 10.0.0.1"]'),
        "configuracoes": ('"PermitRootLogin yes\\n"', '["linha 1: PermitRootLogin yes"]'),
        "eventos": ('"Failed password for a\\n"', '["media: Failed password for a"]'),
        "inventario": ('"Package: bash\\nVersion: 5\\n"', '["bash 5"]'),
        "relatorios": ("""'[{"titulo": "A", "severidade": "alta", "descricao": "B"}]'""", '["# Relatório", "", "## A", "", "Severidade: alta", "", "B", ""]'),
    }
    if template in cases:
        text, want = cases[template]
        return f"from {pkg}.core import analyze\n\n\ndef test_analyze(tmp_path):\n    f = tmp_path / \"entrada\"\n    f.write_text({text})\n    assert analyze(f) == {want}\n"
    if template == "integridade":
        return f"import hashlib\n\nfrom {pkg}.core import analyze\n\n\ndef test_analyze(tmp_path):\n    f = tmp_path / \"a\"\n    f.write_bytes(b\"abc\")\n    assert analyze(tmp_path)[0].startswith(hashlib.sha256(b\"abc\").hexdigest())\n"
    if template == "pcap":
        return f"import struct\n\nfrom {pkg}.core import analyze\n\n\ndef test_analyze(tmp_path):\n    f = tmp_path / \"a.pcap\"\n    f.write_bytes(b\"\\xd4\\xc3\\xb2\\xa1\" + b\"\\0\" * 20 + struct.pack(\"<IIII\", 0, 0, 3, 3) + b\"abc\")\n    assert analyze(f) == [\"pacotes: 1\", \"bytes: 3\"]\n"
    if template == "processos":
        return f"import os\nfrom pathlib import Path\n\nfrom {pkg}.core import analyze\n\n\ndef test_analyze():\n    exe = Path(os.readlink(\"/proc/self/exe\"))\n    assert any(line.startswith(f\"{{os.getpid()}} \") for line in analyze(exe.parent))\n"
    return f"import subprocess\n\nfrom {pkg}.core import analyze\n\n\ndef test_analyze(tmp_path):\n    cert = tmp_path / \"c.pem\"\n    subprocess.run([\"openssl\", \"req\", \"-x509\", \"-newkey\", \"rsa:2048\", \"-nodes\", \"-keyout\", str(tmp_path / \"k\"), \"-out\", str(cert), \"-subj\", \"/CN=lab.test\", \"-days\", \"1\"], check=True, capture_output=True)\n    assert \"lab.test\" in analyze(cert)[0]\n"


def project_stats(path: str) -> dict[str, Any]:
    root = Path(path).expanduser()
    if not root.is_dir():
        return {"exists": False}
    langs: dict[str, int] = {}
    for i, f in enumerate(_walk(root)):
        if i > 3000:
            break
        if f.suffix in _LANG:
            langs[_LANG[f.suffix]] = langs.get(_LANG[f.suffix], 0) + f.read_text(errors="replace").count("\n")
    commits = subprocess.run(["git", "-C", str(root), "rev-list", "--count", "HEAD"], capture_output=True, text=True) if (root / ".git").exists() else None
    return {"exists": True, "lines": langs, "commits": int(commits.stdout) if commits and commits.returncode == 0 else 0, "tests": any(root.glob("**/test_*.py"))}


_LANG = {".py": "Python", ".sh": "Bash", ".go": "Go", ".rs": "Rust", ".c": "C", ".sql": "SQL", ".js": "JavaScript", ".ts": "TypeScript"}
_SKIP = {".git", ".venv", "venv", "node_modules", "__pycache__", "dist", "build", "target"}


def _walk(root: Path) -> Any:
    if root.is_file():
        yield root
        return
    for d, dirs, names in os.walk(root):
        dirs[:] = [x for x in dirs if x not in _SKIP]
        for n in names:
            f = Path(d) / n
            if not f.is_symlink() and f.is_file() and f.stat().st_size < 1_000_000:
                yield f


# regra local -> (título, por que importa, correção, conceito)
_RULES: dict[str, tuple[str, str, str, str]] = {
    "shell": ("Comando executado por shell", "Entrada externa pode virar comando no sistema.", "Passe uma lista de argumentos e remova shell=True.", "injecao-comando"),
    "eval": ("Execução dinâmica de código", "eval e exec executam qualquer código recebido.", "Use ast.literal_eval ou um analisador específico.", "validacao-entrada"),
    "sql": ("SQL montado com texto", "A entrada pode alterar a consulta.", "Use parâmetros (?) no execute.", "sqli"),
    "pickle": ("Desserialização insegura", "pickle executa código ao carregar dados não confiáveis.", "Prefira JSON.", "validacao-entrada"),
    "yaml": ("yaml.load sem carregador seguro", "Pode instanciar objetos arbitrários.", "Use yaml.safe_load.", "validacao-entrada"),
    "except": ("except genérico", "Esconde defeitos e captura interrupções.", "Capture a exceção específica.", "excecoes"),
    "tls": ("Verificação TLS desativada", "Permite interceptação da conexão.", "Remova verify=False e configure a autoridade correta.", "tls"),
    "hash": ("Hash fraco", "MD5 e SHA-1 não resistem a colisões; para senhas use algoritmo próprio.", "Use SHA-256, ou scrypt/argon2 para senhas.", "criptografia-assimetrica"),
    "segredo": ("Possível segredo no código", "Quem lê o repositório obtém acesso.", "Revogue o segredo e use variável de ambiente ou keyring.", "gestao-segredos"),
    "sintaxe": ("Erro de sintaxe", "O arquivo não pode ser executado.", "Corrija a linha indicada.", "depuracao"),
    "complexa": ("Função muito complexa", "Muitos caminhos dificultam testar e revisar.", "Divida em funções menores.", "depuracao"),
}


def _finding(tool: str, rule: str, file: str, line: int, severity: str, message: str = "") -> dict[str, Any]:
    title, why, fix, concept = _RULES[rule]
    return {"tool": tool, "rule": rule, "file": file, "line": line, "severity": severity, "title": title, "message": redact(message)[:400], "why": why, "fix": fix, "concept": concept}


def _dotted(n: ast.AST) -> str:
    return f"{_dotted(n.value)}.{n.attr}" if isinstance(n, ast.Attribute) else n.id if isinstance(n, ast.Name) else ""


def analyze_python(source: str, name: str) -> list[dict[str, Any]]:
    try:
        tree = ast.parse(source)
    except (SyntaxError, ValueError) as exc:
        return [_finding("kalyps", "sintaxe", name, getattr(exc, "lineno", 1) or 1, "alta", str(exc))]
    out = []
    for n in ast.walk(tree):
        line = getattr(n, "lineno", 1)
        if isinstance(n, ast.Call):
            fn = _dotted(n.func)
            kw = {k.arg: k.value for k in n.keywords}
            if fn in ("os.system", "os.popen") or (isinstance(kw.get("shell"), ast.Constant) and kw["shell"].value is True):  # type: ignore[attr-defined]
                out.append(_finding("kalyps", "shell", name, line, "alta", fn))
            if fn in ("eval", "exec"):
                out.append(_finding("kalyps", "eval", name, line, "alta", fn))
            if fn.split(".")[-1] in ("execute", "executemany", "executescript") and n.args and (isinstance(n.args[0], ast.JoinedStr) or isinstance(n.args[0], ast.BinOp) or (isinstance(n.args[0], ast.Call) and _dotted(n.args[0].func).endswith("format"))):
                out.append(_finding("kalyps", "sql", name, line, "alta", fn))
            if fn in ("pickle.load", "pickle.loads"):
                out.append(_finding("kalyps", "pickle", name, line, "media", fn))
            if fn == "yaml.load" and "Safe" not in ast.dump(n):
                out.append(_finding("kalyps", "yaml", name, line, "media", fn))
            if isinstance(kw.get("verify"), ast.Constant) and kw["verify"].value is False:  # type: ignore[attr-defined]
                out.append(_finding("kalyps", "tls", name, line, "alta", fn))
            if fn in ("hashlib.md5", "hashlib.sha1"):
                out.append(_finding("kalyps", "hash", name, line, "baixa", fn))
        elif isinstance(n, ast.ExceptHandler) and n.type is None:
            out.append(_finding("kalyps", "except", name, line, "baixa"))
        elif isinstance(n, ast.FunctionDef | ast.AsyncFunctionDef):
            branches = sum(isinstance(x, ast.If | ast.For | ast.While | ast.ExceptHandler | ast.BoolOp | ast.IfExp | ast.comprehension) for x in ast.walk(n))
            if branches > 15:
                out.append(_finding("kalyps", "complexa", name, line, "baixa", f"{n.name}: {branches} desvios"))
    return out


def analyze_text(source: str, name: str) -> list[dict[str, Any]]:
    out = analyze_python(source, name) if name.endswith(".py") else []
    for i, ln in enumerate(source.splitlines(), 1):
        if re.search(r"-----BEGIN [A-Z ]*PRIVATE KEY|\b(?:gh[pousr]_\w{30,}|AKIA[A-Z0-9]{16}|nvapi-[\w-]{20,}|sk-[\w-]{20,})|(?:password|senha|secret|api_?key|token)\s*=\s*[\"'][^\"'\s{}$]{8,}[\"']", ln, re.I):
            out.append(_finding("kalyps", "segredo", name, i, "alta"))
    return out


SCANNERS = {"bandit": "pipx install bandit", "ruff": "pipx install ruff", "shellcheck": "apt install shellcheck", "semgrep": "pipx install semgrep", "gitleaks": "apt install gitleaks", "trivy": "consulte trivy.dev", "pip-audit": "pipx install pip-audit"}


def _json(args: list[str], cwd: Path, timeout: int = 180) -> tuple[Any, str | None]:
    try:
        r = subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout, cwd=cwd, stdin=subprocess.DEVNULL)
        return json.loads(r.stdout or "null"), None
    except subprocess.TimeoutExpired:
        return None, "tempo esgotado"
    except (OSError, ValueError) as exc:
        return None, f"saída não reconhecida ({type(exc).__name__})"


def review(path: str, offline: bool = False) -> dict[str, Any]:
    root = Path(path).expanduser().resolve()
    if not root.exists():
        raise LookupError("Caminho inexistente.")
    cwd = root if root.is_dir() else root.parent
    found: list[dict[str, Any]] = []
    scanned = 0
    for f in _walk(root):
        if f.suffix in _LANG or f.suffix in (".json", ".yml", ".yaml", ".toml", ".env", ".ini", ".cfg"):
            scanned += 1
            found += analyze_text(f.read_text(errors="replace"), str(f.relative_to(cwd)))
            if scanned >= 2000:
                break

    def ext(tool: str, rule: str, file: str, line: int, sev: str, msg: str, concept: str = "depuracao") -> None:
        found.append({"tool": tool, "rule": rule, "file": anonymize_home(file), "line": line or 1, "severity": sev, "title": f"{tool} {rule}", "message": redact(msg)[:400],
                      "why": "Mensagem original da ferramenta, em inglês.", "fix": "Consulte a documentação da regra indicada.", "concept": concept})

    sev = {"HIGH": "alta", "CRITICAL": "critica", "MEDIUM": "media", "LOW": "baixa", "ERROR": "alta", "WARNING": "media", "INFO": "baixa", "error": "alta", "warning": "media"}
    status: dict[str, str] = {}
    target = str(root)
    shells = [str(f) for f in _walk(root) if f.suffix in (".sh", ".bash")][:200]
    for tool in SCANNERS:
        if not shutil.which(tool):
            status[tool] = f"não instalado ({SCANNERS[tool]})"
            continue
        if offline and tool in ("semgrep", "trivy", "pip-audit"):
            status[tool] = "ignorado no modo offline"
            continue
        err: str | None = None
        if tool == "bandit":
            d, err = _json(["bandit", "-q", "-f", "json", "-r", target], cwd)
            for x in (d or {}).get("results", []):
                ext(tool, x["test_id"], x["filename"], x["line_number"], sev.get(x["issue_severity"], "media"), x["issue_text"])
        elif tool == "ruff":
            d, err = _json(["ruff", "check", "--output-format", "json", "--exit-zero", target], cwd)
            for x in d or []:
                ext(tool, x.get("code") or "sintaxe", x["filename"], x["location"]["row"], "baixa", x["message"])
        elif tool == "shellcheck":
            if shells:
                d, err = _json(["shellcheck", "-f", "json", *shells], cwd)
                for x in d or []:
                    ext(tool, f"SC{x['code']}", x["file"], x["line"], sev.get(x["level"], "baixa"), x["message"], "quoting")
        elif tool == "semgrep":
            d, err = _json(["semgrep", "scan", "--config", "p/default", "--metrics", "off", "--json", "-q", target], cwd)
            for x in (d or {}).get("results", []):
                ext(tool, x["check_id"].split(".")[-1], x["path"], x["start"]["line"], sev.get(x["extra"]["severity"], "media"), x["extra"]["message"], "validacao-entrada")
        elif tool == "gitleaks":
            d, err = _json(["gitleaks", "dir", target, "--report-format", "json", "--report-path", "/dev/stdout", "--redact", "--no-banner", "-l", "error"], cwd)
            for x in d or []:
                ext(tool, x["RuleID"], x["File"], x["StartLine"], "alta", x["Description"], "gestao-segredos")
        elif tool == "trivy":
            d, err = _json(["trivy", "fs", "-q", "-f", "json", "--scanners", "vuln,misconfig", target], cwd)
            for res in (d or {}).get("Results") or []:
                for x in res.get("Vulnerabilities") or []:
                    ext(tool, x["VulnerabilityID"], res["Target"], 1, sev.get(x["Severity"], "media"), f"{x['PkgName']} {x['InstalledVersion']}: {x.get('Title', '')}", "cve")
        else:
            req = cwd / "requirements.txt"
            if req.exists():
                d, err = _json(["pip-audit", "-f", "json", "-r", str(req)], cwd)
                for dep in (d or {}).get("dependencies", []):
                    for x in dep.get("vulns", []):
                        ext(tool, x["id"], "requirements.txt", 1, "alta", f"{dep['name']} {dep.get('version')}: corrigido em {', '.join(x['fix_versions']) or 'nenhuma versão'}", "cadeia-suprimentos")
        status[tool] = f"falhou: {err}" if err else "executado"
    order = ["critica", "alta", "media", "baixa"]
    found.sort(key=lambda f: (order.index(f["severity"]), f["file"], f["line"]))
    return {"path": anonymize_home(str(root)), "files": scanned, "findings": found[:500], "total": len(found), "tools": {"kalyps": "executado", **status}}
