# Open Clinic SRA — Streamlit version

A Python/Streamlit version of the Open Clinic SRA questionnaire. It uses the
**same question bank** (`content/`), the **same scoring method** and the
**same assessment file format** as the browser app, so a file saved in one
loads in the other.

The browser app at https://chisom303.github.io/open-clinic-sra/ remains the
main version. This one is for people who prefer Streamlit, want to run the
tool inside their own network, or want to build on it in Python.

## How privacy differs from the browser version

| | Browser version | Streamlit version |
|---|---|---|
| Where answers are processed | Only in the user's browser | On the server running Streamlit |
| Where answers are kept | The browser's local storage | In memory for the browser session only; discarded when the tab closes |
| Stored, logged or sent elsewhere by the app | No | No |
| Usage counting | Anonymous GoatCounter events | None (Streamlit's own usage statistics are turned off in `.streamlit/config.toml`) |

On Streamlit Community Cloud, answers pass through Streamlit's servers, which
are in the United States. Practices that want answers to stay on their own
computers should use the browser version, or run this app on a machine they
control (see below). As with the browser version, **never enter patient
information**: the tool asks only about safeguards.

## Run it locally

Requires Python 3.10+. From the **repository root**:

```bash
pip install -r streamlit/requirements.txt
streamlit run streamlit/streamlit_app.py
```

Then open http://localhost:8501.

## Deploy to Streamlit Community Cloud (free)

1. Sign in at https://share.streamlit.io with the GitHub account that owns this repository.
2. Click **Create app** → **Deploy a public app from GitHub**.
3. Repository: `Chisom303/open-clinic-sra`, branch: `main`,
   main file path: `streamlit/streamlit_app.py`.
4. Optional: choose a custom subdomain such as `open-clinic-sra`.
5. Click **Deploy**. The app redeploys automatically on every push to `main`.

Theme and privacy settings come from `.streamlit/config.toml` at the
repository root (Community Cloud only reads that location).

## Layout

```
streamlit/
  streamlit_app.py   # the app: start page, 7 sections, results, signed report
  requirements.txt   # streamlit, PyYAML
  sra/
    content.py       # loads content/sections.yaml and content/questions/*.yaml
    scoring.py       # Python port of src/scoring.mjs
    storage.py       # assessment file save/load (same format as src/app/storage.js)
    visuals.py       # heat map, timeline and area charts (port of src/app/visuals.js)
    glossary.py      # term definitions (port of src/app/glossary.js)
    report.py        # the signed report as a printable HTML page (uses src/app/styles.css)
  tests/
    test_app_logic.py  # scoring, import/export and report checks
    test_parity.py     # compares results and charts with the JavaScript engine
```

## Keeping the two versions in step

- **Questions:** edit `content/` only. Both apps read it, so nothing else changes.
- **Scoring or charts:** change `src/scoring.mjs` / `src/app/visuals.js` and the
  matching file in `streamlit/sra/`. `tests/test_parity.py` runs both engines
  on 300+ answer sets and fails if any score, ranking or chart differs.
- **Report wording:** the report text lives in `src/app/main.js` (`viewReport`)
  and `streamlit/sra/report.py`. Update both.

## Tests

From the repository root (the parity test also needs `npm ci`):

```bash
pip install -r streamlit/requirements.txt pytest
python -m pytest streamlit/tests
```
