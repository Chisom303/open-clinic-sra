"""Plain-language definitions for terms used in the assessment (port of src/app/glossary.js)."""

from __future__ import annotations

import html
import re

TERMS = [
    {"term": "EHR", "name": "Electronic health record", "def": "The software your practice uses to keep patient charts and records, whether hosted in the cloud or on your own computers."},
    {"term": "ePHI", "name": "Electronic protected health information", "def": "Any patient health information stored or sent electronically: charts, billing records, emails, scans, appointment details."},
    {"term": "PHI", "name": "Protected health information", "def": "Health information that can identify a patient, in any form: electronic, paper, or spoken."},
    {"term": "BAA", "name": "Business Associate Agreement", "def": "A contract HIPAA requires with any outside company that handles patient information for you, such as your EHR vendor, billing company, or IT provider."},
    {"term": "MFA", "name": "Multi-factor authentication", "def": "Signing in with a password plus a second step, such as a code from a phone app or text message."},
    {"term": "HIPAA", "name": "Health Insurance Portability and Accountability Act", "def": "The U.S. law whose Security Rule requires practices to protect electronic patient information and assess the risks to it."},
]

# Terms marked inline. HIPAA is common enough to leave unmarked; it is in the glossary lists.
_INLINE = {"EHR": 0, "EHRs": 0, "ePHI": 1, "PHI": 2, "BAA": 3, "BAAs": 3, "MFA": 4}
_PATTERN = re.compile(r"\b(EHRs?|ePHI|PHI|BAAs?|MFA)\b")


def esc(s) -> str:
    return html.escape("" if s is None else str(s), quote=True)


def annotate(escaped_html: str) -> str:
    """Wrap known terms in already-escaped text with a hover/tap definition."""

    def repl(m: re.Match) -> str:
        word = m.group(1)
        t = TERMS[_INLINE[word]]
        return f'<abbr class="term" tabindex="0" title="{esc(t["name"] + ": " + t["def"])}">{word}</abbr>'

    return _PATTERN.sub(repl, escaped_html)


def glossary_list(class_name: str = "glossary") -> str:
    items = "".join(
        f'<div><dt>{t["term"]}</dt><dd><strong>{t["name"]}.</strong> {esc(t["def"])}</dd></div>' for t in TERMS
    )
    return f'<dl class="{class_name}">{items}</dl>'
