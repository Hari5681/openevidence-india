"""Offline checks for secure, idempotent scheduled refresh client."""
import io
import json
from unittest.mock import patch
from urllib.error import HTTPError, URLError

import pytest
from scripts.refresh_worldbank import refresh


def payload(changed=True):
    return {"dataset_id": "wb-ind-sp-pop-totl",
            "changed": changed, "snapshot_id": 1, "sha256": "a" * 64}


def fake_response(value):
    return io.BytesIO(json.dumps(value).encode("utf-8"))


def test_missing_secret_blocks_network():
    with patch("scripts.refresh_worldbank.urlopen") as request:
        with pytest.raises(RuntimeError, match="Missing"):
            refresh("")
        request.assert_not_called()


def test_requires_https():
    with pytest.raises(ValueError, match="HTTPS"):
        refresh("not-a-real-token", base_url="http://example.test")


def test_post_to_expected_indicator():
    with patch("scripts.refresh_worldbank.urlopen", return_value=fake_response(payload())) as request:
        response = refresh("test-only-secret")
    assert response["changed"] is True
    req = request.call_args.args[0]
    assert req.get_method() == "POST"
    assert req.full_url.endswith("/api/v1/import/worldbank/SP.POP.TOTL")
    assert req.get_header("X-admin-token") == "test-only-secret"
    assert request.call_args.kwargs["timeout"] == 180


def test_unchanged_version_is_accepted():
    with patch("scripts.refresh_worldbank.urlopen", return_value=fake_response(payload(False))):
        assert refresh("test-only-secret")["changed"] is False


def test_wrong_dataset_id_rejected():
    result = payload()
    result["dataset_id"] = "unexpected"
    with patch("scripts.refresh_worldbank.urlopen", return_value=fake_response(result)):
        with pytest.raises(RuntimeError, match="identity"):
            refresh("test-only-secret")


def test_unauthorized_does_not_retry():
    err = HTTPError("https://example.test", 403, "Forbidden", {}, None)
    with patch("scripts.refresh_worldbank.urlopen", side_effect=err) as request:
        with pytest.raises(RuntimeError, match="authorization"):
            refresh("test-only-secret")
    assert request.call_count == 1


def test_retry_transient_failure():
    err = HTTPError("https://example.test", 503, "Unavailable", {}, None)
    with patch("scripts.refresh_worldbank.urlopen", side_effect=[err, fake_response(payload())]) as request, \
         patch("scripts.refresh_worldbank.time.sleep") as sleep:
        assert refresh("test-only-secret")["changed"]
    assert request.call_count == 2
    sleep.assert_called_once_with(10)


def test_exhausted_connection_retries():
    with patch("scripts.refresh_worldbank.urlopen", side_effect=URLError("offline")) as request, \
         patch("scripts.refresh_worldbank.time.sleep"):
        with pytest.raises(RuntimeError, match="unreachable"):
            refresh("test-only-secret", attempts=2)
    assert request.call_count == 2


def test_posts_batch_and_checks_all_three_dataset_ids():
    from scripts.refresh_worldbank import DATASET_IDS

    data = [dict(payload(), dataset_id=key) for key in sorted(DATASET_IDS)]
    with patch("scripts.refresh_worldbank.urlopen", return_value=fake_response(data)) as request:
        result = refresh("test-only-secret", base_url="https://example.test", all_indicators=True)
    assert result == data
    assert request.call_args.args[0].full_url == "https://example.test/api/v1/import/worldbank"
    assert "X-admin-token" in request.call_args.args[0].unredirected_hdrs
    with patch("scripts.refresh_worldbank.urlopen", return_value=fake_response(data[:2])):
        with pytest.raises(RuntimeError, match="identity"):
            refresh("test-only-secret", base_url="https://example.test", all_indicators=True)
