"""Open Clinic SRA — Streamlit version.

Run from the repository root:
    pip install -r streamlit/requirements.txt
    streamlit run streamlit/streamlit_app.py

Uses the same question bank (content/), scoring method and file format as the
browser app. See streamlit/README.md for how this version handles privacy.
"""

from __future__ import annotations

import base64
import re
import sys
from pathlib import Path
from urllib.parse import quote

import streamlit as st
import streamlit.components.v1 as components

sys.path.insert(0, str(Path(__file__).resolve().parent))

from sra.content import load_content  # noqa: E402
from sra.glossary import TERMS, annotate, esc  # noqa: E402
from sra.report import ASSESSOR_TYPE, LEVEL_LABEL, fmt_date, parse_iso, report_document  # noqa: E402
from sra.scoring import js_round, score_assessment  # noqa: E402
from sra.storage import ImportError_, empty_assessment, export_bytes, export_filename, now_iso, parse_import  # noqa: E402
from sra.visuals import heat_map, timeline  # noqa: E402

BROWSER_APP_URL = "https://chisom303.github.io/open-clinic-sra/"
REPO_URL = "https://github.com/Chisom303/open-clinic-sra"
FEEDBACK_URL = f"{REPO_URL}/issues/new?template=feedback.yml"
FEEDBACK_EMAIL = "Aloziechisom23@gmail.com"

ANSWER_LABEL = {"yes": "Yes", "partial": "Partially", "no": "No", "na": "N/A"}
SEVERITY_LABEL = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}
IMPLEMENTATION_TEXT = {
    "required": "**Required** under the current Security Rule: you must implement it.",
    "addressable": "**Addressable** under the current Security Rule. This does not mean optional: you must implement it if it is reasonable and appropriate for your practice, or document why not and what equivalent measure you use instead.",
    "standard": "**Standard** under the current Security Rule: you must meet it.",
    "guidance": "**Recommended practice** from official HHS or NIST guidance that supports the Security Rule.",
}
RESOURCES = [
    ("HHS 405(d) Health Industry Cybersecurity Practices", "https://405d.hhs.gov/", "Free cybersecurity guidance written for small and medium healthcare practices."),
    ("Official HHS Security Risk Assessment Tool", "https://www.healthit.gov/topic/privacy-security-and-hipaa/security-risk-assessment-tool", "The free government tool. You can use it alongside or instead of this one."),
    ("CISA free vulnerability scanning", "https://www.cisa.gov/cyber-hygiene-services", "Free external scanning of your internet-facing systems, available to healthcare organizations."),
    ("CISA Known Exploited Vulnerabilities Catalog", "https://www.cisa.gov/known-exploited-vulnerabilities-catalog", "Flaws attackers are actively using. Ask your IT provider to patch anything on this list first."),
    ("HHS Security Rule guidance", "https://www.hhs.gov/hipaa/for-professionals/security/guidance/index.html", "Official HHS guidance on risk analysis and the Security Rule."),
]

