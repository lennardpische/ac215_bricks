"""Shared fixtures: every test gets fresh, in-memory usage counters, so the daily limits one test uses up do not
leak into the next (tests that want Redis or other limits replace `limits.limiter` themselves)."""

import pytest

from api_service import limits, state


@pytest.fixture(autouse=True)
def fresh_limits(monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setattr(limits, "limiter", limits.Limiter(state.MemoryCounters()))
