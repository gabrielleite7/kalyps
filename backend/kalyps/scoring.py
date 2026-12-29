"""Motor de pontuação transparente.

nota = soma(peso_i * valor_i), com indicador sem evidência valendo 0 e somando ao
intervalo de incerteza. Assim a nota é um piso demonstrado: [nota, nota + peso sem evidência].
Abaixo do mínimo de evidências a competência fica "Ainda não avaliada".
"""

import math
import time
from collections import defaultdict
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from .catalog import SKILLS
from .db import Evidence, ScoreHistory
from .settings import get

INDICATORS: dict[str, str] = {
    "pratica": "Aplicação prática correta",
    "independencia": "Resolução independente",
    "conceito": "Domínio conceitual",
    "validado": "Exercícios validados",
    "correcao": "Correção de erros",
    "retencao": "Retenção de conhecimento",
    "consistencia": "Consistência de estudos",
}
MIN_EVIDENCES = 5
MIN_COVERAGE = 0.25
# Evidência necessária para saturar cada indicador de amplitude (constante da curva 1-e^-x/k).
_K = {"pratica": 12.0, "independencia": 3.0, "correcao": 4.0}


def _latest_by_key(rows: list[Evidence]) -> dict[str, Evidence]:
    latest: dict[str, Evidence] = {}
    for r in sorted(rows, key=lambda e: e.ts):
        latest[r.key] = r
    return latest


def _breadth(rows: list[Evidence], k: float) -> float:
    """Conta usos DISTINTOS: repetir o mesmo comando não aumenta o valor."""
    best: dict[str, float] = {}
    for r in rows:
        best[r.key] = max(best.get(r.key, 0.0), r.value * r.weight)
    return 1 - math.exp(-sum(best.values()) / k)


def _accuracy(rows: list[Evidence]) -> float:
    """Média do resultado mais recente por item, encolhida quando há poucos itens."""
    latest = _latest_by_key(rows).values()
    total = sum(r.weight for r in latest)
    return sum(r.value * r.weight for r in latest) / (total + 1.0) if total else 0.0


def compute(rows: list[Evidence], weights: dict[str, float], now: float | None = None) -> dict[str, Any]:
    now = now or time.time()
    total_w = sum(weights.values()) or 1.0
    groups: dict[str, list[Evidence]] = defaultdict(list)
    for r in rows:
        groups[r.indicator].append(r)
    days = {int(r.ts // 86400) for r in rows if now - r.ts < 28 * 86400}
    detail, score, coverage = [], 0.0, 0.0
    for name, label in INDICATORS.items():
        w = weights.get(name, 0.0) / total_w
        items = groups.get(name, [])
        value: float | None = None
        if name == "consistencia":
            value = min(1.0, len(days) / 12) if days else None  # 3 dias por semana durante 4 semanas
        elif items:
            value = _breadth(items, _K[name]) if name in _K else _accuracy(items)
        if value is not None:
            score += w * value
            coverage += w
        detail.append({"id": name, "label": label, "weight": round(w * 100, 1), "value": None if value is None else round(value * 100, 1), "evidences": len(days) if name == "consistencia" else len(items)})
    distinct = len({(r.indicator, r.key) for r in rows})
    rated = distinct >= MIN_EVIDENCES and coverage >= MIN_COVERAGE
    confidence = coverage * (1 - math.exp(-distinct / 12))
    return {
        "score": round(score * 100, 1) if rated else None, "upper": round((score + 1 - coverage) * 100, 1) if rated else None,
        "coverage": round(coverage, 3), "confidence": round(confidence, 3), "evidence_count": distinct,
        "missing": max(0, MIN_EVIDENCES - distinct), "indicators": detail, "last": max((r.ts for r in rows), default=None),
    }


def radar(s: Session, at: float | None = None) -> list[dict[str, Any]]:
    weights = get(s, "weights")
    q = select(Evidence)
    if at:
        q = q.where(Evidence.ts <= at)
    groups: dict[str, list[Evidence]] = defaultdict(list)
    for r in s.scalars(q):
        groups[r.skill].append(r)
    return [{"id": k, "name": v[0], "category": v[1], "level": v[2], **compute(groups.get(k, []), weights, at)} for k, v in SKILLS.items()]


def add_evidence(s: Session, skill: str, indicator: str, value: float, key: str, source: str, source_id: int, detail: str, weight: float = 1.0, ts: float | None = None) -> None:
    if skill not in SKILLS or indicator not in INDICATORS:
        raise ValueError(f"evidência inválida: {skill}/{indicator}")
    s.add(Evidence(skill=skill, indicator=indicator, value=max(0.0, min(1.0, value)), weight=weight, key=key[:300], source=source, source_id=source_id, detail=detail, ts=ts or time.time()))


def refresh(s: Session, skills: set[str], reason: str) -> list[dict[str, Any]]:
    """Recalcula e grava no histórico apenas o que mudou."""
    if not skills:
        return []
    s.flush()
    weights = get(s, "weights")
    changed = []
    for skill in skills:
        rows = list(s.scalars(select(Evidence).where(Evidence.skill == skill)))
        now = compute(rows, weights)
        last = s.scalar(select(ScoreHistory).where(ScoreHistory.skill == skill).order_by(ScoreHistory.id.desc()).limit(1))
        if (last.score if last else None) != now["score"]:
            s.add(ScoreHistory(skill=skill, score=now["score"], confidence=now["confidence"], coverage=now["coverage"], reason=reason[:200]))
            changed.append({"skill": skill, "name": SKILLS[skill][0], "from": last.score if last else None, "to": now["score"]})
    return changed
