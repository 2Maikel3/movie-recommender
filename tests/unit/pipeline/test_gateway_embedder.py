import numpy as np
import pytest

from src.pipeline.embedders import GatewayEmbedder, get_embedder


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def raise_for_status(self):
        return None

    def json(self):
        return self.payload


class FakeSession:
    def __init__(self, dimensions, shuffle=False):
        self.dimensions = dimensions
        self.shuffle = shuffle
        self.calls = []

    def post(self, url, headers, json, timeout):
        self.calls.append(json)
        data = [
            {"index": i, "embedding": [float(i + 1)] + [0.0] * (self.dimensions - 1)}
            for i in range(len(json["input"]))
        ]
        if self.shuffle:
            data.reverse()
        return FakeResponse({"data": data})


def test_batches_requests_and_restores_order():
    session = FakeSession(4, shuffle=True)
    embedder = GatewayEmbedder(
        "openai/text-embedding-3-small", 4, api_key="k", batch_size=2, session=session
    )

    matrix = embedder.embed(["a", "b", "c"])

    assert [len(call["input"]) for call in session.calls] == [2, 1]
    assert session.calls[0]["dimensions"] == 4
    assert matrix.shape == (3, 4)
    assert np.allclose(np.linalg.norm(matrix, axis=1), 1.0)


def test_wrong_dimensions_are_rejected():
    session = FakeSession(3)
    embedder = GatewayEmbedder("m/x", 4, api_key="k", session=session)

    with pytest.raises(ValueError, match="dimensions"):
        embedder.embed(["a"])


def test_missing_key_fails_clearly(monkeypatch):
    monkeypatch.delenv("AI_GATEWAY_API_KEY", raising=False)

    with pytest.raises(RuntimeError, match="AI_GATEWAY_API_KEY"):
        GatewayEmbedder("m/x", 4)


def test_spec_parsing(monkeypatch):
    monkeypatch.setenv("AI_GATEWAY_API_KEY", "k")

    sized = get_embedder("gateway:openai/text-embedding-3-small:512")
    default = get_embedder("gateway:openai/text-embedding-3-small")

    assert (sized.name, sized.dimensions) == ("openai/text-embedding-3-small", 512)
    assert (default.name, default.dimensions) == ("openai/text-embedding-3-small", 1536)


class GeminiResponse:
    def __init__(self, status_code, payload=None, text=""):
        self.status_code = status_code
        self._payload = payload
        self.text = text

    def json(self):
        return self._payload


class GeminiSession:
    def __init__(self, dimensions, statuses=()):
        self.dimensions = dimensions
        self.statuses = list(statuses)
        self.calls = []

    def post(self, url, headers, json, timeout):
        self.calls.append((url, headers, json))
        if self.statuses:
            status = self.statuses.pop(0)
            if status != 200:
                return GeminiResponse(status, text="nope")
        rows = [
            {"values": [float(i + 1)] + [0.0] * self.dimensions}
            for i in range(len(json["requests"]))
        ]
        return GeminiResponse(200, {"embeddings": rows})


def test_gemini_embedder_batches_truncates_and_normalises():
    from src.pipeline.embedders import GeminiEmbedder

    session = GeminiSession(4)
    embedder = GeminiEmbedder("gemini-embedding-001", 4, api_key="k", batch_size=2, session=session)
    matrix = embedder.embed(["a", "b", "c"])

    assert matrix.shape == (3, 4)
    assert np.allclose(np.linalg.norm(matrix, axis=1), 1.0)
    assert len(session.calls) == 2
    url, headers, payload = session.calls[0]
    assert url.endswith("/gemini-embedding-001:batchEmbedContents")
    assert headers["x-goog-api-key"] == "k"
    assert payload["requests"][0]["taskType"] == "RETRIEVAL_DOCUMENT"
    assert payload["requests"][0]["outputDimensionality"] == 4


def test_gemini_embedder_retries_rate_limits_and_falls_back_to_nested_options():
    from src.pipeline.embedders import GeminiEmbedder

    waits = []
    session = GeminiSession(4, statuses=[429, 400, 200])
    embedder = GeminiEmbedder(
        "gemini-embedding-001", 4, api_key="k", session=session, sleep=waits.append
    )
    embedder.embed(["a"])

    assert waits == [61]
    assert "embedContentConfig" in session.calls[-1][2]["requests"][0]


def test_gemini_embedder_reports_hard_errors(monkeypatch):
    from src.pipeline.embedders import GeminiEmbedder

    session = GeminiSession(4, statuses=[403])
    embedder = GeminiEmbedder("gemini-embedding-001", 4, api_key="k", session=session)
    with pytest.raises(RuntimeError, match="403"):
        embedder.embed(["a"])


def test_get_embedder_builds_gemini_specs(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "k")
    embedder = get_embedder("gemini")
    assert (embedder.name, embedder.dimensions) == ("gemini-embedding-001", 768)
    assert get_embedder("gemini:512").dimensions == 512


def test_gemini_embedder_resumes_from_its_cache(tmp_path):
    from src.pipeline.embedders import GeminiEmbedder

    cache = tmp_path / "cache" / "gemini.jsonl"
    first = GeminiEmbedder("gemini-embedding-001", 4, api_key="k", batch_size=2,
                           session=GeminiSession(4), cache_path=cache)
    expected = first.embed(["a", "b", "c"])

    session = GeminiSession(4)
    again = GeminiEmbedder("gemini-embedding-001", 4, api_key="k", batch_size=2,
                           session=session, cache_path=cache)
    matrix = again.embed(["a", "b", "c", "d"])

    assert len(session.calls) == 1
    assert [r["content"]["parts"][0]["text"] for r in session.calls[0][2]["requests"]] == ["d"]
    assert np.allclose(matrix[:3], expected)
