# OpenEvidence India

OpenEvidence India is a dashboard by Bothsa Hari Krishna for exploring India's population, life expectancy and access to electricity. It shows the latest available values, links each series to the World Bank, and lets you download the years shown in the chart and table.

![Dashboard showing the three latest observations, the life expectancy trend, the filtered table and the World Bank source](docs/dashboard.png)

## Run locally

Use **Python 3.12** and Git. The app uses FastAPI, SQLAlchemy, SQLite locally, and plain JavaScript in the browser. Node.js 22 is used for the JavaScript syntax check in CI.

### Windows PowerShell

```powershell
git clone https://github.com/Hari5681/openevidence-india.git
cd openevidence-india
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m app.cli refresh-worldbank
.\.venv\Scripts\python.exe -m uvicorn app.main:app
```

Calling the virtual environment's Python directly avoids activation and ensures the installer and app use the same interpreter. If the Python launcher is missing, use `python -m venv .venv` after confirming that `python --version` reports Python 3.12.

### macOS or Linux

```sh
git clone https://github.com/Hari5681/openevidence-india.git
cd openevidence-india
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m app.cli refresh-worldbank
.venv/bin/python -m uvicorn app.main:app
```

Open [the dashboard](http://127.0.0.1:8000/) or [the API docs](http://127.0.0.1:8000/docs). Use a second terminal in the same folder to refresh while the server is running. Run the same `app.cli refresh-worldbank` command for both the initial load and later refreshes, then reload the dashboard.

### Run checks

```powershell
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m ruff check --select E4,E7,E9,F app scripts tests
node --check app/static/app.js
```

On macOS or Linux, substitute `.venv/bin/python` for `.\.venv\Scripts\python.exe`. The tests use synthetic fixtures and run without calling the World Bank. For a Docker image build, run `docker build -t openevidence-india .`.

## How the data flows

```mermaid
flowchart LR
    A[World Bank API] --> B[Validate country, series, year and value]
    B --> C[Save snapshot and observations in SQL]
    C --> D[FastAPI dashboard and CSV]
```

The refresh command reads all pages for the three India series before saving. It stores a new snapshot when the source response changes. An identical response reuses the original snapshot and records a successful refresh. If a refresh fails, the app keeps the previous snapshot and shows its date. A fresh database stays empty until a verified import succeeds.

| Indicator | World Bank code | Unit |
| --- | --- | --- |
| [Total population](https://data.worldbank.org/indicator/SP.POP.TOTL?locations=IN) | `SP.POP.TOTL` | People |
| [Life expectancy at birth](https://data.worldbank.org/indicator/SP.DYN.LE00.IN?locations=IN) | `SP.DYN.LE00.IN` | Years |
| [Access to electricity](https://data.worldbank.org/indicator/EG.ELC.ACCS.ZS?locations=IN) | `EG.ELC.ACCS.ZS` | Percent of the population |

All three series are national estimates published through the World Bank's [World Development Indicators](https://datatopics.worldbank.org/world-development-indicators/). The [Indicators API](https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api) uses country code `IND` and source ID `2`. Check each source page for its methodology and the [World Bank dataset terms](https://www.worldbank.org/ext/en/legal/terms-conditions/datasets) for reuse conditions.

- **Observation year** is the year the value describes. The overview cards always use the latest available value across all years.
- **Last successful refresh** is when the app last fetched and validated the series. **Saved snapshot date** is when the displayed source version was first saved. Both appear in UTC.
- **Missing values** appear as gaps in the chart, “Missing” in the table, and blank values in the CSV. The year filter applies to all three views. CSV values retain their original unit and include the source snapshot hash.

## Deploy on Render

1. Create a Python web service for the branch you want to publish and connect a managed PostgreSQL database. The [Render FastAPI guide](https://render.com/docs/deploy-fastapi) walks through service creation.
2. Set the build command to `python -m pip install -r requirements-prod.txt` and the start command to `python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`. Render reads Python 3.12 from `.python-version`.
3. Set `APP_ENV=production`, `DATABASE_URL` to the database connection string, and `INGEST_ADMIN_TOKEN` to a private random value. Set the health check path to `/healthz`. See [.env.example](.env.example) for variable names.
4. After deployment, populate the database with the [manual refresh workflow](docs/AUTOMATED_REFRESH.md), or run `python -m app.cli refresh-worldbank` in a service shell with the same database environment. Open the dashboard and check all three cards and a filtered CSV.

The [example Blueprint](render.yaml) uses temporary free-tier infrastructure. Choose a database plan that fits how long you need to keep your snapshots.

## Where to start reading

- [World Bank connector](app/connectors/world_bank.py) requests and checks each provider response.
- [Batch refresh](app/worldbank_refresh.py) writes all three series in one transaction using the [snapshot service](app/service.py).
- [API and CSV export](app/main.py) serve the dashboard data and keep downloads tied to the same snapshot. [Browser code](app/static/app.js) applies the range and draws the chart.

The existing dataset, passport, quality, and report endpoints are documented in the app at `/docs`. The OGD CSV importer is available through `python -m app.cli ingest-ogd --help`.

Source code is licensed under the [MIT License](LICENSE).