CSS = """
<style>
:root { --oc-low:#2e7d4f; --oc-low-soft:#e3f3e8; --oc-medium:#a8650b; --oc-medium-soft:#fbf0dc;
        --oc-high:#b3261e; --oc-high-soft:#fbe5e3; --oc-critical:#7d1a14; --oc-muted:#5a6577; --oc-line:#d9e0ea;
        --oc-surface-2:#edf1f6; --oc-brand:#1a5fb4; }
.oc-eyebrow { text-transform:uppercase; letter-spacing:.08em; font-size:.78rem; font-weight:700; color:var(--oc-brand); margin:0; }
.oc-badge { display:inline-block; font-size:.76rem; font-weight:700; padding:3px 9px; border-radius:999px; white-space:nowrap; }
.oc-badge.low { background:var(--oc-low-soft); color:var(--oc-low); }
.oc-badge.medium { background:var(--oc-medium-soft); color:var(--oc-medium); }
.oc-badge.high { background:var(--oc-high-soft); color:var(--oc-high); }
.oc-badge.critical { background:var(--oc-critical); color:#fff; }
.oc-score { border-radius:12px; padding:18px 22px; border-left:6px solid; margin:6px 0 4px; }
.oc-score.low { background:var(--oc-low-soft); border-color:var(--oc-low); }
.oc-score.medium { background:var(--oc-medium-soft); border-color:var(--oc-medium); }
.oc-score.high { background:var(--oc-high-soft); border-color:var(--oc-high); }
.oc-score .lvl { font-size:1.7rem; font-weight:800; margin:0; }
.oc-score.low .lvl { color:var(--oc-low); } .oc-score.medium .lvl { color:var(--oc-medium); } .oc-score.high .lvl { color:var(--oc-high); }
.oc-score .detail { margin:4px 0 0; }
.oc-table { width:100%; border-collapse:collapse; }
.oc-table th, .oc-table td { padding:8px 6px; border-bottom:1px solid var(--oc-line); text-align:left; vertical-align:middle; }
.oc-table td.num { text-align:right; font-variant-numeric:tabular-nums; width:56px; }
.oc-meter { background:var(--oc-surface-2); border-radius:99px; height:10px; min-width:90px; overflow:hidden; }
.oc-meter > div { height:100%; border-radius:99px; }
.oc-meter .low { background:var(--oc-low); } .oc-meter .medium { background:var(--oc-medium); } .oc-meter .high { background:var(--oc-high); }
.oc-qtext { font-weight:650; font-size:1.05rem; margin-bottom:2px; }
.oc-qnum { display:inline-block; min-width:1.7em; height:1.7em; line-height:1.7em; text-align:center; border-radius:50%;
           background:#e6effa; color:var(--oc-brand); font-size:.85rem; font-weight:800; margin-right:6px; }
.oc-help { color:var(--oc-muted); font-size:.93rem; }
abbr.term { text-decoration:underline dotted; cursor:help; }
.oc-findings { list-style:none; padding:0; margin:0; display:grid; gap:12px; }
.oc-finding { border:1px solid var(--oc-line); border-left:5px solid; border-radius:10px; padding:12px 16px; }
.oc-finding.critical { border-left-color:var(--oc-critical); } .oc-finding.high { border-left-color:var(--oc-high); }
.oc-finding.medium { border-left-color:var(--oc-medium); } .oc-finding.low { border-left-color:var(--oc-low); }
.oc-finding h4 { margin:8px 0 4px; font-size:1rem; }
.oc-finding p { margin:4px 0; font-size:.93rem; }
.oc-head { display:flex; gap:10px; align-items:center; flex-wrap:wrap; }
.oc-rank { font-weight:800; color:var(--oc-muted); }
.oc-due { color:var(--oc-muted); font-size:.85rem; }
.oc-cite { color:var(--oc-muted); font-size:.82rem; }
.viz-grid { display:grid; grid-template-columns:repeat(auto-fit, minmax(260px, 1fr)); gap:24px; align-items:start; }
.viz { margin:0; } .viz img { width:100%; height:auto; max-width:360px; display:block; }
.viz-title { font-weight:700; margin-bottom:6px; } .viz-note { color:var(--oc-muted); font-size:.86rem; }
.viz-label { font-size:12px; fill:var(--oc-muted); } .viz-axis { font-size:12px; font-weight:700; fill:#1b2430; }
.viz-count { font-size:13px; font-weight:700; fill:#1b2430; } .viz-track { fill:var(--oc-surface-2); }
.hm-count { font-size:20px; font-weight:800; fill:#1b2430; } .hm-zero { fill:var(--oc-muted); font-weight:500; }
.hm-empty { fill:var(--oc-surface-2); }
.hm-low { fill:var(--oc-low-soft); stroke:var(--oc-low); } .hm-medium { fill:var(--oc-medium-soft); stroke:var(--oc-medium); }
.hm-high { fill:var(--oc-high-soft); stroke:var(--oc-high); }
.sev-critical { fill:var(--oc-critical); } .sev-high { fill:var(--oc-high); } .sev-medium { fill:var(--oc-medium); } .sev-low { fill:var(--oc-low); }
dl.oc-glossary div { margin-bottom:8px; } dl.oc-glossary dt { font-weight:800; } dl.oc-glossary dd { margin:0; }
</style>
"""

