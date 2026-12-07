"""The Python engine must give exactly the same results as the browser app's JavaScript engine.

Runs src/scoring.mjs and src/app/visuals.js through Node on many answer sets and compares.
Skipped if Node or the JavaScript dependencies aren't installed (run `npm ci` at the repo root).
"""

from __future__ import annotations

import json
import random
import shutil
import subprocess
from pathlib import Path

import pytest

from sra.content import load_content
from sra.scoring import score_assessment
from sra.visuals import area_bars, heat_map, timeline

REPO = Path(__file__).resolve().parents[2]
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(
    NODE is None or not (REPO / "node_modules" / "js-yaml").exists(),
    reason="needs Node.js and `npm ci` at the repository root",
)


def answer_sets() -> list[dict]:
    _, questions = load_content()
    rng = random.Random(20261206)
    sets: list[dict] = [{}]  # nothing answered
    sets.append({q["id"]: "yes" for q in questions})
    sets.append({q["id"]: "no" for q in questions})
    sets.append({q["id"]: "partial" for q in questions})
    sets.append({q["id"]: ("na" if q.get("allow_na") else "yes") for q in questions})
    for _ in range(300):
        answers = {}
        for q in questions:
            options = ["yes", "partial", "no", None] + (["na"] if q.get("allow_na") else [])
            a = rng.choice(options)
            if a:
                answers[q["id"]] = a
        sets.append(answers)
    return sets


@pytest.fixture(scope="module")
def reference():
    sets = answer_sets()
    proc = subprocess.run(
        [NODE, str(Path(__file__).with_name("js_reference.mjs"))],
        input=json.dumps(sets),
        capture_output=True,
        text=True,
        check=True,
        cwd=REPO,
    )
    return list(zip(sets, json.loads(proc.stdout)))


def test_scores_match_javascript(reference):
    _, questions = load_content()
    for answers, js in reference:
        py = score_assessment(questions, answers)
        r = js["result"]
        assert py["level"] == r["level"]
        assert py["ratio"] == pytest.approx(r["ratio"], abs=1e-12)
        assert py["score"] == pytest.approx(r["score"])
        assert py["max"] == r["max"]
        assert py["unanswered"] == r["unanswered"]
        assert py["complete"] == r["complete"]
        assert [(f["id"], f["severity"], f["answer"]) for f in py["findings"]] == [
            (f["id"], f["severity"], f["answer"]) for f in r["findings"]
        ]
        for sid, s in r["sections"].items():
            assert py["sections"][sid]["level"] == s["level"]
            assert py["sections"][sid]["max"] == s["max"]
            assert py["sections"][sid]["score"] == pytest.approx(s["score"])


def test_charts_match_javascript(reference):
    sections, questions = load_content()
    for answers, js in reference:
        py = score_assessment(questions, answers)
        assert heat_map(py["findings"]) == js["heatMap"]
        assert timeline(py["findings"]) == js["timeline"]
        assert area_bars(sections, py["sections"]) == js["areaBars"]
