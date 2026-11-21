"""Refresh official World Bank India population observations.

Uses only Python standard library. The deployed API is responsible for source
validation, immutable snapshots, and deduplication of unchanged responses.
"""
from __future__ import annotations

import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

BASE_URL = "https://openevidence-india.onrender.com"
INDICATOR = "SP.POP.TOTL"
RETRYABLE = {429, 500, 502, 503, 504}


def refresh(token: str, *, base_url: str = BASE_URL, attempts: int = 3) -> dict:
    if not token or not token.strip():
        raise RuntimeError("Missing OE_INGEST_ADMIN_TOKEN GitHub secret")
    if not base_url.startswith("https://"):
        raise ValueError("HTTPS is required")
    if not 1 <= attempts <= 5:
        raise ValueError("attempts must be between 1 and 5")

    url = base_url.rstrip("/") + "/api/v1/import/worldbank/" + INDICATOR
    for attempt in range(1, attempts + 1):
        req = Request(url, data=b"", method="POST", headers={
            "X-Admin-Token": token, "Accept": "application/json"
        })
        try:
            # Timeout allows a Render free web service to wake from sleep.
            with urlopen(req, timeout=180) as response:
                raw = response.read(32769)
            if len(raw) > 32768:
                raise RuntimeError("Unexpectedly large import result")
            result = json.loads(raw)
            if not isinstance(result, dict) or result.get("dataset_id") != "wb-ind-sp-pop-totl":
                raise RuntimeError("Unexpected dataset identity")
            if type(result.get("changed")) is not bool:
                raise RuntimeError("Invalid changed flag")
            digest = result.get("sha256")
            if not isinstance(digest, str) or len(digest) != 64:
                raise RuntimeError("Invalid source digest")
            return result
        except HTTPError as exc:
            if exc.code in (401, 403):
                raise RuntimeError("Import authorization failed; check the GitHub secret") from None
            if exc.code not in RETRYABLE or attempt == attempts:
                raise RuntimeError(f"Import returned HTTP {exc.code}") from None
            print(f"Transient HTTP {exc.code}; retrying")
        except (URLError, TimeoutError, ConnectionError):
            if attempt == attempts:
                raise RuntimeError("Import endpoint was unreachable after retries") from None
            print("Temporary connection problem; retrying")
        if attempt < attempts:
            time.sleep(10 * attempt)
    raise RuntimeError("Refresh attempts exhausted")


def main() -> int:
    try:
        result = refresh(os.getenv("OE_INGEST_ADMIN_TOKEN", ""))
    except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Refresh failed: {exc}", file=sys.stderr)
        return 1
    print("World Bank population: " + ("new snapshot" if result["changed"] else "unchanged"))
    print(f"Dataset: {result['dataset_id']}")
    print(f"Snapshot: {result.get('snapshot_id', 'unknown')}")
    print(f"Source SHA-256: {result['sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
