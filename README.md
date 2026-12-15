# CHT OSINT Intel — Event-Centric Regional Situational Awareness

An open-source, event-centric threat intelligence and situational awareness platform focused on the **Chittagong Hill Tracts (CHT)** region (Bandarban, Rangamati, and Khagrachhari).

## Design Principles

- **Event- & Source-Centric (Not Individual Profiling):** Aggregates public news feeds, official advisories, and structured conflict datasets (GDELT, ACLED) to track **incidents, locations, infrastructure disruptions, and verified public narratives**—without scraping personal social media profiles or profiling individuals by ethnicity/tribe.
- **Corroboration & Provenance:** Every extracted event retains links to original public sources, timestamps, source reliability tiers, and multi-source corroboration confidence scores.
- **Human-in-the-Loop (HITL):** Automated NLP classification and geocoding feed an analyst review queue (`unverified` → `corroborated` / `confirmed` / `dismissed`) before escalation or SITREP export.
- **Multilingual Ready:** Supports English and Bengali (`bn`) news text and transliterated CHT place names.

## Architecture

- **Ingestion Connectors (`cht_intel/connectors/`):**
  - `rss.py`: RSS/Atom feeds for national & regional news outlets
  - `gdelt.py`: GDELT Doc 2.0 API public media collector
  - `acled.py`: ACLED CSV/API baseline conflict dataset importer
  - `sample_seed.py`: Offline sample dataset for local testing and demos
- **NLP & Geocoding (`cht_intel/nlp.py`):**
  - Incident taxonomy classification (armed clash, abduction/extortion, blockade/disruption, security sweep, displacement, official advisory)
  - CHT district & upazila gazetteer geocoding
  - Multi-source corroboration clustering and confidence scoring
- **Storage (`cht_intel/db.py`):** SQLite persistence for raw reports, clustered events, source provenance links, and analyst review audit logs.
- **API & Analyst Workbench (`cht_intel/api.py`, `cht_intel/static/`):** FastAPI REST API + interactive Leaflet map, timeline, review queue, and GeoJSON/CSV/SITREP exports.

## Quickstart

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Seed sample CHT incident data (optional offline demo)
python -m cht_intel.cli seed

# 4. Run the web server & analyst dashboard
uvicorn cht_intel.api:app --reload --port 8000
```

Open `http://127.0.0.1:8000` in your browser.

## CLI Usage

```powershell
# Run live public RSS + GDELT ingestion
python -m cht_intel.cli ingest

# Import an ACLED CSV export
python -m cht_intel.cli import-acled path\to\acled_cht.csv

# Run test suite
pytest
```

## Automated Ingestion & Deployment

- **GitHub Actions (`deploy/github-workflows/ingest-publish.yml`):** Copy to `.github/workflows/` (requires GitHub token `workflow` scope) to run live RSS + GDELT ingestion every 6 hours (`cron: "0 */6 * * *"`) or on manual dispatch, export a static dashboard + JSON/GeoJSON/CSV/SITREP snapshot to `docs/`, and commit updates automatically.
- **GitHub Pages (Static Snapshot Dashboard):** Make the repository public and enable GitHub Pages from **Branch: `main` / Folder: `/docs`**. The UI automatically switches to static snapshot mode when no FastAPI backend is present.
- **Render / Docker (Full Live Backend + Analyst Reviews):** Use the included `Dockerfile` or `render.yaml` Blueprint to deploy the interactive FastAPI + SQLite workbench with live ingestion and analyst review writes.

## Disclaimer

This tool is designed exclusively for lawful, public-source situational awareness, humanitarian/travel risk monitoring, and empirical conflict research. It does not scrape private social media accounts or collect personal data on private individuals.
