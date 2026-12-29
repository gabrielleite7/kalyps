"""Exportações: PDF, portfólio, Obsidian, dados completos, backup e restauração."""

import base64
import html
import io
import json
import re
import sqlite3
import tarfile
import time
from pathlib import Path
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from . import __version__, db, learning, paths, records, sessions
from .catalog import SKILLS
from .classify import OUTCOMES
from .db import AiCache, AiUsage, Attempt, Base, Card, Event, Evidence, Record, ScoreHistory, StudySession
from .diagnose import recurring
from .sanitize import redact
from .scoring import radar
from .text import count


def pdf(lines: list[str], jpeg: tuple[bytes, int, int] | None = None) -> bytes:
    """Gera PDF A4 com texto (Markdown simples) e, opcionalmente, uma imagem JPEG."""
    pages: list[str] = []
    buf: list[str] = []
    y = 790.0

    def flush() -> None:
        nonlocal buf, y
        pages.append("\n".join(buf))
        buf, y = [], 790.0

    if jpeg:
        w = 495.0
        h = min(w * jpeg[2] / jpeg[1], 700)
        w = h * jpeg[1] / jpeg[2]
        buf.append(f"q {w:.1f} 0 0 {h:.1f} {(595 - w) / 2:.1f} {800 - h:.1f} cm /Im1 Do Q")
        y = 780 - h
    for raw in lines:
        size, font, text = 10, "F1", raw
        if m := re.match(r"^(#{1,3}) (.*)", raw):
            size, font, text = {1: 20, 2: 14, 3: 11}[len(m[1])], "F2", m[2]
            y -= 6
        text = text.replace("**", "").replace("`", "")
        width = int(495 / (size * 0.5))
        chunks = [""]
        for word in text.split(" "):
            while len(word) > width:
                chunks.append(word[:width])
                word = word[width:]
            if len(chunks[-1]) + len(word) + 1 > width:
                chunks.append("")
            chunks[-1] = f"{chunks[-1]} {word}".strip()
        for c in chunks:
            if y < 50:
                flush()
            safe = c.encode("cp1252", "replace").decode("latin-1").replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
            buf.append(f"BT /{font} {size} Tf 50 {y:.1f} Td ({safe}) Tj ET")
            y -= size * 1.45
    flush()
    objs: list[bytes] = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold /Encoding /WinAnsiEncoding >>"]
    image = ""
    if jpeg:
        objs.append(f"<< /Type /XObject /Subtype /Image /Width {jpeg[1]} /Height {jpeg[2]} /ColorSpace /DeviceRGB /BitsPerComponent 8 /Filter /DCTDecode /Length {len(jpeg[0])} >>\nstream\n".encode() + jpeg[0] + b"\nendstream")
        image = " /XObject << /Im1 5 0 R >>"
    kids = []
    for p in pages:
        stream = p.encode("latin-1", "replace")
        objs.append(f"<< /Length {len(stream)} >>\nstream\n".encode() + stream + b"\nendstream")
        objs.append(f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] /Resources << /Font << /F1 3 0 R /F2 4 0 R >>{image} >> /Contents {len(objs)} 0 R >>".encode())
        kids.append(f"{len(objs)} 0 R")
    objs[1] = f"<< /Type /Pages /Kids [{' '.join(kids)}] /Count {len(kids)} >>".encode()
    out = io.BytesIO()
    out.write(b"%PDF-1.4\n%\xe2\xe3\xcf\xd3\n")
    offsets = []
    for i, o in enumerate(objs, 1):
        offsets.append(out.tell())
        out.write(f"{i} 0 obj\n".encode() + o + b"\nendobj\n")
    xref = out.tell()
    out.write(f"xref\n0 {len(objs) + 1}\n0000000000 65535 f \n".encode() + b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets))
    out.write(f"trailer << /Size {len(objs) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    return out.getvalue()


def save(name: str, content: bytes) -> str:
    if not re.match(r"^[\w.-]{1,120}$", name) or name.startswith("."):
        raise ValueError("Nome de arquivo inválido.")
    folder = paths.documents() / "Relatorios"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / name
    stem, n = target.stem, 1
    while target.exists():
        target = folder / f"{stem}-{n}{target.suffix}"
        n += 1
    target.write_bytes(content)
    return str(target)


def save_image(name: str, data_url: str) -> str:
    """Recebe PNG, SVG ou JPEG do gráfico; JPEG com nome .pdf vira PDF."""
    m = re.match(r"^data:image/(png|jpeg|svg\+xml)[^,]*,(.*)$", data_url, re.S)
    if not m:
        raise ValueError("Imagem inválida.")
    from urllib.parse import unquote_to_bytes

    try:
        raw = base64.b64decode(m[2], validate=True) if ";base64" in data_url[:60] else unquote_to_bytes(m[2])
    except ValueError:
        raise ValueError("Imagem inválida.") from None
    if name.endswith(".pdf"):
        if m[1] != "jpeg":
            raise ValueError("Para PDF, envie JPEG.")
        i = 2  # localiza SOFn, que contém as dimensões
        while i + 9 < len(raw):
            if raw[i] != 0xFF:
                raise ValueError("JPEG inválido.")
            if raw[i + 1] in (0xC0, 0xC1, 0xC2):
                h, w = int.from_bytes(raw[i + 5:i + 7]), int.from_bytes(raw[i + 7:i + 9])
                return save(name, pdf([time.strftime("KALYPS - Skill Radar em %d/%m/%Y %H:%M")], (raw, w, h)))
            i += 2 + int.from_bytes(raw[i + 2:i + 4])
        raise ValueError("JPEG inválido.")
    return save(name, raw)


def portfolio(s: Session) -> tuple[dict[str, Any], str]:
    scores = [x for x in radar(s) if x["score"] is not None]
    solved = s.execute(select(Attempt.challenge, func.count()).where(Attempt.status == "concluido").group_by(Attempt.challenge)).all()
    from .challenges import CHALLENGES

    data = {
        "generated_at": time.strftime("%Y-%m-%d"), "version": __version__,
        "skills": [{"name": x["name"], "score": x["score"], "upper": x["upper"], "confidence": x["confidence"], "evidences": x["evidence_count"]} for x in sorted(scores, key=lambda x: -x["score"])],
        "projects": [{"title": r.title, "description": r.data["description"], "status": r.data["status"]} for r in records.listing(s, "projeto")],
        "labs": [{"title": r.title, "platform": r.data["platform"], "lessons": r.data["lessons"], "independent": not r.data["used_writeup"]} for r in records.listing(s, "atividade") if r.data["status"] == "concluida"],
        "challenges": [CHALLENGES[c].title for c, _ in solved if c in CHALLENGES],
        "stats": {"commands": s.scalar(select(func.count()).select_from(Event)) or 0, "sessions": s.scalar(select(func.count()).select_from(StudySession)) or 0, "hours": round(sessions.active_seconds(s) / 3600, 1)},
    }
    out = ["# Portfólio de cibersegurança", "", f"Gerado pelo KALYPS em {time.strftime('%d/%m/%Y')}.", "", "## Resumo", "",
           f"{str(data['stats']['hours']).replace('.', ',')} h de prática registrada em {count(data['stats']['sessions'], 'sessão', 'sessões')}, com {count(len(data['challenges']), 'desafio validado', 'desafios validados')}.", "", "## Competências", ""]
    out += [f"- {x['name']}: {x['score']:.0f}/100 demonstrados, com {x['evidences']} evidências (confiança {x['confidence']:.0%})" for x in data["skills"]] or ["Nenhuma competência avaliada ainda."]
    out += ["", "A nota é o mínimo demonstrado por evidências, não uma estimativa.", "", *(["## Projetos", ""] if data["projects"] else [])]
    for p in data["projects"]:
        out += [f"### {p['title']}", "", f"Situação: {p['status']}.", "", p["description"], ""]
    out += ["## Laboratórios concluídos", ""] if data["labs"] else []
    for x in data["labs"]:
        out += [f"### {x['title']} ({x['platform']})", "", x["lessons"] or "Sem lições registradas.", ""]
    out += ["## Desafios validados", "", *[f"- {c}" for c in data["challenges"]], ""] if data["challenges"] else []
    return json.loads(redact(json.dumps(data, ensure_ascii=False))), redact("\n".join(out))


def to_html(md: str, title: str) -> str:
    body, in_list, code = [], False, False
    for ln in md.split("\n"):
        if ln.startswith("```"):
            body.append("</pre>" if code else "<pre>")
            code = not code
            continue
        e = html.escape(ln)
        if code:
            body.append(e)
            continue
        item = ln.startswith("- ")
        if item != in_list:
            body.append("<ul>" if item else "</ul>")
            in_list = item
        if m := re.match(r"^(#{1,3}) (.*)", e):
            body.append(f"<h{len(m[1])}>{m[2]}</h{len(m[1])}>")
        elif item:
            body.append(f"<li>{e[2:]}</li>")
        elif e:
            body.append(f"<p>{e}</p>")
    if in_list:
        body.append("</ul>")
    return f"<!doctype html><html lang=\"pt-BR\"><meta charset=\"utf-8\"><title>{html.escape(title)}</title><style>body{{font:16px/1.6 Inter,system-ui,sans-serif;max-width:46rem;margin:3rem auto;padding:0 1rem;color:#0b1018}}h1,h2{{line-height:1.2}}h2{{border-bottom:1px solid #d5dbe5;padding-bottom:.3rem;margin-top:2.2rem}}pre{{background:#f1f5f9;padding:1rem;overflow:auto}}</style>" + "\n".join(body) + "</html>"


def export_document(name: str, md: str, fmt: str, data: Any = None) -> str:
    stamp = time.strftime("%Y-%m-%d")
    content = {"md": lambda: md.encode(), "html": lambda: to_html(md, name).encode(), "pdf": lambda: pdf(md.split("\n")), "json": lambda: json.dumps(data, ensure_ascii=False, indent=2).encode()}
    if fmt not in content or (fmt == "json" and data is None):
        raise ValueError("Formato não disponível.")
    slug = re.sub(r"[^\w-]+", "-", name.lower()).strip("-")[:60] or "relatorio"
    return save(f"{slug}-{stamp}.{fmt}", content[fmt]())


def progress_report(s: Session, days: int = 7) -> str:
    since = time.time() - days * 86400
    rows = s.execute(select(Event.outcome, func.count()).where(Event.ts > since).group_by(Event.outcome)).all()
    total = sum(n for _, n in rows)
    out = [f"# Relatório de estudo: últimos {days} dias", "", f"{count(total, 'comando registrado', 'comandos registrados')}.", "", "## Resultados", "", *[f"- {OUTCOMES[o]}: {n}" for o, n in sorted(rows, key=lambda r: -r[1])], "", "## Evolução", ""]
    for x in radar(s):
        if x["score"] is None:
            continue
        old = s.scalar(select(ScoreHistory.score).where(ScoreHistory.skill == x["id"], ScoreHistory.ts < since).order_by(ScoreHistory.ts.desc()).limit(1))
        out.append(f"- {x['name']}: {x['score']:.0f} ({'primeira avaliação' if old is None else f'{x['score'] - old:+.1f}'})")
    out += ["", "## Erros recorrentes", "", *([f"- {e['tool']}: {e['category_label']} ({count(e['count'], 'vez', 'vezes')}, {count(e['resolved'], 'corrigida', 'corrigidas')})" for e in recurring(s, days)] or ["Nenhum."])]
    return "\n".join([*out, "", "## Próximos passos", "", *[f"- {r['title']}. {r['why']}" for r in learning.recommendations(s)], ""])


_FOLDERS = {"linux": "Linux", "bash": "Linux", "redes": "Networking", "protocolos": "Networking", "wireless": "Networking", "python": "Python", "devsec": "Python", "blue": "Blue-Team", "soc": "Blue-Team", "forense": "Blue-Team"}
FOLDERS = ("Linux", "Networking", "Pentest", "Blue-Team", "Python", "Ferramentas", "Laboratorios", "Erros", "Projetos", "Relatorios", "Revisoes")
_MARK = "<!-- gerado pelo KALYPS -->"


def _write_note(folder: Path, title: str, body: str, tags: str = "") -> bool:
    """Nunca sobrescreve um arquivo que não tenha sido gerado pelo KALYPS."""
    name = re.sub(r'[\\/:*?"<>|#^\[\]\n]+', " ", title).strip(" .")[:100] or "sem título"
    f = folder / f"{name}.md"
    if f.exists() and _MARK not in f.read_text(errors="replace"):
        return False
    f.write_text(f"---\ntags: [{tags}]\n---\n{_MARK}\n\n# {title}\n\n{body}\n", encoding="utf-8")
    return True


def obsidian(s: Session) -> dict[str, Any]:
    root = paths.documents()
    for f in FOLDERS:
        (root / f).mkdir(exist_ok=True)
    done = skipped = 0

    def write(folder: str, title: str, body: str, tags: str = "") -> None:
        nonlocal done, skipped
        ok = _write_note(root / folder, title, redact(body), tags)
        done, skipped = done + ok, skipped + (not ok)

    for x in radar(s):
        links = " ".join(f"[[{SKILLS[p][0]}]]" for p in SKILLS[x["id"]][3])
        note = "Ainda não avaliado." if x["score"] is None else f"Demonstrado: {x['score']}/100 (confiança {x['confidence']:.0%}, {x['evidence_count']} evidências)."
        write(_FOLDERS.get(x["id"], "Pentest"), x["name"], f"{note}\n\nPré-requisitos: {links or 'nenhum'}", "competencia")
    for r in records.listing(s, "nota"):
        write(r.data["folder"], r.title, r.data["body"], r.data["tags"])
    for r in records.listing(s, "atividade"):
        write("Laboratorios", r.title, "\n\n".join(f"## {t}\n{r.data[k]}" for t, k in (("Objetivos", "objectives"), ("Hipóteses", "hypotheses"), ("Evidências", "evidence"), ("Lições", "lessons")) if r.data[k]), "laboratorio")
    for r in records.listing(s, "projeto"):
        write("Projetos", r.title, r.data["description"], "projeto")
    for e in recurring(s, 365, 100):
        write("Erros", f"{e['tool']} - {e['category_label']}", f"Ocorrências: {e['count']}\n\nConceito: {e['concept_title']}", "erro")
    return {"path": str(root), "written": done, "skipped": skipped}


# --- Dados -----------------------------------------------------------------------------------

def export_all(s: Session) -> str:
    out: dict[str, Any] = {"kalyps": __version__, "exported_at": time.time()}
    for table in Base.metadata.sorted_tables:
        if table.name != "ai_cache":
            out[table.name] = [{k: v for k, v in row._mapping.items() if k != "expected"} for row in s.execute(select(table))]
    return save(f"dados-kalyps-{time.strftime('%Y-%m-%d')}.json", json.dumps(out, ensure_ascii=False, indent=1).encode())


def delete_events(s: Session, ids: list[int] | None = None, before: float | None = None) -> int:
    """Apaga eventos e as evidências derivadas deles, e recalcula as notas."""
    from .scoring import refresh

    q = select(Event.id)
    if ids is not None:
        q = q.where(Event.id.in_(ids))
    if before is not None:
        q = q.where(Event.ts < before)
    targets = list(s.scalars(q))
    skills: set[str] = set()
    for i in range(0, len(targets), 500):
        part = targets[i:i + 500]
        skills |= set(s.scalars(select(Evidence.skill).where(Evidence.source == "comando", Evidence.source_id.in_(part))))
        s.execute(delete(Evidence).where(Evidence.source == "comando", Evidence.source_id.in_(part)))
        s.execute(Event.__table__.update().where(Event.resolved_by.in_(part)).values(resolved_by=None))
        s.execute(delete(Event).where(Event.id.in_(part)))
    refresh(s, skills, "remoção de registros")
    return len(targets)


def wipe(s: Session, everything: bool) -> None:
    """Apaga o histórico de estudo; com `everything`, também notas, projetos e demais documentos."""
    for model in (Event, Evidence, ScoreHistory, Card, Attempt, StudySession, AiCache, AiUsage, *([Record] if everything else [])):
        s.execute(delete(model))
    s.execute(delete(Record).where(Record.kind == "chat"))
    sessions.sync(s)


def compact() -> None:
    con = sqlite3.connect(paths.db_file(), timeout=5)
    try:
        con.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        con.execute("VACUUM")
    finally:
        con.close()


def backup(dest: str = "") -> str:
    folder = Path(dest).expanduser() if dest else paths.data() / "backups"
    folder.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = folder / f"kalyps-{time.strftime('%Y%m%d-%H%M%S')}.tar.gz"
    snap = paths.data() / "snapshot.db"
    snap.unlink(missing_ok=True)
    src, dst = sqlite3.connect(paths.db_file(), timeout=5), sqlite3.connect(snap)
    try:
        with dst:
            src.backup(dst)
    finally:
        src.close()
        dst.close()
    try:
        with tarfile.open(target, "w:gz") as tar:
            tar.add(snap, "kalyps.db")
        target.chmod(0o600)
    finally:
        snap.unlink(missing_ok=True)
    return str(target)


def restore(archive: str) -> str:
    """Valida o backup, guarda o estado atual e só então substitui o banco."""
    src = Path(archive).expanduser()
    if not src.is_file():
        raise LookupError("Arquivo de backup inexistente.")
    tmp = paths.data() / "restore.db"
    try:
        with tarfile.open(src, "r:gz") as tar:
            fh = tar.extractfile("kalyps.db")
            if fh is None:
                raise ValueError("O backup não contém o banco de dados.")
            tmp.write_bytes(fh.read())
        con = sqlite3.connect(tmp)
        try:
            if con.execute("PRAGMA integrity_check").fetchone()[0] != "ok" or not con.execute("SELECT 1 FROM alembic_version").fetchone():
                raise ValueError("O banco do backup está corrompido.")
        finally:
            con.close()
        previous = backup()
        db.dispose()
        for suffix in ("-wal", "-shm"):
            Path(f"{paths.db_file()}{suffix}").unlink(missing_ok=True)
        tmp.replace(paths.db_file())
        db.init()
        return previous
    except (tarfile.TarError, KeyError, sqlite3.DatabaseError, EOFError) as exc:
        raise ValueError(f"Backup inválido: {exc}") from None
    finally:
        tmp.unlink(missing_ok=True)


