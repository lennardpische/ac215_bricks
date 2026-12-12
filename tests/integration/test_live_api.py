"""Integration tests against a deployed BrickedUp API, over HTTP.

    API_URL=https://8-232-61-217.sslip.io uvx pytest tests/integration -v

Skips when API_URL is unset, so it never runs by accident. Read-only and cheap: health, the catalogue, the
limits, the docs page, and one small catalogue build (the same Giza / 100 pieces the Playwright suite uses,
src/frontend-app/e2e/helpers.js QUICK). It never calls generate or /jobs: those cost money (an LLM call) and
count against the daily limits. Standard library only, so it needs nothing but pytest.
"""

import json
import os
import urllib.error
import urllib.request

import pytest

API_URL = os.environ.get("API_URL", "").rstrip("/")
pytestmark = pytest.mark.skipif(not API_URL, reason="API_URL not set (base URL of a deployed API)")

QUICK = {"engine": "massing", "building": "giza", "target": 100}
# A fixed id for this suite, so its calls are not counted against the runner's IP (and are easy to find in logs).
HEADERS = {"X-User-Id": "live-api-integration-test", "Content-Type": "application/json"}


def call(path, body=None, timeout=120):
    req = urllib.request.Request(API_URL + path, headers=HEADERS, method="POST" if body is not None else "GET",
                                 data=json.dumps(body).encode() if body is not None else None)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.headers.get("content-type", ""), r.read()
    except urllib.error.HTTPError as e:   # return the status so the assert shows it, rather than raising here
        return e.code, e.headers.get("content-type", ""), e.read()


def get_json(path, body=None):
    status, ctype, raw = call(path, body)
    assert status == 200, f"{path}: HTTP {status}: {raw[:300]!r}"
    assert ctype.startswith("application/json"), f"{path}: {ctype}"
    return json.loads(raw)


def test_health():
    h = get_json("/api/v1/health")
    assert h["status"] == "ok" and h["node"], h          # degraded means no node: nothing can compile
    assert h["engines"]["massing"] is True


def test_models_lists_the_catalogue():
    m = get_json("/api/v1/models")
    keys = {p["key"] for p in m["engines"]["massing"]["programs"]}
    assert {"giza", "washington", "esb"} <= keys and len(keys) >= 10
    assert m["modes"]["catalogue"] is True
    assert m["limits"]["target_min"] <= QUICK["target"] <= m["limits"]["target_max"]


def test_catalogue_predict_returns_a_valid_model_with_files():
    r = get_json("/api/v1/predict", QUICK)
    assert r["key"] == "giza" and r["engine"] == "massing" and r["mode"] == "catalogue"
    assert r["valid"] is True and r["pieces"] > 0 and r["score"] >= 80, r
    assert set(r["files"]) >= {"model", "validation", "ldr", "parts"}
    # the files it points at are served: model.json is a brick list with the reported piece count
    model = get_json(r["files"]["model"])
    assert len(model["bricks"]) == r["pieces"]
    status, _, ldr = call(r["files"]["ldr"])
    assert status == 200 and ldr.strip()


def test_predict_rejects_an_unknown_building():
    status, _, raw = call("/api/v1/predict", {**QUICK, "building": "no-such-building"})
    assert 400 <= status < 500, (status, raw[:300])


def test_limits_answers():
    lim = get_json("/api/v1/limits")
    assert lim["user_source"] == "header" and lim["day"] and lim["generators"]
    for g in lim["generators"].values():
        assert 0 <= g["remaining"] <= g["limit"]


def test_docs_served():
    status, ctype, raw = call("/docs")
    assert status == 200 and ctype.startswith("text/html") and b"swagger" in raw.lower()
    spec = get_json("/openapi.json")
    assert "/api/v1/predict" in spec["paths"]