# Chart styles baked into each SVG, because Streamlit strips inline <svg> from HTML.
SVG_CSS = """
text { font-family: 'Source Sans Pro', 'Segoe UI', system-ui, sans-serif; }
.viz-label { font-size:12px; fill:#5a6577; } .viz-axis { font-size:12px; font-weight:700; fill:#1b2430; }
.viz-count { font-size:13px; font-weight:700; fill:#1b2430; } .viz-track { fill:#edf1f6; }
.hm-count { font-size:20px; font-weight:800; fill:#1b2430; } .hm-zero { fill:#5a6577; font-weight:500; }
.hm-empty { fill:#edf1f6; }
.hm-low { fill:#e3f3e8; stroke:#2e7d4f; } .hm-medium { fill:#fbf0dc; stroke:#a8650b; } .hm-high { fill:#fbe5e3; stroke:#b3261e; }
.sev-critical { fill:#7d1a14; } .sev-high { fill:#b3261e; } .sev-medium { fill:#a8650b; } .sev-low { fill:#2e7d4f; }
.lvl-low { fill:#2e7d4f; } .lvl-medium { fill:#a8650b; } .lvl-high { fill:#b3261e; }
"""
_SVG = re.compile(r'<svg viewBox="([^"]+)" role="img" aria-label="([^"]*)">(.*?)</svg>', re.S)


def svg_as_img(figure_html: str) -> str:
    """Turn the inline SVG charts into <img> data URIs that Streamlit will display."""

    def repl(m: re.Match) -> str:
        svg = (
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{m.group(1)}">'
            f"<style>{SVG_CSS}</style>{m.group(3)}</svg>"
        )
        data = base64.b64encode(svg.encode("utf-8")).decode("ascii")
        return f'<img src="data:image/svg+xml;base64,{data}" alt="{m.group(2)}" />'

    return _SVG.sub(repl, figure_html)


SECTIONS, QUESTIONS = load_content()
BY_SECTION = {s["id"]: [q for q in QUESTIONS if q["section"] == s["id"]] for s in SECTIONS}


# ---------- state ----------
def state() -> dict:
    if "assessment" not in st.session_state:
        st.session_state.assessment = empty_assessment()
        st.session_state.gen = 0
    return st.session_state.assessment


def touch() -> None:
    state()["updatedAt"] = now_iso()


def set_answer(qid: str, key: str) -> None:
    value = st.session_state.get(key)
    if value:
        state()["answers"][qid] = value
    else:
        state()["answers"].pop(qid, None)
    touch()


def set_practice(field: str, key: str) -> None:
    value = st.session_state.get(key) or ""
    if field == "assessorType":
        value = {v: k for k, v in ASSESSOR_TYPE.items()}.get(value, "")
    state()["practice"][field] = value[:120]
    touch()


def replace_state(new_state: dict) -> None:
    st.session_state.assessment = new_state
    st.session_state.gen = st.session_state.get("gen", 0) + 1  # fresh widget keys show the new answers


def answered_in(sid: str) -> int:
    return sum(1 for q in BY_SECTION[sid] if state()["answers"].get(q["id"]))


def total_answered() -> int:
    return sum(1 for q in QUESTIONS if state()["answers"].get(q["id"]))


def has_started() -> bool:
    return bool(state()["practice"].get("name")) or total_answered() > 0


def k(name: str) -> str:
    return f"{name}__{st.session_state.get('gen', 0)}"


# ---------- shared pieces ----------
def save_button(where: str, primary: bool = False) -> None:
    st.download_button(
        "Save to file",
        data=export_bytes(state()),
        file_name=export_filename(state()),
        mime="application/json",
        key=f"save_{where}",
        type="primary" if primary else "secondary",
        icon=":material/download:",
        on_click="ignore",
        width="stretch" if where == "sidebar" else "content",
    )


