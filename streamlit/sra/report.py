"""The signed report as a standalone, printable HTML page (port of viewReport in src/app/main.js).

It embeds src/app/styles.css, so it looks and prints the same as the browser app's report.
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from .glossary import annotate, esc, glossary_list
from .scoring import js_round
from .visuals import area_bars, heat_map, timeline

STYLES = Path(__file__).resolve().parents[2] / "src" / "app" / "styles.css"

LEVEL_LABEL = {"low": "Low risk", "medium": "Medium risk", "high": "High risk"}
ANSWER_LABEL = {"yes": "Yes", "partial": "Partially", "no": "No", "na": "N/A"}
SEVERITY_LABEL = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}
ASSESSOR_TYPE = {"internal": "Practice staff", "external": "Outside consultant"}


def parse_iso(iso: str) -> datetime:
    try:
        return datetime.fromisoformat(iso.replace("Z", "+00:00"))
    except (AttributeError, ValueError):
        return datetime.now()


def fmt_date(d: datetime) -> str:
    return f"{d:%B} {d.day}, {d.year}"


def _add_year(d: datetime) -> datetime:
    try:
        return d.replace(year=d.year + 1)
    except ValueError:  # 29 February
        return d.replace(year=d.year + 1, day=28)


def _num(x: float) -> str:
    """Like JavaScript's +x.toFixed(1): 128.0 -> '128', 12.5 -> '12.5'."""
    return f"{round(x, 1):g}"


