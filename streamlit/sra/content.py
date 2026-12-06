"""Loads the shared question bank from content/ at the repository root.

The browser app and this Streamlit app read the same YAML files, so a change to
a question updates both apps.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import yaml

CONTENT_DIR = Path(__file__).resolve().parents[2] / "content"


class _Loader(yaml.SafeLoader):
    """SafeLoader that keeps dates such as 2026-11-08 as strings (like js-yaml's JSON_SCHEMA)."""


_Loader.yaml_implicit_resolvers = {
    first: [(tag, rx) for tag, rx in resolvers if tag != "tag:yaml.org,2002:timestamp"]
    for first, resolvers in yaml.SafeLoader.yaml_implicit_resolvers.items()
}


def _load(path: Path):
    with path.open(encoding="utf-8") as fh:
        return yaml.load(fh, Loader=_Loader)  # noqa: S506 - SafeLoader subclass


@lru_cache(maxsize=1)
def load_content(content_dir: Path = CONTENT_DIR) -> tuple[list[dict], list[dict]]:
    """Return (sections, questions). Retired questions are left out, as in the browser build."""
    sections = _load(content_dir / "sections.yaml")["sections"]
    questions: list[dict] = []
    for s in sections:
        data = _load(content_dir / "questions" / s["file"])
        for q in data["questions"]:
            if not q.get("retired"):
                questions.append({**q, "section": data["section"]})
    return [{k: v for k, v in s.items() if k != "file"} for s in sections], questions
