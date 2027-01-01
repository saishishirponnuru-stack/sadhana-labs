from __future__ import annotations

import json

import httpx
import pytest

from app.providers.embeddings import (
    EMBEDDING_DIMENSIONS,
    EmbeddingProviderError,
    GeminiEmbeddingProvider,
)


@pytest.fixture
def anyio_backend() -> str:
    return "asyncio"


@pytest.mark.anyio
async def test_gemini_embeddings_are_dimension_checked_and_auth_stays_in_header() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.host == "generativelanguage.googleapis.com"
        assert request.headers["x-goog-api-key"] == "test-key-not-a-secret"
        payload = json.loads(request.content)
        assert payload["requests"][0]["outputDimensionality"] == EMBEDDING_DIMENSIONS
        return httpx.Response(
            200,
            json={"embeddings": [{"values": [0.0] * EMBEDDING_DIMENSIONS}]},
        )

    provider = GeminiEmbeddingProvider(
        api_key="test-key-not-a-secret",
        model="text-embedding-model",
        transport=httpx.MockTransport(handler),
    )

    embeddings = await provider.embed(["authorized test fixture"])

    assert len(embeddings) == 1
    assert len(embeddings[0]) == EMBEDDING_DIMENSIONS
    assert "test-key-not-a-secret" not in str(embeddings)


@pytest.mark.anyio
async def test_gemini_embedding_rejects_malformed_vector_without_exposing_provider_body() -> None:
    provider = GeminiEmbeddingProvider(
        api_key="test-key",
        model="text-embedding-model",
        transport=httpx.MockTransport(
            lambda _request: httpx.Response(
                200,
                json={"embeddings": [{"values": [0.0]}]},
            )
        ),
    )

    with pytest.raises(EmbeddingProviderError, match="invalid vector"):
        await provider.embed(["test input"])
