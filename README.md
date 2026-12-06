<div align="center">

# OpenEvidence India

**Explore public data. Trace every number to its source.**

A Python-based data exploration project by **Bothsa Hari Krishna**.

[**Live demo**](https://openevidence-india.onrender.com/) · [**API docs**](https://openevidence-india.onrender.com/docs) · [**Source code**](https://github.com/Hari5681/openevidence-india)

</div>

---

### What it does

OpenEvidence India explores official public datasets with an emphasis on **clear sources, reproducible imports and data quality**. Instead of displaying invented numbers, it presents data only after a documented source has been imported.

- **Official data:** Curated World Bank indicators for India; reviewed government CSV imports
- **Traceability:** Source metadata, SHA-256 fingerprints and immutable snapshot records
- **Data quality:** Validation for missing, duplicate and invalid observations
- **Exploration:** Trends, CSV exports and Markdown evidence reports
- **Engineering:** FastAPI, PostgreSQL, browser UI, tests and GitHub Actions

**Tech:** `Python` · `FastAPI` · `PostgreSQL` · `JavaScript` · `GitHub Actions`

> **Scope:** An independent learning project, not an official government service. The hosted demo depends on temporary free-tier infrastructure, so its availability and stored data may change.

### Try it locally

```bash
python -m venv .venv
# Activate the virtual environment, then:
pip install -r requirements-dev.txt
python -m uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000`. The dashboard starts empty until data is imported. Run tests with `python -m pytest -q`.

---

## Automated official-data refresh

A [weekly GitHub Actions workflow](.github/workflows/weekly-worldbank-refresh.yml)
now rechecks the official World Bank India population series every Monday
at **11:07 AM IST**, with a manual trigger as well. The source gets a new
snapshot **only when the exact upstream response bytes change**.

**Secrets:** The refresh workflow uses a private GitHub Actions secret
named `OE_INGEST_ADMIN_TOKEN` matching Render's `INGEST_ADMIN_TOKEN`.
See [secure setup and rotation instructions](docs/AUTOMATED_REFRESH.md).
Never expose this token in repository files, logs, or public messages.

This is designed for a temporary demo: Render free PostgreSQL expires after
30 days. Use a durable backed-up database before depending on scheduled
refreshes for long-term evidence history.

## Public demo deployment (Render)

The app is deployed at [openevidence-india.onrender.com](https://openevidence-india.onrender.com)
with a Python web service and PostgreSQL. The [Render Blueprint](render.yaml)
records the deployment configuration; see [deployment details](docs/DEPLOYMENT.md)
for operations and limitations.

**Free-tier caution:** Render's free PostgreSQL expires after 30 days without
backups, so this configuration is suitable for a temporary demo, **not permanent
or production data**. Upgrade to durable managed PostgreSQL and backups before
relying on the platform. No real data is seeded automatically; import a verified
World Bank series with the private admin token after deployment.

## Run locally (Python 3.11+)

```bash
python -m venv .venv
# Linux/macOS: source .venv/bin/activate
# Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Open http://127.0.0.1:8000 (dashboard) or http://127.0.0.1:8000/docs (documented API). The dashboard initially displays **0 imported datasets**, not dummy numbers. Choose an official indicator and click **Import official data**. This requires internet access to the World Bank API. Startup does not fetch data automatically.

Run tests without internet:

```bash
pytest -q
```

### Real World Bank indicator sources

| Indicator | Meaning | Caution |
|---|---|---|
| `SP.POP.TOTL` | India population, total | Historic estimates can be revised |
| `SL.UEM.TOTL.ZS` | Unemployment (% of labor force) | Modeled ILO estimate; not the same definition as PLFS |
| `NY.GDP.MKTP.CD` | Nominal GDP, current US$ | Not adjusted for inflation |

Source: https://api.worldbank.org/v2/country/IND/indicator/SP.POP.TOTL?format=json&per_page=250
World Bank rights: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets — default CC BY 4.0 plus additional terms and possible third-party exceptions. **Verify each dataset's particular origin and rights before redistributing it.**

### Import your own original government CSV

Download a CSV from a specific dataset/resource at https://data.gov.in after confirming it is covered by GODL-India. Do **not** use an unrelated PDF or claim an unverified upload is certified.

```bash
python -m app.cli ingest-ogd \
  --file /path/to/real-downloaded-data.csv \
  --dataset-id ogd-my-reviewed-indicator \
  --title 'Actual published indicator name' \
  --publisher 'Exact publishing ministry or department' \
  --source-url 'https://data.gov.in/resource/ACTUAL-RESOURCE-URL' \
  --year-column 'Exact CSV year header' \
  --value-column 'Exact CSV numeric value header' \
  --unit 'published unit' \
  --notes 'Definition, coverage, publication date, methodology'
```

The CLI deliberately **does not invent** the resource ID or CSV fields. This importer is for year/value time-series CSVs only; other schemas need a versioned mapping and validation rules. Imported OGD license status is `declared_not_independently_verified` until separately reviewed.

## Repository

```text
app/
  connectors/world_bank.py     # curated allowlist + fixed-source API integration
  cli.py                        # reviewed OGD India CSV import
  main.py                       # versioned FastAPI endpoints and UI
  db.py                         # dependency-injected storage
  models.py                     # dataset / snapshot / observation models
  validation.py                 # hard-fail data quality checks
  analytics.py                  # pure descriptive calculations
  service.py                    # transactions, idempotent snapshots
  static/                       # production-like responsive interface
    index.html
    styles.css
    app.js
tests/
    test_api.py                 # local API + source trace tests
    test_validation.py          # validation + statistics unit tests
docs/ARCHITECTURE.md           # production target, threats, release gates
.github/workflows/ci.yml      # automatic tests
```

## Evidence quality reporting

Every imported dataset now has a source-backed [quality report API](docs/DATA_QUALITY.md)
at `GET /api/v1/datasets/{id}/quality`. The dashboard shows
year-span completeness, empty observations, missing calendar years and the
upstream licensing review status. **A passed schema check is not an official
certification or an accuracy guarantee.**

## Developer API

- `GET /api/v1/sources`
- `POST /api/v1/import/worldbank/SP.POP.TOTL`
- `GET /api/v1/datasets`
- `GET /api/v1/datasets/{id}/passport`
- `GET /api/v1/datasets/{id}/series?start_year=2000`
- `GET /api/v1/datasets/{id}/snapshots`
- `GET /api/v1/datasets/{id}/diff?older=1&newer=2`
- `GET /api/v1/datasets/{id}/export.csv`
- `GET /api/v1/datasets/{id}/report.md`

## Production boundary

This is a working **MVP starter**, not a fully production-hardened hosted service. For deployment, configure `APP_ENV=production`, a strong `INGEST_ADMIN_TOKEN`, managed PostgreSQL (driver in `requirements-prod.txt`), HTTPS, migrations, identity controls, rate limiting, secure backup and scheduled import observability. The app intentionally refuses startup in production mode without an admin token.

The OpenEvidence source code can be MIT-licensed, but **the original datasets retain their own upstream licenses**. Open-source code licensing never transfers intellectual property rights over a dataset.

Read [ARCHITECTURE.md](docs/ARCHITECTURE.md) for complete technical design, provenance and validation methodology, threat model, schema and staged plan.

## Official references

- Government Open Data License – India: https://data.gov.in/Godl
- World Bank Data Dataset Terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets
- World Bank Indicators API: https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api
- W3C DCAT 3: https://www.w3.org/TR/vocab-dcat-3/
- W3C PROV-O: https://www.w3.org/TR/prov-o/

## License

Project source code MIT. See [LICENSE](LICENSE). Do not imply official endorsement by publishers.
