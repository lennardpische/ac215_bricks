"""CORS: the frontend (another origin) may call the API; other sites may not."""

import importlib

import pytest
from fastapi.testclient import TestClient

from api_service import main, settings


@pytest.fixture
def client(monkeypatch):
    # The middleware reads ALLOWED_ORIGINS when the app is built, so rebuild it with a known list.
    monkeypatch.setenv("ALLOWED_ORIGINS", "http://localhost:3000, https://frontend.example.run.app/")
    return TestClient(importlib.reload(main).app)


def test_allowed_origins_are_parsed_and_trimmed(monkeypatch):
    monkeypatch.setenv("ALLOWED_ORIGINS", " http://localhost:3000 ,https://a.run.app/,, ")
    assert settings.allowed_origins() == ["http://localhost:3000", "https://a.run.app"]


def test_default_allows_the_local_frontend(monkeypatch):
    monkeypatch.delenv("ALLOWED_ORIGINS", raising=False)
    assert settings.allowed_origins() == ["http://localhost:3000"]


def test_the_frontend_origin_gets_cors_headers(client):
    r = client.get("/health", headers={"Origin": "https://frontend.example.run.app"})
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "https://frontend.example.run.app"


def test_preflight_for_predict_is_answered(client):
    r = client.options("/api/v1/predict", headers={
        "Origin": "http://localhost:3000",
        "Access-Control-Request-Method": "POST",
        "Access-Control-Request-Headers": "content-type",
    })
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert "POST" in r.headers["access-control-allow-methods"]


def test_other_origins_get_no_cors_headers(client):
    r = client.get("/health", headers={"Origin": "https://evil.example.com"})
    assert "access-control-allow-origin" not in r.headers
