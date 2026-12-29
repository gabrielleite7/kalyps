"""Recomendações, metas, árvore, grafo de conhecimento, painel da competência e mentor."""

import re
import time
from collections import Counter, defaultdict
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import ai, records, sessions
from .catalog import CAREERS, CONCEPTS, HELP, SKILLS, TOOL_SKILLS, TRACKS
from .challenges import CHALLENGES
from .classify import CORRECTABLE, NEUTRAL, OUTCOMES
from .db import Attempt, Card, Event, Evidence, Record, ScoreHistory
from .diagnose import Diagnosis, diagnose_event, recurring
from .questions import QUESTIONS
from .review import concept_status, present, queue
from .scoring import INDICATORS, radar
from .settings import get
from .text import count, terms


def recommendations(s: Session, scores: list[dict[str, Any]] | None = None, limit: int = 5) -> list[dict[str, Any]]:
    """Cada recomendação cita o dado que a motivou. Sem dados, orienta como começar."""
    scores = scores or radar(s)
    by_id = {x["id"]: x for x in scores}
    out: list[dict[str, Any]] = []
    due = s.scalar(select(func.count()).select_from(Card).where(Card.due <= time.time())) or 0
    if due:
        out.append({"kind": "revisao", "title": f"Revisar {count(due, 'conceito vencido', 'conceitos vencidos')}", "why": "A retenção estimada caiu para 90% ou menos.", "action": "revisoes", "priority": 90})
    for err in recurring(s, 14, 3):
        open_n = err["count"] - err["resolved"]
        if open_n >= 2:
            out.append({"kind": "erro", "title": f"Rever {err['concept_title']}", "why": f"{count(open_n, 'ocorrência', 'ocorrências')} sem correção de '{err['category_label'].lower()}' em {err['tool']} nos últimos 14 dias.", "action": "revisoes", "priority": 60 + min(open_n * 5, 25)})
    solved = {c for (c,) in s.execute(select(Attempt.challenge).where(Attempt.status == "concluido"))}
    practiced = sorted((x for x in scores if x["evidence_count"]), key=lambda x: -x["evidence_count"])
    for x in practiced[:6]:
        have = {i["id"] for i in x["indicators"] if i["value"] is not None}
        # nível 3 só depois da primeira avaliação da competência
        todo = min((k for k, c in CHALLENGES.items() if x["id"] in c.skills and k not in solved and (c.level < 3 or x["score"] is not None)), key=lambda k: CHALLENGES[k].level, default=None)
        if "validado" not in have and todo:
            out.append({"kind": "desafio", "title": f"Desafio: {CHALLENGES[todo].title}", "why": f"{x['name']} tem {count(x['evidence_count'], 'evidência', 'evidências')}, mas nenhum exercício validado.", "action": "desafios", "priority": 55})
        elif "conceito" not in have:
            out.append({"kind": "revisao", "title": f"Questões de {x['name']}", "why": "Há prática registrada, mas o domínio conceitual ainda não foi avaliado.", "action": "revisoes", "priority": 45})
    for skill, target in CAREERS.get(get(s, "career"), {}).items():
        now = by_id[skill]["score"]
        if now is None or now < target:
            out.append({"kind": "meta", "title": f"Avançar em {SKILLS[skill][0]}", "why": f"Sua meta pede {target}; " + ("ainda não há avaliação." if now is None else f"você demonstrou {now:.0f}."), "action": "arvore", "priority": 30 + (target - (now or 0)) / 5})
    if not out and sessions.active(s):
        out.append({"kind": "inicio", "title": "Responder às primeiras questões", "why": "A sessão está ativa. Enquanto você pratica no terminal, as questões avaliam os conceitos.", "action": "revisoes", "priority": 10})
    elif not out:
        out.append({"kind": "inicio", "title": "Iniciar uma sessão de estudo", "why": "Ainda não há dados suficientes para uma recomendação personalizada.", "action": "sessao", "priority": 10})
    seen: set[str] = set()
    unique = [r for r in sorted(out, key=lambda r: -r["priority"]) if not (r["title"] in seen or seen.add(r["title"]))]
    return unique[:limit]


