"""Refresh official World Bank India observations on an approved deployment.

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
DATASET_IDS = {"wb-ind-sp-pop-totl", "wb-ind-sp-dyn-le00-in", "wb-ind-eg-elc-accs-zs"}
RETRYABLE = {429, 500, 502, 503, 504}


def refresh(token: str, *, base_url: str = BASE_URL, attempts: int = 3, all_indicators: bool = False) -> dict | list[dict]:
    if not token or not token.strip():
        raise RuntimeError("Missing OE_INGEST_ADMIN_TOKEN GitHub secret")
    if not base_url.startswith("https://"):
        raise ValueError("HTTPS is required")
    if not 1 <= attempts <= 5:
        raise ValueError("attempts must be between 1 and 5")

    url = base_url.rstrip("/") + "/api/v1/import/worldbank"
    if not all_indicators:
        url += "/" + INDICATOR
    for attempt in range(1, attempts + 1):
        req = Request(url, data=b"", method="POST", headers={
            "Accept": "application/json"
        })
        req.add_unredirected_header("X-Admin-Token", token)
        try:
            # Timeout allows a Render free web service to wake from sleep.
            with urlopen(req, timeout=180) as response:
                raw = response.read(32769)
            if len(raw) > 32768:
                raise RuntimeError("Unexpectedly large import result")
            result = json.loads(raw)
            results = result if all_indicators else [result]
            expected = DATASET_IDS if all_indicators else {"wb-ind-sp-pop-totl"}
            if (not isinstance(results, list) or len(results) != len(expected)
                    or any(not isinstance(item, dict) or not isinstance(item.get("dataset_id"), str)
                           for item in results)
                    or {item["dataset_id"] for item in results} != expected):
                raise RuntimeError("Unexpected dataset identity")
            for item in results:
                if type(item.get("changed")) is not bool:
                    raise RuntimeError("Invalid changed flag")
                digest = item.get("sha256")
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
        base_url = os.getenv("OE_DEPLOYMENT_URL", "")
        if not base_url:
            raise RuntimeError("Missing OE_DEPLOYMENT_URL GitHub variable")
        results = refresh(os.getenv("OE_INGEST_ADMIN_TOKEN", ""), base_url=base_url, all_indicators=True)
    except (RuntimeError, ValueError, json.JSONDecodeError) as exc:
        print(f"Refresh failed: {exc}", file=sys.stderr)
        return 1
    for result in results:
        status = "new snapshot" if result["changed"] else "unchanged"
        print(f"{result['dataset_id']}: {status} (snapshot {result.get('snapshot_id')})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
