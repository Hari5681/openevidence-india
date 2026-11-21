# Deploy OpenEvidence India to Render

This guide deploys the **actual FastAPI application and static dashboard**
from the public GitHub repository. It is not a GitHub Pages/static-only site.

## Scope and limitations

This repository contains a Render Blueprint (`render.yaml`) for a **temporary
free demo**: one Python web service plus one free PostgreSQL instance.

**Important:** As documented by Render, free PostgreSQL databases expire after
**30 days**, without automatic backups. Render's free web service can sleep after
15 minutes of inactivity and has an ephemeral filesystem. For long-lived
datasets, use persistent managed Postgres and regular backups; do not treat
this configuration as production-ready.

- Render free service docs: https://render.com/docs/free
- Render Blueprint docs: https://render.com/docs/infrastructure-as-code
- Render FastAPI docs: https://render.com/docs/deploy-fastapi

## One-time deployment

1. Visit https://dashboard.render.com and sign in.
2. Create a **New Blueprint**, authorize GitHub and select
   `Hari5681/openevidence-india` (branch `main`).
3. Render reads the root `render.yaml`. Review the planned resources
   before approving: `openevidence-india` (Free web) and
   `openevidence-india-db` (Free PostgreSQL). Do not accept a
   paid upgrade without understanding pricing.
4. Render builds Python dependencies from `requirements-prod.txt`, links
   PostgreSQL through the `DATABASE_URL` environment variable, and
   generates a secret `INGEST_ADMIN_TOKEN`.
5. After Render reports a successful deploy, open the **actual** `onrender.com`
   address displayed in your dashboard. Do not assume any specific hostname.
6. Check `/healthz` for `{"status":"ok"}`; inspect `/docs` for the
   API. The dataset catalog is empty until a real indicator is imported.

## Import first official data

The import API is protected by the randomly generated admin token.

1. In the Render web service dashboard, locate the
   `INGEST_ADMIN_TOKEN` environment variable. Treat it as a password;
   **do not share it, paste it into chat, or commit it to GitHub**.
2. Open your HTTPS dashboard. Select a curated World Bank indicator and
   provide the token in the **Admin token** field.
3. Click **Import official data** and wait for the upstream request.
4. Inspect the dataset's Evidence Passport (source URL, publication terms,
   SHA-256 hash, retrieval date, validation report) and download a CSV
   or evidence report.

The application has no imported statistics by default and does not fabricate
records. The source's specific data rights may require further review.

## Automatic deployments and tests

- `.github/workflows/ci.yml` runs offline backend tests on every push and PR.
- Render's `autoDeployTrigger: checksPass` requests deployment only after
  linked branch checks pass (subject to your Render/GitHub integration setup).
- The app does **not** automatically import new data on a schedule in this
  version. Automated ingestion needs a separate authenticated job, failure
  monitoring, and retry controls.

## After deployment

| Check | Expected |
|---|---|
| `/healthz` | HTTP 200 and `status=ok` |
| `/docs` | Interactive API documentation |
| `/api/v1/datasets` | Initially empty list `[]` |
| Official import | Only succeeds with admin token |
| Repeated import | Does not duplicate unchanged source snapshots |
| Restart | PostgreSQL survives restarts until free plan expiry |

## Local code updates

When commits are made directly from ChatGPT to the connected GitHub repository,
your Windows checkout may be behind. From the project directory:

```powershell
git status
git pull --ff-only origin main
.\.venv\Scripts\python.exe -m pytest -q
```

If you have uncommitted changes, do not discard them: commit or stash them
first before pulling, and resolve conflicts intentionally.

## Before any real production release

Replace the free PostgreSQL instance with durable managed Postgres and
scheduled backups. Add Alembic migrations, rate limiting, auditing, admin
authentication, a rollback procedure, dependency locking, and integration
tests with the live managed database. Review each source license and
attribution requirements. The current system is an **independent MVP**,
not government-certified and not production-hardened.