def skill_detail(s: Session, skill: str) -> dict[str, Any]:
    if skill not in SKILLS:
        raise LookupError("Competência inexistente.")
    base = next(x for x in radar(s) if x["id"] == skill)
    evidences = s.scalars(select(Evidence).where(Evidence.skill == skill).order_by(Evidence.ts.desc()).limit(60))
    history = s.scalars(select(ScoreHistory).where(ScoreHistory.skill == skill).order_by(ScoreHistory.ts))
    tools: Counter[str] = Counter()
    errors: Counter[tuple[str, str]] = Counter()
    for tool, outcome, skills in s.execute(select(Event.tool, Event.outcome, Event.skills).order_by(Event.ts.desc()).limit(5000)):
        if skill in TOOL_SKILLS.get(tool, ([], 0))[0]:
            tools[tool] += 1
            if outcome not in NEUTRAL:
                errors[(tool, outcome)] += 1
    goals = [records.to_dict(r) for r in records.listing(s, "meta") if r.data["skill"] == skill and r.data["status"] == "ativa"]
    target = goals[0]["data"]["target"] if goals else CAREERS.get(get(s, "career"), {}).get(skill)
    if target is None and base["score"] is not None:
        target = min(100, int(base["score"] // 10 + 1) * 10)
    solved = {c for (c,) in s.execute(select(Attempt.challenge).where(Attempt.status == "concluido"))}
    return {
        **base, "prerequisites": [{"id": p, "name": SKILLS[p][0]} for p in SKILLS[skill][3]], "related": [{"id": k, "name": v[0]} for k, v in SKILLS.items() if skill in v[3]],
        "evidences": [{"id": e.id, "indicator": INDICATORS[e.indicator], "value": e.value, "weight": e.weight, "detail": e.detail, "source": e.source, "source_id": e.source_id, "ts": e.ts} for e in evidences],
        "history": [{"ts": h.ts, "score": h.score, "reason": h.reason} for h in history], "tools": [{"tool": t, "count": n} for t, n in tools.most_common(12)],
        "errors": [{"tool": t, "label": OUTCOMES[o], "count": n} for (t, o), n in errors.most_common(6)], "concepts": concept_status(s, skill),
        "exercises": [{"id": k, "title": c.title, "solved": k in solved} for k, c in CHALLENGES.items() if skill in c.skills],
        "questions": sum(q[0] == skill for q in QUESTIONS.values()), "next_target": target, "active_seconds": sessions.active_seconds(s, skill=skill),
    }


def tree(s: Session) -> dict[str, Any]:
    scores = {x["id"]: x for x in radar(s)}

    def status(k: str) -> str:
        v = scores[k]["score"]
        return "nao_avaliada" if v is None else "dominada" if v >= 60 else "desenvolvimento"

    career = get(s, "career")
    gaps = sorted(((k, t, scores[k]["score"]) for k, t in CAREERS.get(career, {}).items() if (scores[k]["score"] or 0) < t), key=lambda x: (SKILLS[x[0]][2], (x[2] or 0) - x[1]))
    path: list[str] = []

    def visit(k: str) -> None:  # pré-requisitos antes da competência
        for p in SKILLS[k][3]:
            if status(p) != "dominada":
                visit(p)
        if k not in path:
            path.append(k)

    for k, *_ in gaps:
        visit(k)
    return {
        "nodes": [{"id": k, "name": v[0], "category": v[1], "level": v[2], "status": status(k), "score": scores[k]["score"]} for k, v in SKILLS.items()],
        "links": [{"source": p, "target": k} for k, v in SKILLS.items() for p in v[3]], "tracks": TRACKS, "careers": CAREERS, "career": career,
        "path": [{"id": k, "name": SKILLS[k][0], "score": scores[k]["score"], "target": CAREERS[career].get(k), "status": status(k)} for k in path],
    }


def graph(s: Session, until: float | None = None) -> dict[str, Any]:
    """Conceitos de referência ligados ao que você realmente fez. `evidences` = 0 indica nó só de referência."""
    nodes: dict[str, dict[str, Any]] = {}
    links: set[tuple[str, str]] = set()
    until = until or time.time() + 1

    def node(nid: str, name: str, kind: str, skill: str, **kw: Any) -> None:
        nodes.setdefault(nid, {"id": nid, "name": name, "kind": kind, "skill": skill, "category": SKILLS[skill][1] if skill in SKILLS else "Transversal", "evidences": 0, "first": None, **kw})

    for k, (title, kind, skill, body, related) in CONCEPTS.items():
        node(k, title, kind, skill, text=body)
        links.update((k, r) for r in related)
    for key, value, ts in s.execute(select(Evidence.key, Evidence.value, Evidence.ts).where(Evidence.indicator == "conceito", Evidence.ts <= until)):
        if key in QUESTIONS and value:
            n = nodes[QUESTIONS[key][1]]
            n["evidences"] += 1
            n["first"] = min(n["first"] or ts, ts)
    rows = s.execute(select(Event.tool, Event.outcome, func.count(), func.min(Event.ts)).where(Event.ts <= until).group_by(Event.tool, Event.outcome)).all()
    for tool, outcome, n, first in rows:
        if tool not in TOOL_SKILLS or TOOL_SKILLS[tool][1] < 0.3:
            continue
        nid = f"t:{tool}"
        node(nid, tool, "ferramenta", TOOL_SKILLS[tool][0][0])
        nodes[nid]["evidences"] += n
        nodes[nid]["first"] = min(nodes[nid]["first"] or first, first)
        for c in HELP[tool].concepts if tool in HELP else []:
            links.add((nid, c))
        if outcome not in NEUTRAL:
            eid = f"e:{outcome}"
            node(eid, OUTCOMES[outcome], "erro", "problemas")
            nodes[eid]["evidences"] += n
            nodes[eid]["first"] = min(nodes[eid]["first"] or first, first)
            links.add((eid, nid))
    for a, ts in s.execute(select(Attempt.challenge, Attempt.finished_at).where(Attempt.status == "concluido", Attempt.finished_at <= until)):
        c = CHALLENGES[a]
        node(f"x:{a}", c.title, "exercicio", c.skills[0], first=ts)
        nodes[f"x:{a}"]["evidences"] += 1
        concept = next((k for k, v in CONCEPTS.items() if v[2] == c.skills[0]), None)
        if concept:
            links.add((f"x:{a}", concept))
    kinds = {"nota": "anotação", "projeto": "projeto", "atividade": "laboratório", "modulo": "módulo"}
    for r in s.scalars(select(Record).where(Record.kind.in_(kinds), Record.created_at <= until)):
        skills = r.data.get("skills") or ([r.data["skill"]] if r.data.get("skill") else [])
        rid = f"r:{r.id}"
        node(rid, r.title, kinds[r.kind], skills[0] if skills else "problemas", first=r.created_at)
        nodes[rid]["evidences"] = 1
        body = f"{r.title} {' '.join(str(v) for v in r.data.values())}".lower()
        for k, v in CONCEPTS.items():
            if len(v[0]) > 2 and re.search(rf"\b{re.escape(v[0].lower())}\b", body) or f"[[{v[0].lower()}]]" in body:
                links.add((rid, k))
    return {"nodes": list(nodes.values()), "links": [{"source": a, "target": b} for a, b in links if a in nodes and b in nodes]}


def progress(s: Session, days: int = 90) -> dict[str, Any]:
    since = time.time() - days * 86400
    per_day: dict[str, dict[str, int]] = defaultdict(lambda: {"commands": 0, "errors": 0})
    for ts, outcome in s.execute(select(Event.ts, Event.outcome).where(Event.ts > since)):
        d = per_day[time.strftime("%Y-%m-%d", time.localtime(ts))]
        d["commands"] += 1
        d["errors"] += outcome not in NEUTRAL
    hist = s.scalars(select(ScoreHistory).where(ScoreHistory.ts > since, ScoreHistory.score.is_not(None)).order_by(ScoreHistory.ts))
    series: dict[str, list[list[float]]] = defaultdict(list)
    for h in hist:
        series[h.skill].append([h.ts, h.score or 0])
    return {"days": [{"day": d, **v} for d, v in sorted(per_day.items())], "series": [{"id": k, "name": SKILLS[k][0], "points": v} for k, v in series.items()], "active_seconds": sessions.active_seconds(s)}


# --- Mentor ---------------------------------------------------------------------------------

MODES = {"professor": "Professor", "mentor": "Mentor", "examinador": "Examinador", "silencioso": "Silencioso", "revisao": "Revisão"}
_STOP = set(terms("que como para por uma com não isso qual quais onde fazer funciona funcionam serve sobre explique explica the dos das erro entendi entendo quero saber preciso ajuda "
                 "aprender porque quando meu minha esse essa este esta deu dando comando usar uso são tem faz um no na do da de em se eu"))


def _find_concepts(question: str) -> list[str]:
    words = [w for w in dict.fromkeys(terms(question)) if w not in _STOP]
    scored: dict[str, int] = {}
    weak: dict[str, int] = {}
    for k, v in CONCEPTS.items():
        key, title, body = " ".join(terms(k)), set(terms(v[0])) | set(terms(k)), {w for w in terms(v[3]) if len(w) > 3}
        strong = sum(5 if w == key else 3 for w in words if w in title)
        extra = len(set(words) & body)
        if strong:
            scored[k] = strong + extra
        elif extra:
            weak[k] = extra
    for tool in _tools_in(question):
        for i, k in enumerate(HELP[tool].concepts):
            scored[k] = scored.get(k, 0) + (6 if i == 0 else 2)
    if not scored:  # só menção no texto: aceita se não houver ambiguidade
        best = max(weak.values(), default=0)
        scored = {k: n for k, n in weak.items() if n == best and (n > 1 or len(weak) == 1)}
    return sorted(scored, key=lambda k: -scored[k])[:3]


def _tools_in(question: str) -> list[str]:
    return [w for w in dict.fromkeys(re.findall(r"[a-z][\w-]+", question.lower())) if w in HELP]


def _last_error(s: Session, question: str) -> Diagnosis | None:
    """'Não entendi o erro do chmod' se refere ao que acabou de acontecer no terminal."""
    if "erro" not in terms(question):
        return None
    q = select(Event).where(Event.outcome.in_(CORRECTABLE)).order_by(Event.id.desc()).limit(1)
    if tools := _tools_in(question):
        q = q.where(Event.tool.in_(tools))
    ev = s.scalar(q)
    return diagnose_event(s, ev) if ev else None


def summary(s: Session, hours: int = 24) -> str:
    since = time.time() - hours * 3600
    rows = s.execute(select(Event.tool, Event.outcome).where(Event.ts > since)).all()
    if not rows:
        return f"Nenhum evento registrado nas últimas {hours} horas."
    tools, errors = Counter(t for t, _ in rows), Counter(OUTCOMES[o] for _, o in rows if o not in NEUTRAL)
    text = f"Nas últimas {hours} horas: {count(len(rows), 'comando', 'comandos')}. Mais usados: {', '.join(f'{t} ({n})' for t, n in tools.most_common(5))}."
    if errors:
        text += f" Resultados a rever: {', '.join(f'{e} ({n})' for e, n in errors.most_common(3))}."
    return text


def mentor(s: Session, question: str, mode: str) -> dict[str, Any]:
    if mode not in MODES:
        raise ValueError("Modo desconhecido.")
    question = question.strip()
    if mode == "silencioso":
        return {"text": summary(s), "source": "seus registros", "quiz": None}
    found = _find_concepts(question)
    skill = CONCEPTS[found[0]][2] if found else None
    if mode in ("examinador", "revisao"):
        if mode == "revisao":
            items = queue(s, 1)["items"]
        else:
            pool = [q for q, v in QUESTIONS.items() if v[1] in found] or [q for q, v in QUESTIONS.items() if v[0] == skill]
            items = [present(pool[0])] if pool else queue(s, 1)["items"]
        if not items:
            return {"text": "Nenhuma revisão pendente agora.", "source": "FSRS", "quiz": None}
        return {"text": "Responda sem consultar. A resposta conta como evidência conceitual.", "source": "banco de perguntas", "quiz": items[0]}
    if not question:
        raise ValueError("Escreva uma pergunta.")
    scores = {x["id"]: x["score"] for x in radar(s)}
    level = scores.get(skill or "", None)
    depth = "iniciante, ainda sem avaliação" if level is None else "iniciante" if level < 30 else "intermediário" if level < 60 else "avançado"
    if get(s, "ai")["enabled"]:
        style = ("Explique em detalhe, com uma analogia, um exemplo seguro e um exercício curto." if mode == "professor"
                 else "NÃO entregue a resposta. Dê uma pista por vez e termine com uma pergunta que leve o aluno ao próximo passo.")
        previous = [f"{r.data['role']}: {r.data['body'][:400]}" for r in reversed(records.listing(s, "chat", limit=4))]
        try:
            r = ai.ask(f"Aluno de nível {depth}. {style}\n\nPergunta: {question}", "\n".join(previous), ai.route(question))
            return {"text": r["text"], "source": f"{r['agent']} · {r['model']}" + (" · cache" if r["cached"] else ""), "quiz": None}
        except ai.AiError as exc:
            note = f"\n\n(IA indisponível: {exc} Resposta da base local.)"
    else:
        note = ""
    err = _last_error(s, question)
    if err:
        if mode == "professor":
            text = f"Seu último erro com {err.tool}:\n    {err.command}\n\nCausa provável: {err.cause}. {err.explanation}\n\n" + "\n".join(f"• {f}" for f in err.fixes) + f"\n\nConceito: {err.concept_title}. {CONCEPTS[err.concept][3]}"
        else:
            text = (f"Seu último erro com {err.tool} foi:\n    {err.command}\n\nAntes da explicação, pense:\n\n1. O que você esperava que esse comando fizesse?\n2. O que cada parte dele significa? Confira com 'kalyps ajuda {err.tool}'."
                    f"\n3. Como {err.concept_title} pode explicar o resultado?\n\nEscreva sua hipótese. Para ver a causa provável, use 'kalyps why {err.event_id}' ou o modo Professor.")
        return {"text": text + note, "source": "seus registros e base local", "quiz": None}
    if not found:
        return {"text": "Não encontrei esse assunto na base local. Tente citar o conceito ou a ferramenta, use 'kalyps ajuda <ferramenta>' ou ative a IA em Integrações." + note, "source": "base local", "quiz": None}
    title, _, sk, body, related = CONCEPTS[found[0]]
    links = ", ".join(CONCEPTS[r][0] for r in related)
    asked = _tools_in(question)
    tools = asked + [t for t, h in HELP.items() if found[0] in h.concepts and t not in asked]
    ex = min((c for c in CHALLENGES.values() if sk in c.skills), key=lambda c: c.level, default=None)
    if mode == "professor":
        text = "".join(f"{t}: {HELP[t].what} {HELP[t].when}\n\n" for t in asked[:1]) + f"{title}: {body}" + (f"\n\nConceitos ligados: {links}." if links else "")
        for t in tools[:2]:
            if HELP[t].examples:
                cmd, desc = HELP[t].examples[0]
                text += f"\n\nExemplo com {t}:\n    {cmd}\n{desc[0].upper() + desc[1:]}."
        if ex:
            text += f"\n\nPara praticar: desafio '{ex.title}'."
    else:
        text = f"Seu tema parece ser {title}. Antes da explicação, pense:\n\n1. O que você esperava que acontecesse?\n2. " + (f"Como {title} se relaciona com {links}?" if links else f"Em que parte do que você fez {title} aparece?")
        if tools:
            text += f"\n3. Que informação '{tools[0]}' poderia mostrar?"
        text += "\n\nEscreva sua hipótese. Se quiser a explicação completa, mude para o modo Professor."
    return {"text": text + note, "source": "base local", "quiz": None}
