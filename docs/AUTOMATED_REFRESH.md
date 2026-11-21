# Weekly official-data refresh

OpenEvidence India now has a scheduled **GitHub Actions** workflow that
checks the World Bank population series every **Monday at 11:07 AM IST**
(05:37 UTC). It can also be run manually.

## One-time setup: connect a private administrator token

The Render web service has an environment variable named
INGEST_ADMIN_TOKEN. That value is **not** automatically available to GitHub.

1. In the Render dashboard, open **openevidence-india > Environment** and
   securely copy the value of INGEST_ADMIN_TOKEN.
2. Open the GitHub [Actions secrets page](https://github.com/Hari5681/openevidence-india/settings/secrets/actions).
3. Select **New repository secret** and name it OE_INGEST_ADMIN_TOKEN.
4. Paste the exact existing Render INGEST_ADMIN_TOKEN as the secret value.
5. Save. Never share or commit that value; rotate it immediately if exposed.
6. Open [the weekly refresh workflow](https://github.com/Hari5681/openevidence-india/actions/workflows/weekly-worldbank-refresh.yml)
   and choose **Run workflow > Run workflow** on main.
7. When the run completes, confirm the [dataset snapshots](https://openevidence-india.onrender.com/api/v1/datasets/wb-ind-sp-pop-totl/snapshots)
   still exist and a duplicate has not been created for unchanged bytes.

No GitHub repository secret can be created by simply connecting ChatGPT
to GitHub. You must add the encrypted secret in your GitHub settings.

## What happens on each run?

- Python sends an HTTPS POST to the allowlisted population-import endpoint.
- The request uses your private admin token in the X-Admin-Token header.
- The Render service downloads its World Bank API response and validates it.
- The source's SHA-256 digest determines whether a new immutable snapshot
  is needed. Identical bytes do not create duplicates.
- GitHub logs the snapshot ID and digest, not the admin token.
- Temporary connection and upstream 5xx errors retry up to 3 times.
  Authorization errors fail immediately.

**This is not a GitHub streak generator.** Its purpose is maintaining
a traceable real dataset. Weekly checks do not guarantee new published data.

## Limitations and operational risks

- Annual population figures do not normally change every week.
- GitHub scheduled jobs can be late or dropped. On public repositories,
  a schedule may be disabled after 60 days of inactivity.
- Render's free service can cold-start. The script allows up to 180 seconds
  per request.
- Render's free PostgreSQL expires after 30 days and has no durable backup
  guarantee. Upgrade or migrate before relying on this as a permanent archive.
- Dataset rights are still tagged as terms_identified_not_certified, and
  automatic imports never certify upstream accuracy or licensing.
- Before production use, add secret rotation, alerting, durable database
  backups and live integration tests.

References: https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows
and https://docs.github.com/en/actions/how-tos/write-workflows/choose-what-workflows-do/use-secrets