def report_bytes(r: dict) -> bytes:
    return report_document(state(), SECTIONS, QUESTIONS, r).encode("utf-8")


def report_filename() -> str:
    return export_filename(state()).replace(".assessment.json", "-risk-analysis.html")


def glossary_html() -> str:
    items = "".join(f"<div><dt>{t['term']}</dt><dd><strong>{t['name']}.</strong> {esc(t['def'])}</dd></div>" for t in TERMS)
    return f'<dl class="oc-glossary">{items}</dl>'


# ---------- pages ----------
def page_start() -> None:
    s = state()
    started = has_started()
    st.markdown('<p class="oc-eyebrow">HIPAA Security Risk Assessment</p>', unsafe_allow_html=True)
    st.title("Find and fix the security gaps in your practice.")
    st.write(
        f"{len(QUESTIONS)} plain-language questions, about 20–25 minutes. You'll get a risk rating and a "
        "prioritized plan to fix what matters most."
    )
    st.markdown(
        f"""
- **Private.** Your answers are kept only for this browser session while you work. This app doesn't store them,
  log them, or send them anywhere else, and they're discarded when you close the tab. This version runs on a
  server, so answers do pass through it. If you'd rather nothing leaves your computer, use the
  [browser version]({BROWSER_APP_URL}).
- **Free.** Open source, no account, no sign-up.
- **Transparent.** Every question cites the HIPAA rule it comes from.
"""
    )

    with st.container(border=True):
        st.subheader("About this assessment")
        st.text_input(
            "Practice name", value=s["practice"]["name"], max_chars=120, placeholder="e.g. Sample Family Practice",
            key=k("p_name"), on_change=set_practice, args=("name", k("p_name")),
        )
        st.text_input(
            "Completed by (name and role)", value=s["practice"]["assessor"], max_chars=120,
            placeholder="e.g. Jordan Lee, Practice Manager",
            key=k("p_assessor"), on_change=set_practice, args=("assessor", k("p_assessor")),
        )
        types = list(ASSESSOR_TYPE.values())
        current = ASSESSOR_TYPE.get(s["practice"]["assessorType"])
        st.radio(
            "The person completing this is", ["Practice staff", "Outside consultant"],
            index=types.index(current) if current in types else None, horizontal=True,
            key=k("p_type"), on_change=set_practice, args=("assessorType", k("p_type")),
        )
        st.text_input(
            "Security Officer (name and title) — optional", value=s["practice"]["securityOfficer"], max_chars=120,
            placeholder="e.g. Dr. Sam Patel, Owner",
            key=k("p_so"), on_change=set_practice, args=("securityOfficer", k("p_so")),
        )
        st.warning("Never enter patient names or any patient information. This tool asks only about your safeguards.", icon="⚠️")
        cols = st.columns([1, 1, 2])
        if cols[0].button("Continue assessment →" if started else "Start assessment →", type="primary"):
            first = next((q["section"] for q in QUESTIONS if not s["answers"].get(q["id"])), SECTIONS[0]["id"])
            st.switch_page(PAGES[first])
        if started:
            cols[1].page_link(PAGES["results"], label="See results so far")

    with st.expander("**Terms used in this assessment** — EHR, ePHI, BAA, MFA and more"):
        st.html(glossary_html())
        st.caption("Tip: hover over an underlined term in any question to see what it means.")

    with st.container(border=True):
        st.subheader("Have a file from last time?")
        st.write("Load a saved assessment file to continue it or update it for this year. Files saved from the browser version work here too.")
        upload = st.file_uploader("Load saved file", type=["json"], key=k("import"), label_visibility="collapsed")
        if upload is not None:
            try:
                new_state, dropped = parse_import(upload.getvalue(), QUESTIONS)
            except ImportError_ as exc:
                st.error(str(exc))
            else:
                replace_state(new_state)
                note = f" {dropped} answer(s) no longer match the current questions and were skipped." if dropped else ""
                st.toast(f"Loaded {len(new_state['answers'])} answers.{note}", icon="✅")
                st.rerun()
        if started:
            with st.popover("Start over and erase answers", icon=":material/delete:"):
                st.write("Erase all answers in this session? Save to file first if you want to keep them.")
                if st.button("Yes, erase everything", type="primary"):
                    replace_state(empty_assessment())
                    st.rerun()


