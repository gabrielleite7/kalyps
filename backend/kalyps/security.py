"""Módulos defensivos e de organização. Nada aqui escaneia ou ataca; só lê, importa e explica."""

import ipaddress
import json
import os
import random
import re
import shutil
import stat
import subprocess
import time
import xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import attack_pt, paths, records
from .challenges import CHALLENGES
from .db import Attempt, Record
from .sanitize import redact_output
from .settings import get
from .text import count


def _run(args: list[str], timeout: float = 10) -> str:
    try:
        return subprocess.run(args, capture_output=True, text=True, errors="replace", timeout=timeout, stdin=subprocess.DEVNULL).stdout
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _need_online(s: Session) -> None:
    if get(s, "offline"):
        raise ValueError("O modo offline está ativo. Desative-o em Privacidade para consultar fontes públicas.")


# --- Personal SOC -------------------------------------------------------------------------

def _alert(sev: str, title: str, evidence: str, causes: str, actions: list[str], concept: str, ts: float | None = None) -> dict[str, Any]:
    return {"severity": sev, "title": title, "evidence": evidence[:1500], "causes": causes, "actions": actions, "concept": concept, "ts": ts or time.time()}


def _auth_events(hours: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    raw = _run(["journalctl", "--since", f"-{hours}h", "-o", "json", "--no-pager", "-n", "5000", "-t", "sshd", "-t", "sshd-session", "-t", "sudo", "-t", "su", "-t", "useradd", "-t", "usermod", "-t", "login", "-t", "kscreenlocker_greet", "-t", "gdm-password]"], 15)
    events = []
    for line in raw.splitlines():
        try:
            j = json.loads(line)
            msg = j.get("MESSAGE")
            if isinstance(msg, str):
                events.append({"ts": int(j["__REALTIME_TIMESTAMP"]) / 1e6, "source": j.get("SYSLOG_IDENTIFIER", "?"), "text": redact_output(msg, 400)})
        except (ValueError, KeyError):
            continue
    alerts = []
    fails = [e for e in events if re.search(r"failed password|authentication failure|incorrect password|auth could not identify", e["text"], re.I)]
    by_src = Counter(m[1] if (m := re.search(r"(?:from|rhost=)\s*([\d.:a-f]{3,})", e["text"])) else "local" for e in fails)
    for src, n in by_src.items():
        if n >= 5:
            ok = [e for e in events if "Accepted" in e["text"] and src in e["text"]]
            alerts.append(_alert("critica" if ok else "alta" if src != "local" else "media", f"{n} falhas de autenticação de origem {src}" + (" seguidas de acesso aceito" if ok else ""),
                                 "\n".join(e["text"] for e in fails[-5:]), "Senha digitada errada, serviço com credencial antiga ou tentativa de força bruta.",
                                 ["Confirme se foi você.", "Restrinja o SSH a chaves e a redes conhecidas.", "Troque a senha se houver acesso não reconhecido."], "eventos-autenticacao", fails[-1]["ts"]))
    accounts = [e for e in events if e["source"] in ("useradd", "usermod") and re.search(r"new user|add .* to group", e["text"], re.I)]
    if accounts:
        title = "Conta ou grupo alterado" if len(accounts) == 1 else f"{len(accounts)} alterações de contas ou grupos"
        alerts.append(_alert("media", title, "\n".join(e["text"] for e in accounts[-10:]), "Instalação de pacote ou administração manual.", ["Confirme se as alterações eram esperadas."], "usuarios-grupos", accounts[-1]["ts"]))
    return alerts, list(reversed(events[-100:]))


def listening() -> list[dict[str, Any]]:
    out = []
    for line in _run(["ss", "-tulnpH"]).splitlines():
        p = line.split()
        if len(p) < 6:
            continue
        addr, _, port = p[4].rpartition(":")
        host = addr.split("%")[0].strip("[]")
        try:
            ip = ipaddress.ip_address("0.0.0.0" if host == "*" else host)
            exposed = not ip.is_loopback and not ip.is_multicast
        except ValueError:
            exposed = True
        proc = re.search(r'"([^"]+)",pid=(\d+)', line)
        out.append({"proto": p[0], "address": host, "port": int(port) if port.isdigit() else 0, "process": proc[1] if proc else None, "exposed": exposed})
    return out


def _config_checks() -> list[dict[str, Any]]:
    out = []
    ports = [x for x in listening() if x["exposed"] and x["proto"] == "tcp"]
    if ports:
        out.append(_alert("media", count(len(ports), "porta TCP acessível pela rede", "portas TCP acessíveis pela rede"), "\n".join(f"{x['address']}:{x['port']} {x['process'] or '(processo de outro usuário)'}" for x in ports),
                          "Serviços configurados para escutar em todas as interfaces.", ["Pare o que não usa.", "Configure o serviço para 127.0.0.1 quando for só local."], "portas"))
    if shutil.which("systemctl") and not any(_run(["systemctl", "is-active", u]).strip() == "active" for u in ("ufw", "nftables", "firewalld")):
        out.append(_alert("media" if ports else "baixa", "Nenhum firewall gerenciado ativo", "ufw, nftables e firewalld inativos", "O Kali não ativa firewall por padrão.", ["Avalie ativar o ufw negando entrada por padrão."], "firewall"))
    conf: dict[str, str] = {}
    for f in [*sorted(Path("/etc/ssh/sshd_config.d").glob("*.conf")), Path("/etc/ssh/sshd_config")]:
        try:
            for ln in f.read_text(errors="replace").splitlines():
                parts = ln.split("#")[0].split()
                if len(parts) > 1:
                    conf.setdefault(parts[0].lower(), parts[1].lower())
        except OSError:
            continue
    if any(x["port"] == int(conf.get("port", "22")) for x in ports):
        if conf.get("permitrootlogin") == "yes":
            out.append(_alert("alta", "SSH permite login de root", "PermitRootLogin yes", "Configuração manual.", ["Use PermitRootLogin no e sudo."], "ssh"))
        if conf.get("passwordauthentication", "yes") == "yes":
            out.append(_alert("media", "SSH aceita senha", "PasswordAuthentication yes (padrão)", "Valor padrão do OpenSSH.", ["Prefira autenticação por chave."], "ssh"))
    home = paths.home()
    for f in (home / ".ssh").glob("*") if (home / ".ssh").is_dir() else []:
        try:
            if f.is_file() and not f.suffix and f.name.startswith("id_") and stat.S_IMODE(f.stat().st_mode) & 0o077:
                out.append(_alert("alta", "Chave SSH legível por outros", f"{f.name}: {stat.S_IMODE(f.stat().st_mode):o}", "Cópia do arquivo sem preservar permissões.", [f"Aplique chmod 600 em ~/.ssh/{f.name}."], "permissoes"))
        except OSError:
            continue
    for d in os.environ.get("PATH", "").split(":"):
        try:
            if d and os.stat(d).st_mode & stat.S_IWOTH:
                out.append(_alert("alta", "Diretório do PATH gravável por todos", d, "Permissão incorreta.", ["Remova a escrita para outros."], "path"))
        except OSError:
            continue
    return out


INTEGRATIONS = {"auditd": ("auditctl", "apt install auditd"), "suricata": ("suricata", "apt install suricata"), "yara": ("yara", "apt install yara"), "clamav": ("clamscan", "apt install clamav"), "wazuh": ("/var/ossec/bin/wazuh-control", "consulte documentation.wazuh.com"), "sigma": ("sigma", "pipx install sigma-cli")}


def _suricata() -> list[dict[str, Any]]:
    f = Path("/var/log/suricata/eve.json")
    out = []
    try:
        with f.open("rb") as fh:
            fh.seek(max(0, f.stat().st_size - 2_000_000))
            for ln in fh.read().decode(errors="replace").splitlines()[1:]:
                if '"event_type":"alert"' in ln:
                    j = json.loads(ln)
                    sev = {1: "alta", 2: "media"}.get(j["alert"].get("severity"), "baixa")
                    out.append(_alert(sev, f"Suricata: {j['alert']['signature']}", f"{j.get('src_ip')} -> {j.get('dest_ip')}:{j.get('dest_port')}", "Tráfego que casou com uma regra.", ["Valide o tráfego antes de concluir que é ataque."], "triagem"))
    except (OSError, ValueError, KeyError):
        pass
    return out[-50:]


def soc_scan(s: Session, hours: int = 24) -> dict[str, Any]:
    if not get(s, "soc_enabled"):
        raise PermissionError("O Personal SOC está desligado. Autorize a leitura dos registros do sistema para usá-lo.")
    alerts, events = _auth_events(hours)
    alerts += _config_checks() + _suricata()
    order = ["critica", "alta", "media", "baixa"]
    failed = [ln.split()[0].lstrip("●") or ln.split()[1] for ln in _run(["systemctl", "--failed", "--no-legend", "--plain"]).splitlines() if ln.strip()]
    return {"alerts": sorted(alerts, key=lambda a: order.index(a["severity"])), "events": events, "ports": listening(), "failed_units": failed,
            "integrations": [{"name": n, "installed": bool(shutil.which(b)), "install": how} for n, (b, how) in INTEGRATIONS.items()], "ts": time.time()}


# --- Importação de Nmap e topologia -------------------------------------------------------

def import_nmap(s: Session, xml: str, parent_id: int | None = None) -> dict[str, int]:
    if len(xml) > 20_000_000:
        raise ValueError("Arquivo maior que 20 MB.")
    if "<!ENTITY" in xml:
        raise ValueError("XML com entidades não é aceito.")
    try:
        root = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ValueError(f"XML inválido: {exc}") from None
    if root.tag != "nmaprun":
        raise ValueError("O arquivo não é uma saída XML do Nmap (-oX).")
    created = updated = 0
    known = {(r.parent_id, r.data["address"]): r for r in records.listing(s, "ativo", limit=5000)}
    for host in root.iter("host"):
        if (st := host.find("status")) is not None and st.get("state") != "up":
            continue
        addrs = {a.get("addrtype"): a.get("addr", "") for a in host.findall("address")}
        ip = addrs.get("ipv4") or addrs.get("ipv6")
        if not ip:
            continue
        services = []
        for port in host.iter("port"):
            state, svc = port.find("state"), port.find("service")
            if state is not None and state.get("state") == "open":
                services.append({"port": int(port.get("portid", 0)), "proto": port.get("protocol", ""), "name": svc.get("name", "") if svc is not None else "",
                                 "version": " ".join(filter(None, (svc.get("product"), svc.get("version")))) if svc is not None else ""})
        name = h.get("name", "") if (h := host.find("hostnames/hostname")) is not None else ""
        net = ipaddress.ip_network(f"{ip}/{24 if ':' not in ip else 64}", strict=False)
        data = {"address": ip, "hostname": name, "segment": str(net), "services": services, "source": "nmap", "seen_at": float(host.get("starttime") or root.get("start") or time.time())}
        if old := known.get((parent_id, ip)):
            records.update(s, old.id, None, data)
            updated += 1
        else:
            known[(parent_id, ip)] = records.create(s, "ativo", name or ip, data, parent_id)
            created += 1
    return {"created": created, "updated": updated}


def engagement_report(s: Session, rid: int) -> str:
    r = s.get(Record, rid)
    if r is None or r.kind != "avaliacao":
        raise LookupError("Avaliação inexistente.")
    d = r.data
    order = ["critica", "alta", "media", "baixa", "informativa"]
    finds = sorted(records.listing(s, "achado", rid), key=lambda f: order.index(f.data["severity"]))
    assets = records.listing(s, "ativo", rid)
    count = Counter(f.data["severity"] for f in finds)
    out = [f"# {r.title}", "", f"Cliente: {d['client'] or 'não informado'}", f"Situação: {d['status']}", "", "## Resumo", "",
           f"{len(assets)} ativo(s) e {len(finds)} achado(s): " + (", ".join(f"{count[k]} {k}" for k in order if count[k]) or "nenhum") + ".", ""]
    for label, key in (("Autorização", "authorization"), ("Escopo", "scope"), ("Restrições", "restrictions"), ("Metodologia", "methodology")):
        out += [f"## {label}", "", d[key] or "Não informado.", ""]
    out += ["## Ativos", ""]
    for a in assets:
        out += [f"### {a.data['address']} {a.data['hostname']}".rstrip(), "", *[f"- {x['port']}/{x['proto']} {x['name']} {x['version']}".rstrip() for x in a.data["services"]], ""]
    out += ["## Achados", ""]
    for i, f in enumerate(finds, 1):
        x = f.data
        out += [f"### {i}. {f.title}", "", f"Severidade: {x['severity']}. Situação: {x['status']}. Ativo: {x['asset'] or 'não informado'}. {x['cwe']}".rstrip(), "", x["description"], "", "Evidência:", "", "```", x["evidence"] or "não registrada", "```", "", f"Recomendação: {x['recommendation'] or 'não registrada'}", ""]
    return "\n".join([*out, "## Recomendações gerais", "", d["recommendations"] or "Não informado.", ""])


# --- MITRE ATT&CK --------------------------------------------------------------------------

ATTACK_URL = "https://raw.githubusercontent.com/mitre-attack/attack-stix-data/master/enterprise-attack/enterprise-attack.json"
CHALLENGE_TECHNIQUES = {"logs": ["T1110"], "incidente": ["T1110", "T1136"], "monitor": ["T1036"], "sshd": ["T1110", "T1021"], "revisao": ["T1190", "T1059"],
                        "suid": ["T1548"], "captura": ["T1046"], "ataqueweb": ["T1190"], "senhafraca": ["T1110"], "farol": ["T1071"], "deteccao": ["T1059"], "carving": ["T1027"],
                        "segredo": ["T1552"], "bucket": ["T1530"], "gemeo": ["T1557"], "grupos": ["T1069"], "kerberos": ["T1558"]}


def _attack_file() -> Path:
    return paths.data() / "attack.json"


def _clip(text: str, limit: int = 900) -> str:
    """Corta no fim de um parágrafo ou de uma frase."""
    if len(text) <= limit:
        return text
    head = text[:limit]
    end = max(head.rfind("\n"), head.rfind(". ") + 1)
    return head[:end if end > limit // 3 else limit].rstrip() + " (…)"


def parse_attack(bundle: dict[str, Any]) -> dict[str, Any]:
    objs = [o for o in bundle["objects"] if not o.get("revoked") and not o.get("x_mitre_deprecated")]
    by_id = {o["id"]: o for o in objs}

    def ext(o: dict[str, Any]) -> tuple[str, str]:
        r = next((x for x in o.get("external_references", []) if x.get("source_name") == "mitre-attack"), {})
        return r.get("external_id", ""), r.get("url", "")

    matrix = next((o for o in objs if o["type"] == "x-mitre-matrix"), {"tactic_refs": []})
    tactics = [{"id": ext(by_id[t])[0], "short": by_id[t]["x_mitre_shortname"], "name": by_id[t]["name"]} for t in matrix["tactic_refs"] if t in by_id]
    mitig: dict[str, list[str]] = {}
    detect: dict[str, list[str]] = {}
    for o in objs:
        if o["type"] == "relationship" and o.get("source_ref") in by_id and o["relationship_type"] in ("mitigates", "detects"):
            target = mitig if o["relationship_type"] == "mitigates" else detect
            target.setdefault(o["target_ref"], []).append(by_id[o["source_ref"]]["name"])
    techniques = []
    for o in objs:
        if o["type"] == "attack-pattern":
            tid, url = ext(o)
            techniques.append({"id": tid, "name": o["name"], "url": url, "sub": bool(o.get("x_mitre_is_subtechnique")), "tactics": [p["phase_name"] for p in o.get("kill_chain_phases", [])],
                               "description": _clip(re.sub(r"\(Citation:[^)]*\)|\[([^\]]+)\]\([^)]+\)", r"\1", o.get("description", ""))), "platforms": o.get("x_mitre_platforms", []),
                               "data_sources": o.get("x_mitre_data_sources", []), "detection": (o.get("x_mitre_detection") or "")[:700] or "; ".join(sorted(set(detect.get(o["id"], []))))[:700], "mitigations": sorted(set(mitig.get(o["id"], [])))})
    version = next((o.get("x_mitre_version", "") for o in objs if o["type"] == "x-mitre-collection"), "")
    return {"version": version, "tactics": tactics, "techniques": sorted(techniques, key=lambda t: t["id"]), "ts": time.time()}


def attack_download(s: Session) -> dict[str, Any]:
    _need_online(s)
    try:
        r = httpx.get(ATTACK_URL, timeout=120, follow_redirects=True)
        r.raise_for_status()
        data = parse_attack(r.json())
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise ValueError(f"Não foi possível baixar o ATT&CK: {type(exc).__name__}") from exc
    paths.write_private(_attack_file(), json.dumps(data, ensure_ascii=False))
    return {"techniques": len(data["techniques"]), "version": data["version"]}


def attack(s: Session) -> dict[str, Any]:
    try:
        data = json.loads(_attack_file().read_text())
    except (OSError, ValueError):
        return {"available": False, "source": ATTACK_URL}
    declared = {r.title: r for r in records.listing(s, "tecnica", limit=2000)}
    solved = {c for (c,) in s.execute(select(Attempt.challenge).where(Attempt.status == "concluido"))}
    proven = {t for c in solved for t in CHALLENGE_TECHNIQUES.get(c, [])}
    exercises: dict[str, list[str]] = {}
    for c, ts in CHALLENGE_TECHNIQUES.items():
        for t in ts:
            exercises.setdefault(t, []).append(CHALLENGES[c].title)
    attack_pt.translate(data)
    for t in data["techniques"]:
        r = declared.get(t["id"])
        t.update(level=r.data["level"] if r else 0, notes=r.data["notes"] if r else "", record=r.id if r else None, proven=t["id"] in proven, exercise=exercises.get(t["id"], []))
    return {"available": True, **data}


# --- Vulnerability Intelligence -------------------------------------------------------------

def _kev() -> dict[str, dict[str, Any]]:
    f = paths.data() / "kev.json"
    if not f.exists() or time.time() - f.stat().st_mtime > 86400:
        r = httpx.get("https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json", timeout=30, follow_redirects=True)
        r.raise_for_status()
        paths.write_private(f, json.dumps({v["cveID"]: v for v in r.json()["vulnerabilities"]}))
    return json.loads(f.read_text())


def cve(s: Session, cve_id: str, refresh: bool = False) -> dict[str, Any]:
    cve_id = cve_id.strip().upper()
    if not re.match(r"^CVE-\d{4}-\d{4,7}$", cve_id):
        raise ValueError("Use o formato CVE-AAAA-NNNN.")
    cached = s.scalar(select(Record).where(Record.kind == "vuln", Record.title == cve_id))
    if cached and not refresh and (time.time() - cached.updated_at < 7 * 86400 or get(s, "offline")):
        return cached.data["data"]
    _need_online(s)
    try:
        r = httpx.get("https://services.nvd.nist.gov/rest/json/cves/2.0", params={"cveId": cve_id}, timeout=30)
        r.raise_for_status()
        items = r.json()["vulnerabilities"]
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        raise ValueError(f"A NVD não respondeu ({type(exc).__name__}). Tente novamente em alguns segundos.") from exc
    if not items:
        raise LookupError(f"{cve_id} não existe na NVD.")
    out = parse_cve(items[0]["cve"])
    warnings = []
    try:
        k = _kev().get(cve_id)
        out["kev"] = {"added": k["dateAdded"], "due": k["dueDate"], "action": k["requiredAction"], "ransomware": k.get("knownRansomwareCampaignUse")} if k else None
    except (httpx.HTTPError, ValueError, KeyError, OSError):
        warnings.append("CISA KEV indisponível")
    try:
        e = httpx.get("https://api.first.org/data/v1/epss", params={"cve": cve_id}, timeout=15).json()["data"]
        out["epss"] = {"score": float(e[0]["epss"]), "percentile": float(e[0]["percentile"])} if e else None
    except (httpx.HTTPError, ValueError, KeyError, IndexError):
        warnings.append("EPSS indisponível")
    out["warnings"] = warnings
    if cached:
        cached.data, cached.updated_at = {"data": out}, time.time()
    else:
        s.add(Record(kind="vuln", title=cve_id, data={"data": out}))
    return out


def parse_cve(c: dict[str, Any]) -> dict[str, Any]:
    metric = next((c["metrics"][k][0] for k in ("cvssMetricV40", "cvssMetricV31", "cvssMetricV30", "cvssMetricV2") if c.get("metrics", {}).get(k)), None)
    cvss = metric["cvssData"] if metric else {}
    products = []
    for conf in c.get("configurations", []):
        for n in conf.get("nodes", []):
            for m in n.get("cpeMatch", []):
                if m.get("vulnerable"):
                    p = m["criteria"].split(":")
                    rng = " ".join(f"{sym} {m[k]}" for k, sym in (("versionStartIncluding", ">="), ("versionStartExcluding", ">"), ("versionEndIncluding", "<="), ("versionEndExcluding", "<")) if m.get(k))
                    products.append(f"{p[3]} {p[4]} {rng or (p[5] if p[5] not in '*-' else 'todas as versões')}".replace("_", " "))
    refs = [{"url": r["url"], "tags": r.get("tags", [])} for r in c.get("references", []) if r["url"].startswith("http")]
    return {"id": c["id"], "description": next((d["value"] for d in c["descriptions"] if d["lang"] == "en"), ""), "published": c.get("published"), "modified": c.get("lastModified"), "status": c.get("vulnStatus"),
            "cvss": {"version": cvss.get("version"), "score": cvss.get("baseScore"), "severity": cvss.get("baseSeverity") or (metric or {}).get("baseSeverity"), "vector": cvss.get("vectorString")} if cvss else None,
            "cwe": sorted({d["value"] for w in c.get("weaknesses", []) for d in w["description"] if d["value"].startswith("CWE-")}), "products": list(dict.fromkeys(products))[:40],
            "patch": any("Patch" in r["tags"] or "Vendor Advisory" in r["tags"] for r in refs), "references": refs[:20], "kev": None, "epss": None, "checked_at": time.time()}


# --- Purple Team Lab -----------------------------------------------------------------------

SCENARIOS = {
    "forca-bruta": ("Força bruta em SSH", "T1110", "event: login_failed\ncount: 10\nby: src_ip"),
    "persistencia": ("Persistência por cron", "T1053.003", "event: file_write\npath|startswith: /etc/cron"),
    "varredura-web": ("Varredura de caminhos web", "T1595.003", "event: http_request\nstatus: 404\ncount: 15\nby: src_ip"),
    "disfarce": ("Processo disfarçado", "T1036", "event: process_start\nimage|contains: /tmp/"),
}


def purple_events(scenario: str, seed: int) -> list[dict[str, Any]]:
    """Telemetria SINTÉTICA e reprodutível: ruído legítimo misturado ao comportamento estudado."""
    if scenario not in SCENARIOS:
        raise LookupError("Cenário inexistente.")
    r = random.Random(f"{scenario}{seed}")
    t0, bad = 1_700_000_000, f"203.0.113.{r.randint(2, 250)}"
    ev: list[dict[str, Any]] = []

    def add(offset: int, malicious: bool, **f: Any) -> None:
        ev.append({"ts": t0 + offset, "malicious": malicious, "synthetic": True, **f})

    for _ in range(60):
        ip, t = f"192.0.2.{r.randint(2, 12)}", r.randint(0, 3600)
        kind = r.randrange(5)
        if kind == 0:
            add(t, False, event="login_failed", src_ip=ip, user=r.choice(["ana", "bia", "caio"]))
        elif kind == 1:
            add(t, False, event="login_ok", src_ip=ip, user=r.choice(["ana", "bia", "caio"]))
        elif kind == 2:
            add(t, False, event="http_request", src_ip=ip, path=r.choice(["/", "/sobre", "/favicon.ico"]), status=r.choice([200, 200, 304, 404]))
        elif kind == 3:
            add(t, False, event="process_start", image=r.choice(["/usr/bin/python3", "/usr/sbin/cron", "/usr/bin/vim"]), user="ana")
        else:
            add(t, False, event="file_write", path=r.choice(["/home/ana/notas.md", "/var/log/syslog", "/etc/hosts"]), user="root")
    add(1500, False, event="file_write", path="/etc/cron.daily/logrotate", user="root", process="dpkg")
    add(1600, False, event="process_start", image="/tmp/instalador-7f/setup", user="ana")
    if scenario == "forca-bruta":
        for i in range(24):
            add(2000 + i * 3, True, event="login_failed", src_ip=bad, user=r.choice(["root", "admin"]))
        add(2080, True, event="login_ok", src_ip=bad, user="admin")
    elif scenario == "persistencia":
        add(2100, True, event="file_write", path="/etc/cron.d/.update", user="root", process="bash")
    elif scenario == "varredura-web":
        for i in range(30):
            add(1800 + i, True, event="http_request", src_ip=bad, path=f"/{r.choice(['admin', 'backup', 'old', '.git', 'test'])}{i}", status=404)
    else:
        add(2300, True, event="process_start", image="/tmp/.x11/kworker", user="www-data")
    return sorted(ev, key=lambda e: e["ts"])


def _parse_rule(rule: str) -> tuple[list[tuple[str, str, list[str]]], int, str | None]:
    cond, count, by = [], 1, None
    for n, line in enumerate(rule.splitlines(), 1):
        line = line.split("#")[0].strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        key, value = key.strip(), value.strip()
        if not sep or not value:
            raise ValueError(f"Linha {n}: use 'campo: valor'.")
        if key == "count":
            if not value.isdigit() or int(value) < 1:
                raise ValueError(f"Linha {n}: count deve ser um número positivo.")
            count = int(value)
        elif key == "by":
            by = value
        else:
            name, _, op = key.partition("|")
            if op not in ("", "contains", "startswith", "endswith", "not"):
                raise ValueError(f"Linha {n}: modificador desconhecido '{op}'.")
            cond.append((name, op, [v.strip().lower() for v in value.split(",")]))
    if not cond:
        raise ValueError("A regra precisa de ao menos uma condição.")
    return cond, count, by


def purple_run(scenario: str, seed: int, rule: str) -> dict[str, Any]:
    events = purple_events(scenario, seed)
    cond, count, by = _parse_rule(rule)

    def hit(e: dict[str, Any]) -> bool:
        for name, op, values in cond:
            got = str(e.get(name, "")).lower()
            ok = {"": got in values, "contains": any(v in got for v in values), "startswith": got.startswith(tuple(values)), "endswith": got.endswith(tuple(values)), "not": not any(v in got for v in values)}[op]
            if not ok:
                return False
        return True

    matched = [i for i, e in enumerate(events) if hit(e)]
    if count > 1 or by:
        groups = Counter(str(events[i].get(by or "", "")) for i in matched)
        matched = [i for i in matched if groups[str(events[i].get(by or "", ""))] >= count]
    tp = sum(events[i]["malicious"] for i in matched)
    total = sum(e["malicious"] for e in events)
    return {"matched": matched, "true_positives": tp, "false_positives": len(matched) - tp, "missed": total - tp, "malicious": total,
            "precision": round(tp / len(matched), 3) if matched else None, "recall": round(tp / total, 3) if total else None}


