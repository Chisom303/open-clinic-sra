"""Charts drawn as inline SVG (port of src/app/visuals.js).

Same charts as the browser app, with no chart library and no network requests.
Class names match src/app/styles.css so the report reuses those styles.
"""

from __future__ import annotations

from .glossary import esc
from .scoring import js_round


def _n(x) -> str:
    """Format a number the way JavaScript does in a template string (110, 110.5, 63.333333333333336)."""
    return str(int(x)) if float(x).is_integer() else repr(float(x))

LEVEL_WORD = ["", "Low", "Medium", "High"]
SEVERITIES = ["critical", "high", "medium", "low"]
SEV_LABEL = {"critical": "Critical", "high": "High", "medium": "Medium", "low": "Low"}
WINDOWS = [7, 14, 30, 60, 90]


def _band(risk: int) -> str:
    return "high" if risk >= 6 else "medium" if risk >= 3 else "low"


def heat_map(findings: list[dict]) -> str:
    """3 x 3 grid: likelihood (rows, high at top) x impact (columns). Counts gaps per cell."""
    counts: dict[tuple[int, int], int] = {}
    for f in findings:
        k = (f["likelihood"], f["impact"])
        counts[k] = counts.get(k, 0) + 1
    cell, x0, y0 = 64, 78, 10
    cells = ""
    for lk in (3, 2, 1):
        for im in (1, 2, 3):
            n = counts.get((lk, im), 0)
            x = x0 + (im - 1) * (cell + 4)
            y = y0 + (3 - lk) * (cell + 4)
            cls = f"hm-{_band(lk * im)}" if n else "hm-empty"
            cells += f'<rect class="hm-cell {cls}" x="{x}" y="{y}" width="{cell}" height="{cell}" rx="6"/>'
            zero = "" if n else " hm-zero"
            cells += f'<text class="hm-count{zero}" x="{_n(x + cell / 2)}" y="{_n(y + cell / 2 + 7)}" text-anchor="middle">{n}</text>'
    axes = ""
    for lk in (3, 2, 1):
        y = y0 + (3 - lk) * (cell + 4) + cell / 2 + 5
        axes += f'<text class="viz-label" x="{x0 - 8}" y="{_n(y)}" text-anchor="end">{LEVEL_WORD[lk]}</text>'
    for im in (1, 2, 3):
        x = x0 + (im - 1) * (cell + 4) + cell / 2
        axes += f'<text class="viz-label" x="{_n(x)}" y="{y0 + 3 * (cell + 4) + 14}" text-anchor="middle">{LEVEL_WORD[im]}</text>'
    w = x0 + 3 * (cell + 4)
    h = y0 + 3 * (cell + 4) + 40
    axes += f'<text class="viz-axis" x="{_n(x0 + (3 * (cell + 4)) / 2)}" y="{h - 4}" text-anchor="middle">Impact →</text>'
    axes += f'<text class="viz-axis" transform="translate(12 {_n(y0 + (3 * (cell + 4)) / 2)}) rotate(-90)" text-anchor="middle">Likelihood →</text>'

    top = counts.get((3, 3), 0)
    high_band = sum(n for (lk, im), n in counts.items() if lk * im >= 6)
    if findings:
        summary = f"{high_band} of {len(findings)} gaps are in the high-risk zone"
        summary += f", including {top} rated high likelihood and high impact." if top else "."
    else:
        summary = "No gaps to show."
    return f"""<figure class="viz">
    <figcaption class="viz-title">Where your gaps sit</figcaption>
    <svg viewBox="0 0 {w} {h}" role="img" aria-label="Risk heat map. {esc(summary)}">{cells}{axes}</svg>
    <p class="viz-note">{esc(summary)} Each number counts gaps rated by how likely they are to be exploited and how much harm they could cause.</p>
  </figure>"""


