"""Scoring, file import/export and report checks that don't need Node."""

from __future__ import annotations

import json

import pytest

from sra.content import load_content
from sra.report import report_document
from sra.scoring import score_assessment
from sra.storage import ImportError_, empty_assessment, export_bytes, export_filename, parse_import

SECTIONS, QUESTIONS = load_content()

# The answers behind the original sample report (docs/sample-report.pdf, November 2026).
NO = "TEC-003 TEC-004 ORG-001 POL-001 ADM-009 TEC-007 AI-005 ADM-006 AI-001 AI-006 PHY-004 TEC-005 ADM-011 ADM-003 TEC-002 PHY-005 TEC-008 ADM-004 ORG-002 PHY-003 TEC-006 TEC-009 POL-003".split()
PARTIAL = "ADM-008 ADM-007 DOC-001 DOC-002".split()
NA = "AI-002 AI-003 AI-004".split()


def sample_answers() -> dict:
    return {
        q["id"]: "no" if q["id"] in NO else "partial" if q["id"] in PARTIAL else "na" if q["id"] in NA else "yes"
        for q in QUESTIONS
    }


def test_question_bank_loads():
    assert len(SECTIONS) == 7
    assert len(QUESTIONS) == 38
    assert sum(1 for q in QUESTIONS if q.get("critical")) == 6


def test_sample_report_numbers():
    r = score_assessment(QUESTIONS, sample_answers())
    assert (r["level"], r["score"], r["max"], len(r["findings"])) == ("high", 128, 178, 27)
    counts = {s: sum(1 for f in r["findings"] if f["severity"] == s) for s in ("critical", "high", "medium", "low")}
    assert counts == {"critical": 4, "high": 9, "medium": 5, "low": 9}
    assert [f["id"] for f in r["findings"][:4]] == ["TEC-003", "TEC-004", "ORG-001", "POL-001"]


def test_na_not_allowed_raises():
    q = next(q for q in QUESTIONS if not q.get("allow_na"))
    with pytest.raises(ValueError):
        score_assessment(QUESTIONS, {q["id"]: "na"})


def test_export_import_round_trip():
    state = empty_assessment()
    state["practice"].update(name="Sample Family Practice", assessor="J. Lee", assessorType="internal")
    state["answers"] = sample_answers()
    loaded, dropped = parse_import(export_bytes(state), QUESTIONS)
    assert dropped == 0
    assert loaded["answers"] == state["answers"]
    assert loaded["practice"] == state["practice"]
    assert export_filename(state).startswith("sample-family-practice-")


def test_import_sanitizes():
    q_no_na = next(q for q in QUESTIONS if not q.get("allow_na") and q["id"] not in ("ADM-001", "ADM-002"))
    data = {
        "format": "open-clinic-sra",
        "version": 1,
        "practice": {"name": "x" * 500, "assessorType": "hacker", "assessor": 42},
        "answers": {"ADM-001": "yes", "NOPE-1": "yes", q_no_na["id"]: "na", "ADM-002": "maybe"},
    }
    state, dropped = parse_import(json.dumps(data), QUESTIONS)
    assert state["answers"] == {"ADM-001": "yes"}
    assert dropped == 3
    assert len(state["practice"]["name"]) == 120
    assert state["practice"]["assessorType"] == ""
    assert state["practice"]["assessor"] == ""


@pytest.mark.parametrize(
    "text, message",
    [
        ("not json", "not a valid"),
        ('{"format": "other", "answers": {}}', "not created by"),
        ('{"format": "open-clinic-sra", "version": 99, "answers": {}}', "newer version"),
    ],
)
def test_import_rejects_bad_files(text, message):
    with pytest.raises(ImportError_, match=message):
        parse_import(text, QUESTIONS)


def test_report_escapes_user_text_and_has_sections():
    state = empty_assessment()
    state["practice"]["name"] = '<script>alert("x")</script> Clinic'
    state["answers"] = sample_answers()
    r = score_assessment(QUESTIONS, state["answers"])
    html = report_document(state, SECTIONS, QUESTIONS, r)
    assert "<script>alert" not in html
    assert "&lt;script&gt;" in html
    for heading in ("1. Scope and method", "2. Results by area", "3. Risk profile", "4. Risk management plan", "5. Review and approval"):
        assert heading in html
    assert "72% of measured risk remains (128 of 178 points)" in html
