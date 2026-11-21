# OpenEvidence India — Architecture and delivery specification

## 1. Scope and positioning

**Mission:** produce reproducible descriptive insights from permissioned public datasets, with publisher attribution, traceable bytes and calculation lineage. It is an independent application and cannot certify data on behalf of a government agency or the World Bank.

**Core workflow:** identify an approved dataset → fetch/download it → retain exact source bytes → validate schema/types → write an immutable snapshot → compute limited descriptive statistics → render a chart/table → attach an evidence passport → export a reproducible report.

**Design rule:** no placeholder statistics; unknown or missing values must appear as missing.

## 2. C4-style component architecture

```mermaid
flowchart TD
  User[Analyst / Student] --> UI[Responsive browser UI]
  UI --> API[FastAPI v1 API]
  API --> Ingest[Curated ingestion service]
  Ingest --> WB[World Bank Indicators API]
  Ingest --> OGD[Manually downloaded OGD India CSV]
  Ingest --> Validate[Schema and data validation]
  Validate --> Snapshot[(Immutable dataset snapshots)]
  Snapshot --> DB[(Postgres production / SQLite dev)]
  API --> Analysis[Pure descriptive analytics]
  Analysis --> DB
  API --> Evidence[Passport + change comparison + exports]
  Evidence --> DB
  CI[GitHub Actions tests] --> API
```

**Current implementation**: FastAPI, Python, SQLAlchemy, default SQLite with `DATABASE_URL` option for PostgreSQL. Dependency-free browser client (HTML/CSS/JS with SVG charts). Avoid migrating to Next.js until team size, SSR requirements or product complexity justify it. The backend already exposes versioned JSON endpoints, allowing a React or mobile client later.

**Production target**: managed Postgres, object storage for signed source snapshots, Alembic migrations, background queue for scheduled imports, RBAC admin controls, reverse proxy with HTTPS, rate limiting, observability and public read replicas/caching. Do **not** call this starter production-ready until these are implemented and exercised.

## 3. Data connector policy and provenance

| Connector | Implemented | Source endpoint | Rights / limitations |
|---|---|---|---|
| World Bank Indicators API | Yes, on demand | `https://api.worldbank.org/v2/country/IND/indicator/{allowlisted_id}` | World Bank dataset terms: default CC BY 4.0 with additional terms and possible third-party exclusions; evaluate each indicator prior to public redistribution |
| OGD India | Yes, manual CSV CLI | Dataset-specific original `https://data.gov.in/resource/...` URL | GODL-India for qualifying resources; human must verify record, attribution, and exclusion applicability |
| OGD India API-key resource | No | Must use resource-specific API and key | Requires verified developer access, resource-specific schema, permission, limit and refresh contract |
| NDAP | Not a connector | Public portal link only | Do not treat NDAP presence as permission to redistribute |

**Source metadata** captured: publisher, original URL, license name/URL/status, geographic scope, unit, explanatory note, import timestamp, raw SHA-256, raw bytes, validation findings, source-version ID, observations. `license_status` signals review state and **never** claims official certification.

**W3C alignment:** represent datasets with DCAT3-style identifiers/publisher/distributions and PROV-style entities (source snapshot), activities (ingestion/validation), and generated artifacts (analysis). Actual JSON-LD serialization is a later milestone; the MVP relational model preserves the necessary fields but does not claim complete DCAT/PROV conformance.

**Integrity guarantee:** SHA-256 detects changes to the stored source bytes; it does not authenticate a source's accuracy. Maintain signed audit events and offsite immutable storage before claiming tamper resistance against privileged administrators.

**Governance:** a curated upstream allowlist prevents SSRF; no user-supplied remote URLs; restrict imported file size/CSV columns; administrator-only writes in production; raw source data is retained; do not collect personally identifiable information in MVP.

## 4. API contracts (implemented)

- `GET /healthz` service liveness
- `GET /api/v1/sources` source registry + reviewed descriptors
- `POST /api/v1/import/worldbank/{indicator}` optional `X-Admin-Token`; admin token mandatory in `APP_ENV=production`
- `GET /api/v1/datasets` imported catalog
- `GET /api/v1/datasets/{id}/series?start_year=&end_year=` observations and computed statistics
- `GET /api/v1/datasets/{id}/passport` attribution, validation, licensing, hash
- `GET /api/v1/datasets/{id}/snapshots` version history
- `GET /api/v1/datasets/{id}/diff?older=&newer=` actual year-by-year changes
- `GET /api/v1/datasets/{id}/export.csv` typed source values with snapshot reference
- `GET /api/v1/datasets/{id}/report.md` documented report with calculated results and limitations

The backend publishes interactive OpenAPI docs under `/docs`.

## 5. Validation policy (implemented)