def timeline(findings: list[dict]) -> str:
    """Stacked bars: how many gaps fall due in each window, split by severity."""
    rows = []
    for idx, d in enumerate(WINDOWS):
        lo = WINDOWS[idx - 1] if idx else 0
        last = idx == len(WINDOWS) - 1
        items = [f for f in findings if f["fix_within_days"] > lo and (f["fix_within_days"] <= d or last)]
        rows.append((d, items))
    mx = max([1] + [len(items) for _, items in rows])
    label_w, bar_w, row_h, top = 70, 190, 30, 30
    out = ""
    lx = 0
    for s in SEVERITIES:
        out += f'<rect class="sev-{s}" x="{lx}" y="4" width="10" height="10" rx="2"/><text class="viz-label" x="{lx + 14}" y="13">{SEV_LABEL[s]}</text>'
        lx += 66 if s == "critical" else 70 if s == "medium" else 48
    for i, (d, items) in enumerate(rows):
        y = top + i * row_h
        out += f'<text class="viz-label" x="{label_w - 8}" y="{y + 15}" text-anchor="end">{d} days</text>'
        out += f'<rect class="viz-track" x="{label_w}" y="{y + 3}" width="{bar_w}" height="16" rx="3"/>'
        x = float(label_w)
        for s in SEVERITIES:
            n = sum(1 for f in items if f["severity"] == s)
            if not n:
                continue
            w = n / mx * bar_w
            out += f'<rect class="sev-{s}" x="{_n(x)}" y="{y + 3}" width="{_n(w)}" height="16"/>'
            x += w
        out += f'<text class="viz-count" x="{label_w + bar_w + 8}" y="{y + 15}">{len(items)}</text>'
    h = top + len(rows) * row_h + 2
    first, second = len(rows[0][1]), len(rows[1][1])
    if findings:
        summary = f"{first + second} of {len(findings)} gaps should be fixed within 14 days"
        summary += f", {first} of them within 7 days." if first else "."
    else:
        summary = "No gaps to schedule."
    return f"""<figure class="viz">
    <figcaption class="viz-title">When to fix them</figcaption>
    <svg viewBox="0 0 {label_w + bar_w + 30} {h}" role="img" aria-label="Remediation timeline. {esc(summary)}">{out}</svg>
    <p class="viz-note">{esc(summary)} Bars count gaps by suggested deadline, colored by severity.</p>
  </figure>"""


def area_bars(sections: list[dict], scored: dict[str, dict]) -> str:
    """Horizontal bars of remaining risk per section (for the printed report)."""
    label_w, bar_w, row_h = 190, 220, 24
    out = ""
    empty = {"ratio": 0, "level": "low", "max": 0}
    for i, s in enumerate(sections):
        sc = scored.get(s["id"], empty)
        y = i * row_h
        pct = js_round(sc["ratio"] * 100)
        out += f'<text class="viz-label" x="{label_w - 8}" y="{y + 14}" text-anchor="end">{esc(s["title"])}</text>'
        out += f'<rect class="viz-track" x="{label_w}" y="{y + 3}" width="{bar_w}" height="14" rx="3"/>'
        if sc["max"]:
            out += f'<rect class="lvl-{sc["level"]}" x="{label_w}" y="{y + 3}" width="{_n(max(2, pct / 100 * bar_w))}" height="14" rx="3"/>'
        out += f'<text class="viz-count" x="{label_w + bar_w + 8}" y="{y + 14}">{f"{pct}%" if sc["max"] else "—"}</text>'
    assessed = [s for s in sections if scored.get(s["id"], empty)["max"]]
    worst = max(assessed, key=lambda s: scored[s["id"]]["ratio"], default=None)
    summary = (
        f'Highest remaining risk: {worst["title"]} ({js_round(scored[worst["id"]]["ratio"] * 100)}%).'
        if worst
        else "No areas assessed yet."
    )
    return f"""<figure class="viz viz-wide">
    <svg viewBox="0 0 {label_w + bar_w + 44} {len(sections) * row_h + 4}" role="img" aria-label="Remaining risk by area. {esc(summary)}">{out}</svg>
    <p class="viz-note">{esc(summary)}</p>
  </figure>"""