def report_article(state: dict, sections: list[dict], questions: list[dict], r: dict) -> str:
    practice = state["practice"]
    name = practice.get("name") or "[Practice name not entered]"
    assessed = parse_iso(state.get("updatedAt", ""))
    next_review = _add_year(assessed)
    findings = r["findings"]

    def count(sev: str) -> int:
        return sum(1 for f in findings if f["severity"] == sev)

    assessor_type = ASSESSOR_TYPE.get(practice.get("assessorType"), "")
    rows = "".join(
        f"""<tr>
        <td class="num">{i + 1}</td>
        <td><span class="badge {f["severity"]}">{SEVERITY_LABEL[f["severity"]]}</span></td>
        <td><strong>{annotate(esc(f["text"]))}</strong><br /><span class="cite">{esc(f["id"])} · {esc(f["citation"])} · Answer: {ANSWER_LABEL[f["answer"]]}</span><br />{annotate(esc(f["fix"]))}</td>
        <td>{f["fix_within_days"]} days</td>
        <td class="blank"></td>
        <td class="blank"></td>
      </tr>"""
        for i, f in enumerate(findings)
    )
    empty = {"ratio": 0, "level": "low", "max": 0}
    section_rows = ""
    for s in sections:
        sc = r["sections"].get(s["id"], empty)
        qs = [q for q in questions if q["section"] == s["id"]]
        na = sum(1 for q in qs if state["answers"].get(q["id"]) == "na")
        pct = f'{js_round(sc["ratio"] * 100)}%' if sc["max"] else "—"
        rating = LEVEL_LABEL[sc["level"]] if sc["max"] else "Not assessed"
        section_rows += f"""<tr><th scope="row">{esc(s["title"])}</th><td class="num">{len(qs)}</td><td class="num">{na}</td>
        <td class="num">{pct}</td>
        <td>{rating}</td></tr>"""

    n = 4 if findings else 3
    risk_profile = (
        f"""<section>
      <h2>3. Risk profile</h2>
      <div class="viz-grid">{heat_map(findings)}{timeline(findings)}</div>
    </section>"""
        if findings
        else ""
    )
    plan = (
        f"""<p>Findings in priority order. Assign an owner and target date to each, and record completion.</p>
        <table class="report-table plan"><thead><tr><th>#</th><th>Severity</th><th>Finding and remediation</th><th>Due in</th><th>Owner</th><th>Done (date)</th></tr></thead><tbody>{rows}</tbody></table>"""
        if rows
        else "<p>No gaps were identified in the safeguards assessed.</p>"
    )
    assessor_line = esc(practice.get("assessor") or "—") + (
        f'<br /><span class="cite">{assessor_type}</span>' if assessor_type else ""
    )

    return f"""<article class="report">
    <header class="report-cover">
      <p class="confidential">Confidential — contains details of security safeguards</p>
      <p class="eyebrow">HIPAA Security Rule · Security Risk Analysis</p>
      <h1>{esc(name)}</h1>
      <dl class="meta">
        <div><dt>Assessment date</dt><dd>{esc(fmt_date(assessed))}</dd></div>
        <div><dt>Next review due</dt><dd>{esc(fmt_date(next_review))}</dd></div>
        <div><dt>Completed by</dt><dd>{assessor_line}</dd></div>
        <div><dt>Security Officer</dt><dd>{esc(practice.get("securityOfficer") or "—")}</dd></div>
        <div><dt>Overall risk</dt><dd><span class="badge {r["level"]}">{LEVEL_LABEL[r["level"]]}</span><br /><span class="cite">{js_round(r["ratio"] * 100)}% of measured risk remains ({_num(r["score"])} of {r["max"]} points)</span></dd></div>
        <div><dt>Findings</dt><dd>{len(findings)} total<br /><span class="cite">{count("critical")} critical · {count("high")} high · {count("medium")} medium · {count("low")} low</span></dd></div>
      </dl>
      <div class="fill-in">
        <div><span class="line"></span>Practice address</div>
        <div><span class="line"></span>NPI (optional)</div>
      </div>
    </header>

    <section>
      <h2>1. Scope and method</h2>
      <p>This analysis covers the practice's administrative, physical, and technical safeguards for electronic protected health information (ePHI), including AI tools that access ePHI, as required by 45 CFR 164.308(a)(1)(ii)(A). {len(questions)} safeguards were assessed.</p>
      <ul class="method">
        <li><strong>Sources:</strong> HIPAA Security Rule (45 CFR Part 164, Subpart C) as currently in force; Breach Notification Rule (45 CFR 164.404); NIST SP 800-30 Rev. 1 (risk assessment method); NIST SP 800-66 Rev. 2 (Security Rule implementation guidance).</li>
        <li><strong>Risk per safeguard:</strong> likelihood (1–3) × impact (1–3), from 1 to 9 points. Yes leaves 0% of that risk, Partially 50%, No 100%. N/A answers are excluded.</li>
        <li><strong>Overall rating:</strong> remaining risk as a share of the maximum. Below 15% Low, 15–39% Medium, 40% or more High. Any critical safeguard answered No raises the rating to at least High; Partially, to at least Medium.</li>
        <li><strong>Critical safeguards:</strong> risk analysis, tested backups, device encryption, multi-factor authentication, Business Associate Agreements, and an incident response plan.</li>
        <li><strong>Proposed rule:</strong> notes on the January 2025 proposed Security Rule are informational only; that rule is not final and is not scored.</li>
      </ul>
    </section>

    <section class="keep-together">
      <h2>2. Results by area</h2>
      {area_bars(sections, r["sections"])}
      <table class="report-table"><thead><tr><th>Area</th><th>Questions</th><th>N/A</th><th>Risk remaining</th><th>Rating</th></tr></thead><tbody>{section_rows}</tbody></table>
    </section>

    {risk_profile}

    <section>
      <h2>{n}. Risk management plan</h2>
      {plan}
    </section>

    <section class="signoff">
      <h2>{n + 1}. Review and approval</h2>
      <p>I attest that the information in this assessment is true and complete to the best of my knowledge, that I have reviewed the risk management plan above, and that this assessment will be retained for at least six years as required by 45 CFR 164.316(b)(2)(i).</p>
      <div class="sig-grid">
        <div><span class="line"></span>Security Officer — printed name</div>
        <div><span class="line"></span>Signature</div>
        <div><span class="line"></span>Date</div>
        <div><span class="line"></span>Practice owner / administrator — printed name</div>
        <div><span class="line"></span>Signature</div>
        <div><span class="line"></span>Date</div>
      </div>
      <p>Next review due: within 12 months of the date above, or sooner after a major change or security incident.</p>
    </section>

    <section class="appendix">
      <h2>Appendix: Terms used</h2>
      {glossary_list("glossary report-glossary")}
    </section>

    <footer class="report-foot">
      Prepared with Open Clinic SRA © 2026 Chisom Alozie, a free open-source tool licensed under Apache 2.0. This report is a structured self-assessment to support the practice's HIPAA risk analysis. It is not legal advice and does not certify HIPAA compliance. Keep this report for at least 6 years (45 CFR 164.316(b)(2)).
    </footer>
  </article>"""


def report_document(state: dict, sections: list[dict], questions: list[dict], r: dict) -> str:
    """A complete HTML page with a Print button. Opens in any browser; print or save as PDF."""
    css = STYLES.read_text(encoding="utf-8") if STYLES.exists() else ""
    title = f'HIPAA Security Risk Analysis — {state["practice"].get("name") or "Practice"}'
    unanswered = (
        f'<p class="notice">{len(r["unanswered"])} question(s) are unanswered. Complete the assessment before signing this report.</p>'
        if r["unanswered"]
        else ""
    )
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<meta name="color-scheme" content="light" />
<title>{esc(title)}</title>
<style>{css}</style>
<style>
  :root {{ color-scheme: light; }}
  @media screen {{ body {{ background: #f5f7fa; margin: 0; padding: 20px; }} }}
  @media print {{ body {{ background: #fff; margin: 0; padding: 0; }} }}
  .term {{ text-decoration: underline dotted; cursor: help; }}
</style>
</head>
<body>
  <div class="report-toolbar">
    <span></span>
    <button class="btn primary" onclick="window.print()">Print or save as PDF</button>
  </div>
  <p class="print-tip">Tip: in the print window, choose <strong>Save as PDF</strong> as the destination and turn off <strong>Headers and footers</strong> for a clean copy.</p>
  {unanswered}
  {report_article(state, sections, questions, r)}
</body>
</html>"""
