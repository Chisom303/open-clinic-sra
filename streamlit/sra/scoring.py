"""Scoring engine: a line-for-line Python port of src/scoring.mjs.

Pure functions only. tests/test_parity.py checks that this produces exactly
the same results as the JavaScript engine. If you change one, change both.
See docs/methodology.md for the plain-language explanation.
"""

from __future__ import annotations

import math

YES, PARTIAL, NO, NA = "yes", "partial", "no", "na"

# Share of a question's risk that remains for each answer.
RESIDUAL = {YES: 0.0, PARTIAL: 0.5, NO: 1.0}

# Overall rating thresholds, as a share of maximum possible risk.
THRESHOLDS = {"medium": 0.15, "high": 0.4}

LEVELS = ["low", "medium", "high"]


def _max_level(a: str, b: str) -> str:
    return a if LEVELS.index(a) >= LEVELS.index(b) else b


def inherent_risk(q: dict) -> int:
    """Risk of a question if fully unaddressed: likelihood x impact (1-9)."""
    return q["likelihood"] * q["impact"]


def severity(risk: float) -> str:
    """Map a 1-9 risk value to a finding severity."""
    if risk >= 6:
        return "high"
    if risk >= 3:
        return "medium"
    return "low"


def _level_from_ratio(ratio: float) -> str:
    if ratio >= THRESHOLDS["high"]:
        return "high"
    if ratio >= THRESHOLDS["medium"]:
        return "medium"
    return "low"


def js_round(x: float) -> int:
    """Math.round from JavaScript (halves round up), so percentages match the browser app."""
    return math.floor(x + 0.5)


def score_assessment(questions: list[dict], answers: dict[str, str]) -> dict:
    sections: dict[str, dict] = {}
    findings: list[dict] = []
    unanswered: list[str] = []
    score = 0.0
    max_risk = 0
    critical_floor = "low"

    for q in questions:
        if q.get("retired"):
            continue
        a = answers.get(q["id"])
        section = sections.setdefault(q["section"], {"score": 0.0, "max": 0})

        if a in (None, ""):
            unanswered.append(q["id"])
            continue
        if a == NA:
            if not q.get("allow_na"):
                raise ValueError(f'Question {q["id"]} does not allow "N/A".')
            continue  # excluded from both numerator and denominator
        if a not in RESIDUAL:
            raise ValueError(f'Invalid answer "{a}" for {q["id"]}.')

        risk = inherent_risk(q)
        residual = risk * RESIDUAL[a]
        section["max"] += risk
        section["score"] += residual
        max_risk += risk
        score += residual

        if residual > 0:
            findings.append(
                {
                    "id": q["id"],
                    "section": q["section"],
                    "text": q["text"],
                    "answer": a,
                    "risk": risk,
                    "residual": residual,
                    # Severity reflects the risk that remains, so labels match the priority order.
                    "severity": "critical" if q.get("critical") and a == NO else severity(residual),
                    "critical": bool(q.get("critical")),
                    "citation": q["citation"],
                    "why": q["why"],
                    "fix": q["fix"],
                    "fix_within_days": q["fix_within_days"],
                    "likelihood": q["likelihood"],
                    "impact": q["impact"],
                }
            )
            if q.get("critical"):
                critical_floor = _max_level(critical_floor, "high" if a == NO else "medium")

    for s in sections.values():
        s["ratio"] = 0 if s["max"] == 0 else s["score"] / s["max"]
        s["level"] = _level_from_ratio(s["ratio"])

    ratio = 0 if max_risk == 0 else score / max_risk
    level = _max_level(_level_from_ratio(ratio), critical_floor)

    # Remediation priority: critical first, then highest residual risk, then shortest deadline.
    findings.sort(
        key=lambda f: (f["severity"] != "critical", -f["residual"], f["fix_within_days"], f["id"])
    )

    return {
        "level": level,
        "ratio": ratio,
        "score": score,
        "max": max_risk,
        "sections": sections,
        "findings": findings,
        "critical_findings": [f for f in findings if f["severity"] == "critical"],
        "unanswered": unanswered,
        "complete": not unanswered,
    }
