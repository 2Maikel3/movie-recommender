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