def question_card(q: dict, index: int) -> None:
    current = state()["answers"].get(q["id"])
    options = ["yes", "partial", "no"] + (["na"] if q.get("allow_na") else [])
    with st.container(border=True):
        st.markdown(
            f'<div class="oc-qtext"><span class="oc-qnum">{index + 1}</span>{annotate(esc(q["text"]))}</div>'
            f'<div class="oc-help">{annotate(esc(q["help"]))}</div>',
            unsafe_allow_html=True,
        )
        key = k(f"q_{q['id']}")
        st.segmented_control(
            q["text"], options, default=current, format_func=ANSWER_LABEL.get, key=key,
            label_visibility="collapsed", on_change=set_answer, args=(q["id"], key),
        )
        with st.expander("Why this matters"):
            st.markdown(annotate(esc(q["why"])), unsafe_allow_html=True)
            crit = " · **critical safeguard**" if q.get("critical") else ""
            st.caption(f"Source: {q['citation']}{crit}")
            st.info(IMPLEMENTATION_TEXT.get(q.get("implementation"), ""))
            pr = q.get("proposed_rule_2025") or {}
            if pr.get("affected"):
                st.markdown(f"**Proposed rule (not final):** {annotate(esc(pr.get('note', '')))}", unsafe_allow_html=True)


def page_section(sid: str) -> None:
    idx = next(i for i, s in enumerate(SECTIONS) if s["id"] == sid)
    sec = SECTIONS[idx]
    st.markdown(f'<p class="oc-eyebrow">Section {idx + 1} of {len(SECTIONS)}</p>', unsafe_allow_html=True)
    st.title(sec["title"])
    st.write(sec["description"])
    done = total_answered()
    st.progress(done / len(QUESTIONS), text=f"{done} of {len(QUESTIONS)} answered overall")
    for i, q in enumerate(BY_SECTION[sid]):
        question_card(q, i)
    cols = st.columns(2)
    if idx > 0:
        prev = SECTIONS[idx - 1]
        cols[0].page_link(PAGES[prev["id"]], label=f"← {prev['title']}")
    else:
        cols[0].page_link(PAGES["start"], label="← Start")
    if idx < len(SECTIONS) - 1:
        nxt = SECTIONS[idx + 1]
        if cols[1].button(f"{nxt['title']} →", type="primary", width="stretch"):
            st.switch_page(PAGES[nxt["id"]])
    elif cols[1].button("See results →", type="primary", width="stretch"):
        st.switch_page(PAGES["results"])


def findings_html(findings: list[dict]) -> str:
    items = "".join(
        f"""<li class="oc-finding {f['severity']}">
        <div class="oc-head"><span class="oc-rank">{i + 1}</span>
          <span class="oc-badge {f['severity']}">{SEVERITY_LABEL[f['severity']]}</span>
          <span class="oc-due">Fix within {f['fix_within_days']} days</span></div>
        <h4>{annotate(esc(f['text']))}</h4>
        <p>Your answer: <strong>{ANSWER_LABEL[f['answer']]}</strong> · <span class="oc-cite">{esc(f['citation'])}</span></p>
        <p><strong>Why it matters:</strong> {annotate(esc(f['why']))}</p>
        <p><strong>How to fix:</strong> {annotate(esc(f['fix']))}</p>
      </li>"""
        for i, f in enumerate(findings)
    )
    return f'<ol class="oc-findings">{items}</ol>'


