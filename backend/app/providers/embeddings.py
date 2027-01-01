from __future__ import annotations

import math
from typing import Protocol
from urllib.parse import quote

import httpx

EMBEDDING_DIMENSIONS = 768
MAX_EMBEDDING_BATCH = 16
_GEMINI_BASE_URL = "https://generativelanguage.googleapis.com"


class EmbeddingProviderError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 503) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class EmbeddingProvider(Protocol):
    async def embed(self, texts: list[str]) -> list[list[float]]: ...


class GeminiEmbeddingProvider:
    def __init__(
        self,
        *,
        api_key: str,
        model: str,
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        self._api_key = api_key
        self._model = model
        self._transport = transport

    async def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if any(not text or len(text) > 12_000 for text in texts):
            raise EmbeddingProviderError(
                "embedding_input_invalid",
                "Embedding input is empty or over the configured size limit.",
                422,
            )
        vectors: list[list[float]] = []
        for offset in range(0, len(texts), MAX_EMBEDDING_BATCH):
            batch = texts[offset : offset + MAX_EMBEDDING_BATCH]
            vectors.extend(await self._embed_batch(batch))
        return vectors

    async def _embed_batch(self, texts: list[str]) -> list[list[float]]:
        model_name = quote(self._model.removeprefix("models/"), safe="-._")
        body = {
            "requests": [
                {
                    "model": f"models/{self._model.removeprefix('models/')}",
                    "content": {"parts": [{"text": text}]},
                    "outputDimensionality": EMBEDDING_DIMENSIONS,
                }
                for text in texts
            ]
        }
        try:
            async with httpx.AsyncClient(
                base_url=_GEMINI_BASE_URL,
                timeout=httpx.Timeout(30.0, connect=3.0),
                follow_redirects=False,
                trust_env=False,
                transport=self._transport,
            ) as client:
                response = await client.post(
                    f"/v1beta/models/{model_name}:batchEmbedContents",
                    headers={
                        "Content-Type": "application/json",
                        "x-goog-api-key": self._api_key,
                    },
                    json=body,
                )
        except httpx.HTTPError as error:
            raise EmbeddingProviderError(
                "embedding_provider_unavailable",
                "The configured embedding provider could not be reached.",
            ) from error
        if len(response.content) > 512 * 1024:
            raise EmbeddingProviderError(
                "embedding_response_too_large",
                "The embedding provider returned an oversized response.",
                502,
            )
        if response.status_code >= 400:
            raise EmbeddingProviderError(
                "embedding_provider_failed",
                "The configured embedding provider rejected the request.",
            )
        try:
            payload = response.json()
        except ValueError as error:
            raise EmbeddingProviderError(
                "embedding_invalid_response",
                "The embedding provider returned malformed JSON.",
                502,
            ) from error
        raw_embeddings = payload.get("embeddings") if isinstance(payload, dict) else None
        if not isinstance(raw_embeddings, list) or len(raw_embeddings) != len(texts):
            raise EmbeddingProviderError(
                "embedding_invalid_response",
                "The embedding provider returned an unexpected result count.",
                502,
            )
        vectors: list[list[float]] = []
        for item in raw_embeddings:
            values = item.get("values") if isinstance(item, dict) else None
            if (
                not isinstance(values, list)
                or len(values) != EMBEDDING_DIMENSIONS
                or any(
                    not isinstance(value, (int, float)) or not math.isfinite(value)
                    for value in values
                )
            ):
                raise EmbeddingProviderError(
                    "embedding_invalid_response",
                    "The embedding provider returned an invalid vector.",
                    502,
                )
            vectors.append([float(value) for value in values])
        return vectors
