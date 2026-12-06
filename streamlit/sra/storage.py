"""Assessment files: the same JSON format as the browser app (src/app/storage.js).

A file saved in either app can be loaded in the other.
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone

FORMAT = "open-clinic-sra"
FORMAT_VERSION = 1
ASSESSOR_TYPES = ("internal", "external")


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def empty_assessment() -> dict:
    now = now_iso()
    return {
        "format": FORMAT,
        "version": FORMAT_VERSION,
        "practice": {"name": "", "assessor": "", "securityOfficer": "", "assessorType": ""},
        "startedAt": now,
        "updatedAt": now,
        "answers": {},
    }


def export_bytes(state: dict) -> bytes:
    return json.dumps(state, indent=2, ensure_ascii=False).encode("utf-8")


def export_filename(state: dict, today: datetime | None = None) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", (state["practice"].get("name") or "practice").lower()).strip("-")
    d = today or datetime.now()
    return f"{slug or 'practice'}-{d:%Y-%m-%d}.assessment.json"


class ImportError_(ValueError):
    """Raised when a file can't be loaded. The message is safe to show to users."""


def parse_import(text: str | bytes, questions: list[dict]) -> tuple[dict, int]:
    """Parse and sanitize an imported file. Unknown question IDs and invalid answers are dropped."""
    try:
        data = json.loads(text)
    except (ValueError, UnicodeDecodeError) as exc:
        raise ImportError_("That file is not a valid assessment file.") from exc
    if not isinstance(data, dict) or data.get("format") != FORMAT or not isinstance(data.get("answers"), dict):
        raise ImportError_("That file was not created by Open Clinic SRA.")
    version = data.get("version")
    if isinstance(version, (int, float)) and version > FORMAT_VERSION:
        raise ImportError_("That file was created by a newer version of this tool. Please update.")

    by_id = {q["id"]: q for q in questions}
    answers: dict[str, str] = {}
    dropped = 0
    for qid, a in data["answers"].items():
        q = by_id.get(qid)
        ok = q is not None and (a in ("yes", "partial", "no") or (q.get("allow_na") and a == "na"))
        if ok:
            answers[qid] = a
        else:
            dropped += 1

    practice = data.get("practice") if isinstance(data.get("practice"), dict) else {}

    def s(v) -> str:
        return v[:120] if isinstance(v, str) else ""

    state = empty_assessment()
    state["practice"] = {
        "name": s(practice.get("name")),
        "assessor": s(practice.get("assessor")),
        "securityOfficer": s(practice.get("securityOfficer")),
        "assessorType": practice.get("assessorType") if practice.get("assessorType") in ASSESSOR_TYPES else "",
    }
    state["startedAt"] = s(data.get("startedAt")) or now_iso()
    state["answers"] = answers
    return state, dropped
