from types import SimpleNamespace

import pytest
from google.genai import errors

from backend.app.services.analysis import ModelUnavailable
from scripts import ingest_knowledge as ingest


@pytest.mark.parametrize(("text", "first_count"), [("ab", 32), ("x" * 1300, 15)])
def test_batches_obey_input_and_token_limits(text, first_count):
    rows = [{"retrieval_text": text}] * 40
    chunks = list(ingest.batches(rows, 32))
    assert len(chunks[0]) == first_count
    assert sum(map(len, chunks)) == 40
    assert all(sum(ingest.token_budget(row["retrieval_text"]) for row in chunk) <= 20_000 for chunk in chunks)


def test_rolling_budget_waits_before_exceeding_limits(monkeypatch):
    clock = [0.0]
    monkeypatch.setattr(ingest.time, "monotonic", lambda: clock[0])
    monkeypatch.setattr(ingest.time, "sleep", lambda seconds: clock.__setitem__(0, clock[0] + seconds))
    budget = ingest.EmbeddingBudget()
    budget.reserve(["small"] * 50)
    budget.reserve(["small"])
    assert clock[0] == 60
    budget.reserve(["x" * 19_000])
    budget.reserve(["x" * 1_000])
    assert clock[0] == 120


def test_daily_quota_stops_before_retry(monkeypatch):
    error = errors.ClientError(429, {
        "error": {"message": "Quota exceeded", "details": [{"violations": [
            {"quotaId": "EmbedContentRequestsPerDayPerProject"}
        ]}]}
    })
    calls = []
    def request(*args, **kwargs):
        calls.append(True)
        raise error
    monkeypatch.setattr(ingest.time, "sleep", lambda _: pytest.fail("Daily quota must stop without waiting"))
    with pytest.raises(ModelUnavailable, match="embedding_daily_quota_exhausted"):
        ingest.embeddings(SimpleNamespace(embeddings=request), [{"retrieval_text": "sample"}], ingest.EmbeddingBudget())
    assert len(calls) == 1


def test_transient_errors_retry_with_exponential_backoff(monkeypatch):
    pauses = []
    attempts = []
    reservations = []

    def request(texts, **kwargs):
        attempts.append(texts)
        raise errors.ServerError(503, {"error": {"message": "Temporarily unavailable"}})

    monkeypatch.setattr(ingest.random, "uniform", lambda *_: 0)
    monkeypatch.setattr(ingest.time, "sleep", pauses.append)
    with pytest.raises(ModelUnavailable, match="embedding_quota_or_provider_failure"):
        ingest.embeddings(SimpleNamespace(embeddings=request), [{"retrieval_text": "sample"}],
                          SimpleNamespace(reserve=reservations.append))
    assert len(attempts) == len(reservations) == 3
    assert pauses == [2, 4]
