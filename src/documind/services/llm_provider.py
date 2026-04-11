from collections.abc import AsyncGenerator
from typing import Any, Protocol

import httpx
import structlog
from tenacity import retry, stop_after_attempt, wait_exponential

from documind.core.config import settings
from documind.core.exceptions import LLMProviderError

logger = structlog.get_logger()


class LLMProvider(Protocol):
    async def stream_completion(
        self, question: str, chunks: list[dict[str, Any]]
    ) -> AsyncGenerator[str, None]: ...

    async def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIProvider:
    def __init__(self) -> None:
        self.api_key = settings.openai_api_key
        self.base_url = "https://api.openai.com/v1"
        self.timeout = settings.llm_timeout

    def _build_prompt(self, question: str, chunks: list[dict[str, Any]]) -> list[dict[str, str]]:
        context = "\n\n---\n\n".join(
            f"[Source: {c['document_name']}, Page {c['page_number']}]\n{c['content']}"
            for c in chunks
        )
        return [
            {
                "role": "system",
                "content": (
                    "You are a document Q&A assistant. Answer the question based ONLY on "
                    "the provided context. If the context doesn't contain enough information "
                    "to answer, say so. Always reference the source documents and page numbers."
                ),
            },
            {
                "role": "user",
                "content": f"Context:\n{context}\n\nQuestion: {question}",
            },
        ]

    async def stream_completion(
        self, question: str, chunks: list[dict[str, Any]]
    ) -> AsyncGenerator[str, None]:
        messages = self._build_prompt(question, chunks)
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                async with client.stream(
                    "POST",
                    f"{self.base_url}/chat/completions",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={
                        "model": settings.llm_model,
                        "messages": messages,
                        "stream": True,
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: ") and line != "data: [DONE]":
                            import json

                            data = json.loads(line[6:])
                            content = data["choices"][0]["delta"].get("content", "")
                            if content:
                                yield content
            except httpx.TimeoutException:
                raise LLMProviderError("openai", "Request timed out")
            except httpx.HTTPStatusError as e:
                raise LLMProviderError("openai", f"HTTP {e.response.status_code}")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.post(
                    f"{self.base_url}/embeddings",
                    headers={"Authorization": f"Bearer {self.api_key}"},
                    json={"model": settings.embedding_model, "input": texts},
                )
                response.raise_for_status()
                data = response.json()
                return [item["embedding"] for item in data["data"]]
            except httpx.TimeoutException:
                raise LLMProviderError("openai", "Embedding request timed out")
            except httpx.HTTPStatusError as e:
                raise LLMProviderError("openai", f"HTTP {e.response.status_code}")


class AnthropicProvider:
    def __init__(self) -> None:
        self.api_key = settings.anthropic_api_key
        self.timeout = settings.llm_timeout

    async def stream_completion(
        self, question: str, chunks: list[dict[str, Any]]
    ) -> AsyncGenerator[str, None]:
        context = "\n\n---\n\n".join(
            f"[Source: {c['document_name']}, Page {c['page_number']}]\n{c['content']}"
            for c in chunks
        )
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                async with client.stream(
                    "POST",
                    "https://api.anthropic.com/v1/messages",
                    headers={
                        "x-api-key": self.api_key,
                        "anthropic-version": "2023-06-01",
                    },
                    json={
                        "model": "claude-sonnet-4-20250514",
                        "max_tokens": 4096,
                        "stream": True,
                        "system": (
                            "You are a document Q&A assistant. Answer based ONLY on the "
                            "provided context. Reference source documents and page numbers."
                        ),
                        "messages": [
                            {
                                "role": "user",
                                "content": f"Context:\n{context}\n\nQuestion: {question}",
                            }
                        ],
                    },
                ) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data: "):
                            import json

                            data = json.loads(line[6:])
                            if data.get("type") == "content_block_delta":
                                text = data.get("delta", {}).get("text", "")
                                if text:
                                    yield text
            except httpx.TimeoutException:
                raise LLMProviderError("anthropic", "Request timed out")
            except httpx.HTTPStatusError as e:
                raise LLMProviderError("anthropic", f"HTTP {e.response.status_code}")

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=1, max=10))
    async def embed_texts(self, texts: list[str]) -> list[list[float]]:
        # Anthropic doesn't have an embedding API — fall back to OpenAI for embeddings
        openai = OpenAIProvider()
        return await openai.embed_texts(texts)


def get_llm_provider() -> LLMProvider:
    if settings.llm_provider == "anthropic":
        return AnthropicProvider()
    return OpenAIProvider()