def sections_table(r: dict) -> str:
    rows = ""
    for s in SECTIONS:
        sc = r["sections"].get(s["id"], {"ratio": 0, "level": "low", "max": 0})
        p = js_round(sc["ratio"] * 100)
        badge = f'<span class="oc-badge {sc["level"]}">{LEVEL_LABEL[sc["level"]] if sc["max"] else "Not answered"}</span>'
        rows += f"""<tr><th scope="row">{esc(s['title'])}</th>
          <td><div class="oc-meter"><div class="{sc['level']}" style="width:{max(p, 2)}%"></div></div></td>
          <td class="num">{f'{p}%' if sc['max'] else '—'}</td><td>{badge}</td></tr>"""
    return f'<table class="oc-table"><tbody>{rows}</tbody></table>'


def page_results() -> None:
    s = state()
    r = score_assessment(QUESTIONS, s["answers"])
    pct = js_round(r["ratio"] * 100)
    date = fmt_date(parse_iso(s["updatedAt"]))
    name = f" · {esc(s['practice']['name'])}" if s["practice"]["name"] else ""
    st.markdown(f'<p class="oc-eyebrow">Results{name} · {esc(date)}</p>', unsafe_allow_html=True)
    n = len(r["findings"])
    crit = f" · <strong>{len(r['critical_findings'])} critical</strong>" if r["critical_findings"] else ""
    st.html(
        f'<div class="oc-score {r["level"]}"><p class="lvl">{LEVEL_LABEL[r["level"]]}</p>'
        f'<p class="detail">{pct}% of measured risk remains · {n} gap{"" if n == 1 else "s"} found{crit}</p></div>'
    )
    if not r["complete"]:
        nxt = next(q["section"] for q in QUESTIONS if not s["answers"].get(q["id"]))
        st.info(f"You've answered {total_answered()} of {len(QUESTIONS)} questions. Results will change as you finish.")
        st.page_link(PAGES[nxt], label="Continue →")
    if r["critical_findings"]:
        st.error("A missing critical safeguard puts your practice at high risk regardless of other answers. Start with the items marked **Critical**.")

    if r["findings"]:
        with st.container(border=True):
            st.subheader("Your risk picture")
            st.html(svg_as_img(f'<div class="viz-grid">{heat_map(r["findings"])}{timeline(r["findings"])}</div>'))

    with st.container(border=True):
        st.subheader("By section")
        st.html(sections_table(r))

    with st.container(border=True):
        st.subheader("Your action plan")
        if r["findings"]:
            st.write("Ordered by priority. Assign each item an owner and track it to completion.")
            st.html(findings_html(r["findings"]))
        else:
            st.write("No gaps found in the questions you've answered. 🎉")

    with st.container(border=True):
        st.subheader("Keep a record")
        st.write(
            "HIPAA requires you to keep your risk analysis for at least 6 years. Save this assessment as a file and "
            "store it with your HIPAA documentation. Next year, load it to update rather than starting over."
        )
        cols = st.columns([1.3, 1, 1])
        if cols[0].button("Open signed report", type="primary", icon=":material/description:"):
            st.switch_page(PAGES["report"])
        with cols[1]:
            st.download_button(
                "Download report", data=report_bytes(r), file_name=report_filename(), mime="text/html",
                on_click="ignore", icon=":material/print:",
            )
        with cols[2]:
            save_button("results")
        st.caption("This is a structured self-assessment, not legal advice and not a certification of HIPAA compliance.")

    if r["complete"]:
        role = ASSESSOR_TYPE.get(s["practice"]["assessorType"], "")
        body = "\n".join(
            [
                f"Practice name: {s['practice']['name']}",
                f"Assessment completed on: {date}",
                f"Completed by: {role}",
                "Practice size (optional, e.g. 3 providers): ",
                "May we mention your practice as a user of Open Clinic SRA? (Yes / No): ",
                "",
                "This email contains no assessment answers or results.",
            ]
        )
        href = f"mailto:{FEEDBACK_EMAIL}?subject={quote('Open Clinic SRA: assessment completed')}&body={quote(body)}"
        with st.container(border=True):
            st.subheader("Let us know you completed it (optional)")
            st.write(
                "Open Clinic SRA is free and independently maintained. Hearing which practices use it helps keep it going. "
                "This opens an email with your practice name and the completion date, which you can edit before sending. "
                "Your answers and results are never included, and nothing is sent unless you send it."
            )
            st.link_button("Tell us by email", href)

    with st.container(border=True):
        st.subheader("Did this help?")
        st.write(
            "This free tool improves with feedback from practices and IT providers. Tell us what worked, what was "
            "confusing, or what's missing. Please don't include patient information."
        )
        cols = st.columns([1, 1, 2])
        cols[0].link_button("Share feedback on GitHub ↗", FEEDBACK_URL)
        cols[1].link_button("Or send an email", f"mailto:{FEEDBACK_EMAIL}?subject={quote('Open Clinic SRA feedback')}")

    with st.container(border=True):
        st.subheader("Free help for small practices")
        for title, url, desc in RESOURCES:
            st.markdown(f"**[{title}]({url})**  \n{desc}")


