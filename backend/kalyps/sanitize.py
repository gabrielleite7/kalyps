"""Redação de segredos. Executada antes de qualquer persistência, log ou envio à IA.

A regra é preferir o falso positivo: esconder algo inofensivo custa pouco,
gravar uma senha custa muito.
"""

import os
import re

MASK = "[REDIGIDO]"

_KEYWORD = (
    r"(?:[\w-]*(?:pass(?:word|wd|phrase)?|senha|secret|segredo|token|api[_-]?key|apikey|access[_-]?key|"
    r"private[_-]?key|credential|auth(?:orization)?|cookie|session[_-]?id|bearer|client[_-]?secret)[\w-]*|\w+_pwd|pwd(?=\s*[=:]\s*[^/~\s]))"
)
_VALUE = r"""(?:"(?:\\.|[^"\\])*"|'[^']*'|[^\s"'&|;<>]+)"""

_RULES: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----.*?(?:-----END [A-Z0-9 ]*PRIVATE KEY-----|\Z)", re.S), MASK),
    # tokens de formato conhecido
    (re.compile(r"\beyJ[\w-]{8,}\.[\w-]{8,}(?:\.[\w-]*)?"), MASK),
    (re.compile(r"\b(?:gh[pousr]_\w{20,}|github_pat_\w{20,}|glpat-[\w-]{16,}|sk-[\w-]{16,}|nvapi-[\w-]{16,}|"
                r"xox[abeoprs]-[\w-]{10,}|A(?:KIA|SIA)[A-Z0-9]{16}|AIza[\w-]{30,}|hf_\w{20,}|npm_\w{30,}|"
                r"dop_v1_\w{30,}|SG\.[\w-]{16,}\.[\w-]{16,})"), MASK),
    # usuario:senha em URLs
    (re.compile(r"(\b[a-z][a-z0-9+.-]*://)[^\s/@:]*:[^\s/@]*@", re.I), rf"\1{MASK}@"),
    # cabeçalhos HTTP
    (re.compile(r"((?:proxy-)?authorization\s*:\s*(?:basic|bearer|digest|token|negotiate|ntlm)?\s*)[^\"'\r\n]+", re.I), rf"\1{MASK}"),
    (re.compile(r"((?:set-)?cookie\s*:\s*)[^\"'\r\n]+", re.I), rf"\1{MASK}"),
    (re.compile(rf"(\bx-[\w-]*(?:key|token|auth|secret)[\w-]*\s*:\s*)[^\"'\r\n]+", re.I), rf"\1{MASK}"),
    (re.compile(r"(\bbearer\s+)[\w.~+/=-]{8,}", re.I), rf"\1{MASK}"),
    # --password valor, --token=valor
    (re.compile(rf"(--?{_KEYWORD}(?:\s*=\s*|\s+))(?!-){_VALUE}", re.I), rf"\1{MASK}"),
    # aws configure set aws_secret_access_key valor
    (re.compile(rf"(\b\w+[_-](?:key|secret|token|password|passwd)\s+)(?![-|;&]){_VALUE}", re.I), rf"\1{MASK}"),
    # CHAVE=valor, "chave": "valor"
    (re.compile(rf"(\b{_KEYWORD}[\"']?\s*[=:]\s*){_VALUE}", re.I), rf"\1{MASK}"),
]

# Parâmetros curtos cujo significado de "senha" depende da ferramenta.
_TOOL_FLAGS: dict[str, str] = {
    "mysql": "p", "mysqldump": "p", "mariadb": "p", "mysqladmin": "p", "sshpass": "p", "curl": "uU",
    "hydra": "lp", "medusa": "up", "ncrack": "", "crackmapexec": "pH", "netexec": "pH", "nxc": "pH",
    "smbclient": "UA", "smbmap": "p", "rpcclient": "U", "evil-winrm": "pH", "ldapsearch": "w", "ldapmodify": "w",
    "xfreerdp": "", "rdesktop": "p", "docker": "p", "7z": "p", "zip": "P", "unzip": "P",
    "kinit": "", "bloodhound-python": "p", "aircrack-ng": "", "psql": "", "redis-cli": "a", "mosquitto_pub": "P",
    "mosquitto_sub": "P", "snmpwalk": "cAX", "snmpget": "cAX", "ipmitool": "P", "wpscan": "",
}
_ARGS = r"""(?:"(?:\\.|[^"\\])*"|'[^']*'|[^|;&"'])*"""
_ATTACHED_ONLY = {"mysql", "mysqldump", "mariadb", "mysqladmin", "7z"}
_STDIN_SECRET = re.compile(
    rf"(\b(?:echo|printf|print)\b\s+(?:-\w+\s+)*)({_VALUE}(?:\s+{_VALUE})*)(?=\s*\|\s*(?:sudo\b[^|]*-\w*S|\S*passwd|"
    r"[^|]*(?:--password-stdin|chpasswd|cryptsetup|gpg|openssl|kinit|smbpasswd)))")
_IMPACKET = re.compile(r"((?:^|\s)[\w.-]+/[\w.$-]+:)[^\s@]+(?=@|\s|$)")
_HERESTRING = re.compile(rf"(<<<\s*){_VALUE}")
_WIFI = re.compile(rf"(\b(?:wpa_passphrase\s+{_VALUE}\s+|nmcli\b.*?\bpassword\s+)){_VALUE}")
_OPENSSL = re.compile(rf"(-pass(?:in|out)?\s+)(?:pass:)?{_VALUE}")
_HEX_SECRET = re.compile(r"(?<![\w/.-])(?:[A-Fa-f0-9]{32}:[A-Fa-f0-9]{32})(?!\w)")
_XFREERDP = re.compile(rf"(/(?:p|pth):){_VALUE}")


def _tool_flags(text: str) -> str:
    for tool, flags in _TOOL_FLAGS.items():
        if not flags:
            continue
        gap = "" if tool in _ATTACHED_ONLY else r"[\s=]*"
        name = r"(?:docker|podman)\s+login" if tool == "docker" else re.escape(tool)
        flag = re.compile(rf"(\s-[{flags}]{gap})(?!\s){_VALUE}")
        text = re.sub(rf"(?<![\w-]){name}(?![\w-]){_ARGS}", lambda m, f=flag: f.sub(rf"\1{MASK}", m[0]), text)
    return text


def redact(text: str) -> str:
    """Remove segredos de texto livre (comando, saída, nota ou arquivo)."""
    if not text:
        return text
    text = _STDIN_SECRET.sub(rf"\1{MASK}", text)
    text = _HERESTRING.sub(rf"\1{MASK}", text)
    text = _WIFI.sub(rf"\1{MASK}", text)
    text = _OPENSSL.sub(rf"\1{MASK}", text)
    text = _HEX_SECRET.sub(MASK, text)
    for pattern, repl in _RULES:
        text = pattern.sub(repl, text)
    return text


def redact_command(command: str) -> str:
    text = _IMPACKET.sub(rf"\1{MASK}", command)
    text = _XFREERDP.sub(rf"\1{MASK}", text)
    text = redact(_tool_flags(text))
    return anonymize_home(text)[:2000]


def anonymize_home(text: str) -> str:
    home = os.environ.get("HOME")
    return text.replace(home, "~") if home and len(home) > 3 else text


def redact_output(text: str, limit: int = 4000) -> str:
    text = re.sub(r"\x1b(?:\[[0-?]*[ -/]*[@-~]|\][^\x07\x1b]*(?:\x07|\x1b\\)|[@-_])", "", text)
    text = "".join(c for c in text if c in "\n\t" or c.isprintable())
    return anonymize_home(redact(text))[-limit:]