1. JSON/CSV schema accepts a single annual India time series per dataset.
2. Reject invalid years, duplicate years, nonfinite numeric values, unexpectedly negative counts, oversized input.
3. Preserve null observations; never impute missing values silently.
4. Log count of received rows, accepted rows, rejected rows and missing values; fail whole import if ambiguous.
5. SHA-256 compare original bytes for immutable snapshot de-duplication.
6. Store old versions without overwriting them; independently reproduce results per snapshot.

**Planned tests:** statistical outlier flagging without silent correction, source coverage checks, schema drift alarms, geospatial boundaries, version-to-version false positive audits, post-import dimensional consistency checks.

**Indicators intentionally not merged:** World Bank's modeled ILO unemployment rate and PLFS survey unemployment rate are methodologically different. No cross-source comparison is allowed without explicit method/period normalization.

## 6. Analytics (implemented)

Exact sample size, missing-value count, calendar-year gaps, data coverage, minimum, maximum, mean, median, first/latest recorded values, absolute change, relative change only when initial denominator is nonzero. Interactive SVG time-series visualization and exported CSV. **No** inferential statistical conclusions, causal claims, AI answers, or forecasts in the MVP.

**Next:** percentiles, robust trends with confidence intervals where valid, consistent inflation adjustments, geography/time harmonization, explicit uncertainty estimates, reproducible DuckDB/Polars scripts, curated indicator comparisons and notebook exports.

## 7. UI product design

- Light, restrained palette; generous whitespace; emerald data accents; reusable card/panel primitives.
- Responsive left navigation → compact mobile navigation; responsive two-column evidence/table layout.
- Dataset import actions visibly separate from read-only browsing; empty state when no official data has been imported.
- Dataset source context, license review, validation, provenance fingerprint and methodology always adjacent to chart and report.
- Keyboard-accessible native form controls; semantic markup; textual data table; SVG accessible role and description.
- Current SVG is a simple connected line: missing/null points are omitted from connecting rows, so non-consecutive years can visually connect. This is **explicitly disclosed** and must be upgraded to true gap-aware segments and keyboard chart inspection prior to an accessibility release.

## 8. Threat model and production hardening gate

- **SSRF:** only fixed World Bank host and allowlisted indicators are fetched. Manual OGD import validates official URL but the CLI does **not** fetch it.
- **Injection:** ORM parameterized SQL; frontend uses `textContent` and elements, not API-supplied `innerHTML`.
- **Tokens:** required for imports in production, never persisted by frontend, transport must use HTTPS. Future RBAC and rate limits needed.
- **Resources:** 2 MB upstream payload/10 MB manual CSV; max 50k observations; request timeout; cache/rate limiting planned.
- **Audit:** preserve raw source data and historical snapshots; no user deletion interface; migration and signed audit events planned.
- **Supply chain:** GitHub Actions tests and pinned package ranges; pin action SHAs, lock dependencies, dependency scanning and SBOM before public production.
- **Legal:** reassess every specific dataset, license exception and attribution before distribution; avoid logos, implying endorsement, or calling results "officially certified."

## 9. Staged release plan and acceptance criteria

| Stage | Deliverable | Exit criteria |
|---|---|---|
| **0 — Working baseline (included)** | Source registry, real WB connector, manual OGD CSV import, snapshots, validation, descriptive analytics, UI, CI tests | Local test suite passes; on-network API import provides source-backed India series; exports contain no fabricated values |
| **1 — Reliability (1–2 weeks)** | Alembic, Postgres, schema contracts, ingestion job logs, retry/caching, real API integration tests | Restore/re-import same snapshots idempotently; no data loss under restart; failure alerting |
| **2 — Trusted India data (2–3 weeks)** | 2–3 approved OGD resources, human-reviewed license register, automated API-key connector if permitted, full data quality checks | Source-specific permissions recorded; 95%+ expected schema acceptance on a published labeled fixture set; no unreviewed license flagged certified |
| **3 — Better analytics (2–3 weeks)** | Filtering, cross-source definition checks, documented transformations, accessible charts, reproducible notebook exports | Every chart series has original source, method, date range, gaps and unit; comparison refuses incompatible definitions |
| **4 — Operational deployment (2–3 weeks)** | Identity/roles, schedules, observability, backups, rollback rehearsals, signed source manifests, CI/CD | Green security + integration tests; measured recovery drills; no public write endpoints |
| **5 — User-tested product (ongoing)** | Usability study with 5+ target users; performance and accessibility audits; publish actual results | Demonstrable real questions answered accurately, source traceability, published known limitations |

These are rough estimates and not performance claims. Prefer shipping a narrow truthful product over a wide untested dashboard.

## 10. Source and standards references

- India GODL: https://data.gov.in/Godl
- India OGD portal help (API key): https://data.gov.in/help
- World Bank dataset terms: https://www.worldbank.org/ext/en/legal/terms-conditions/datasets
- World Bank indicator API documentation: https://datahelpdesk.worldbank.org/knowledgebase/articles/889392-about-the-indicators-api
- W3C DCAT 3: https://www.w3.org/TR/vocab-dcat-3/
- W3C PROV-O: https://www.w3.org/TR/prov-o/