def page_report() -> None:
    s = state()
    r = score_assessment(QUESTIONS, s["answers"])
    st.title("Signed report")
    st.write(
        "Use **Print or save as PDF** at the top of the report, or download it and open it in your browser. "
        "Sign it and keep it with your HIPAA records for at least 6 years."
    )
    if not s["practice"]["name"]:
        st.warning("Add your practice name on the start page so it appears on the report.")
    if r["unanswered"]:
        st.warning(f"{len(r['unanswered'])} question(s) are unanswered. Complete the assessment before signing this report.")
    cols = st.columns([1, 1, 2])
    with cols[0]:
        st.download_button(
            "Download report", data=report_bytes(r), file_name=report_filename(), mime="text/html",
            type="primary", on_click="ignore", icon=":material/download:",
        )
    with cols[1]:
        save_button("report")
    components.html(report_document(s, SECTIONS, QUESTIONS, r), height=1400, scrolling=True)


# ---------- navigation ----------
def section_title(sec: dict) -> str:
    done, total = answered_in(sec["id"]), len(BY_SECTION[sec["id"]])
    return f"{sec['title']}  ({done}/{total})"


def build_pages() -> dict:
    pages = {"start": st.Page(page_start, title="Start", icon=":material/home:", url_path="start", default=True)}
    for sec in SECTIONS:
        complete = answered_in(sec["id"]) == len(BY_SECTION[sec["id"]])
        pages[sec["id"]] = st.Page(
            lambda sid=sec["id"]: page_section(sid),
            title=section_title(sec),
            icon=":material/check_circle:" if complete else ":material/radio_button_unchecked:",
            url_path=sec["id"],
        )
    pages["results"] = st.Page(page_results, title="Results", icon=":material/insights:", url_path="results")
    pages["report"] = st.Page(page_report, title="Signed report", icon=":material/description:", url_path="report")
    return pages


def sidebar() -> None:
    with st.sidebar:
        done = total_answered()
        st.progress(done / len(QUESTIONS), text=f"{done} of {len(QUESTIONS)} answered")
        save_button("sidebar")
        st.caption(
            "Answers last only for this session. **Save to file** before you close the tab so you can come back "
            "or update it next year."
        )
        st.divider()
        st.caption(
            f"Free and open source (Apache 2.0). Not legal advice and not a compliance certification. "
            f"Not affiliated with HHS. [Browser version]({BROWSER_APP_URL}) · [Source on GitHub]({REPO_URL})  \n"
            "© 2026 Chisom Alozie. Question bank licensed CC BY 4.0."
        )


st.set_page_config(page_title="Open Clinic SRA", page_icon="◆", layout="centered")
st.html(CSS)
state()
PAGES = build_pages()
nav = st.navigation(
    {
        "": [PAGES["start"]],
        "Assessment": [PAGES[s["id"]] for s in SECTIONS],
        "Your results": [PAGES["results"], PAGES["report"]],
    }
)
sidebar()
nav.run()
