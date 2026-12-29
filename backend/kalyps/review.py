"""Smart Review: repetição espaçada com FSRS-4.5 e parâmetros padrão publicados."""

import math
import random
import time
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .catalog import CAREERS, CONCEPTS, SKILLS
from .db import Card, Event, Evidence
from .questions import QUESTIONS
from .scoring import add_evidence, refresh
from .settings import get
from .text import count

W = (0.4872, 1.4003, 3.7145, 13.8206, 5.1618, 1.2298, 0.8975, 0.031, 1.6474, 0.1367, 1.0461, 2.1072, 0.0793, 0.3246, 1.587, 0.2272, 2.8755)
DECAY, FACTOR = -0.5, 19 / 81
RETENTION = 0.9
AGAIN, HARD, GOOD, EASY = 1, 2, 3, 4


def retrievability(days: float, stability: float) -> float:
    return (1 + FACTOR * max(days, 0) / stability) ** DECAY


def interval(stability: float) -> float:
    return max(1.0, stability / FACTOR * (RETENTION ** (1 / DECAY) - 1))


def _initial_difficulty(grade: int) -> float:
    return min(10.0, max(1.0, W[4] - (grade - 3) * W[5]))


def next_state(stability: float | None, difficulty: float | None, days: float, grade: int) -> tuple[float, float]:
    if stability is None or difficulty is None:
        return W[grade - 1], _initial_difficulty(grade)
    r = retrievability(days, stability)
    d = W[7] * _initial_difficulty(3) + (1 - W[7]) * (difficulty - W[6] * (grade - 3))
    d = min(10.0, max(1.0, d))
    if grade == AGAIN:
        s = W[11] * difficulty ** -W[12] * ((stability + 1) ** W[13] - 1) * math.exp(W[14] * (1 - r))
        return max(0.1, min(s, stability)), d
    bonus = {HARD: W[15], GOOD: 1.0, EASY: W[16]}[grade]
    s = stability * (1 + math.exp(W[8]) * (11 - difficulty) * stability ** -W[9] * (math.exp(W[10] * (1 - r)) - 1) * bonus)
    return s, d


def present(qid: str) -> dict[str, Any]:
    skill, concept, text, options, _ = QUESTIONS[qid]
    order = list(range(len(options)))
    random.shuffle(order)
    return {"id": qid, "skill": skill, "skill_name": SKILLS[skill][0], "concept": concept, "concept_title": CONCEPTS[concept][0],
            "question": text, "options": [{"id": i, "text": options[i]} for i in order]}


def queue(s: Session, limit: int = 20, skill: str | None = None) -> dict[str, Any]:
    """Vencidas primeiro; depois novas, priorizando erros recentes, prática atual e meta profissional."""
    now = time.time()
    cards = {c.question_id: c for c in s.scalars(select(Card))}
    due = sorted((c for c in cards.values() if c.due <= now and c.question_id in QUESTIONS and (not skill or c.skill == skill)),
                 key=lambda c: retrievability((now - c.last_review) / 86400, c.stability))
    priority: dict[str, float] = {k: 0.0 for k in SKILLS}
    for (skills, outcome, n) in s.execute(select(Event.skills, Event.outcome, func.count()).where(Event.ts > now - 14 * 86400).group_by(Event.skills, Event.outcome)):
        for k in skills:
            priority[k] = priority.get(k, 0) + math.log1p(n) * (1.0 if outcome in ("sucesso", "sem_correspondencia") else 3.0)
    for k, target in CAREERS.get(get(s, "career"), {}).items():
        priority[k] += target / 10
    new = [q for q in QUESTIONS if q not in cards and (not skill or QUESTIONS[q][0] == skill)]
    new.sort(key=lambda q: -priority[QUESTIONS[q][0]])
    ids = [c.question_id for c in due][:limit]
    ids += new[: max(0, min(10, limit - len(ids)))]
    upcoming = min((c.due for c in cards.values() if c.due > now), default=None)
    return {"due": len(due), "new": len(new), "next_due": upcoming, "items": [present(q) for q in ids]}


def answer(s: Session, qid: str, option: int | None, confident: bool = True) -> dict[str, Any]:
    if qid not in QUESTIONS:
        raise LookupError("Pergunta inexistente.")
    skill, concept, _, options, why = QUESTIONS[qid]
    if option is not None and not 0 <= option < len(options):
        raise ValueError("Opção inválida.")
    now, correct = time.time(), option == 0
    grade = AGAIN if not correct else GOOD if confident else HARD
    card = s.get(Card, qid)
    days = (now - card.last_review) / 86400 if card else 0.0
    stability, difficulty = next_state(card.stability if card else None, card.difficulty if card else None, days, grade)
    due = now + (600 if not correct else interval(stability) * 86400)
    if card is None:
        card = Card(question_id=qid, skill=skill, stability=stability, difficulty=difficulty, last_review=now, due=due, reps=0, lapses=0)
        s.add(card)
    else:
        card.stability, card.difficulty, card.last_review, card.due = stability, difficulty, now, due
    card.reps = (card.reps or 0) + 1
    card.lapses = (card.lapses or 0) + (not correct)
    detail = f"{'Acertou' if correct else 'Errou'} questão sobre {CONCEPTS[concept][0]}"
    add_evidence(s, skill, "conceito", float(correct), qid, "revisao", card.reps, detail)
    if days >= 1:  # retenção só pode ser demonstrada após um intervalo real
        add_evidence(s, skill, "retencao", float(correct), qid, "revisao", card.reps, f"{detail} após {count(round(days), 'dia', 'dias')}")
    changes = refresh(s, {skill}, f"revisão: {CONCEPTS[concept][0]}")
    return {"correct": correct, "answer": options[0], "answer_id": 0, "explanation": why, "concept": CONCEPTS[concept][3], "due": due, "changes": changes}


def concept_status(s: Session, skill: str) -> dict[str, list[str]]:
    """Conceitos dominados: última resposta correta. Pendentes: errados ou nunca avaliados."""
    latest: dict[str, float] = {}
    for key, value in s.execute(select(Evidence.key, Evidence.value).where(Evidence.skill == skill, Evidence.indicator == "conceito").order_by(Evidence.ts)):
        if key in QUESTIONS:
            latest[QUESTIONS[key][1]] = min(value, latest.get(QUESTIONS[key][1], 1.0)) if value == 0 else value
    all_ids = [c for c, v in CONCEPTS.items() if v[2] == skill]
    good = [c for c in all_ids if latest.get(c) == 1.0]
    return {"mastered": [CONCEPTS[c][0] for c in good], "pending": [CONCEPTS[c][0] for c in all_ids if c not in good]}
