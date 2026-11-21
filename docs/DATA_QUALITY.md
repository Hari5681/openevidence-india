# Data quality, provenance and licensing

OpenEvidence India intentionally does **not** produce a numeric "trust score" or
claim official certification of imported datasets. A passed validation
report means the imported **shape and values** met the tested rules, not that
the publisher's figures, survey methodology or licensing are correct.

## Report API

GET /api/v1/datasets/{dataset_id}/quality

The report references the same **latest immutable snapshot** exposed by
the Evidence Passport and series API. It includes:

- Dataset ID, snapshot ID, SHA-256 hash and retrieval timestamp.
- Existing import-validation status, row counts and any issues.
- First/last reported calendar years and actual numeric observation count.
- **Missing calendar years**: no source observation exists for those years.
- **Empty-value years**: the source includes a row with a null value.
- **Full-span coverage**: numeric observations divided by all calendar years
  from the first to last reported year, inclusive. This is descriptive
  completeness within the reported span, not worldwide/geographic coverage.
- Declared license review status and a clear non-certification disclaimer.

### Formula

Let Y be the set of all whole years in the first-to-last reported range,
and N be the set of such years with non-null numeric observations.

Full-span completeness = 100 * |N| / |Y|.

The report returns null when the imported data has no years. It does not
fill gaps, extrapolate data, correct outliers, or guess the most recent
publication year. A time series can be 100% complete within a historical
span while still being years out of date.

## Testing

- Unit tests check complete, gapped, empty and unreviewed-license cases.
- API tests check that quality metrics match the same source snapshot
  as the series and Evidence Passport.
- GitHub Actions also runs a Node syntax check for the browser app.

## Roadmap (not yet implemented)

- Per-source license review register with human signatures and citations.
- Geographic and demographic coverage definitions per indicator.
- Source publication-date freshness, with source-specific calendars.
- Methodology version change alerts and audit records.
- Accessible chart gaps rather than connecting distant/nonadjacent years.
- Optional per-snapshot comparison when a source revises observations.

Original source data and its license are separate from the repository's MIT
license; no rights are transferred by a data import.
