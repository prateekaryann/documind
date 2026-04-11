from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from documind.api.ask import router as ask_router
from documind.api.collections import router as collections_router
from documind.api.documents import router as documents_router
from documind.api.health import router as health_router
from documind.api.usage import router as usage_router
from documind.core.config import settings
from documind.core.exceptions import (
    CollectionNotFoundError,
    DocumentNotFoundError,
    DocumentTooLargeError,
    InsufficientContextError,
    InvalidApiKeyError,
    LLMProviderError,
    RateLimitExceededError,
    UnsupportedFileTypeError,
)
from documind.core.middleware import RateLimitMiddleware


def create_app() -> FastAPI:
    app = FastAPI(
        title="DocuMind",
        description="Production-grade RAG Document Q&A API",
        version="0.1.0",
    )

    # CORS
    if settings.cors_allowed_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_allowed_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    # Rate limiting
    app.add_middleware(RateLimitMiddleware)

    # Routers
    app.include_router(health_router)
    app.include_router(collections_router)
    app.include_router(documents_router)
    app.include_router(ask_router)
    app.include_router(usage_router)

    # Exception handlers
    @app.exception_handler(CollectionNotFoundError)
    async def collection_not_found_handler(
        request: Request, exc: CollectionNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"error": {"code": "not_found", "message": str(exc), "details": {}}},
        )

    @app.exception_handler(DocumentNotFoundError)
    async def document_not_found_handler(
        request: Request, exc: DocumentNotFoundError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=404,
            content={"error": {"code": "not_found", "message": str(exc), "details": {}}},
        )

    @app.exception_handler(DocumentTooLargeError)
    async def document_too_large_handler(
        request: Request, exc: DocumentTooLargeError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=413,
            content={
                "error": {
                    "code": "document_too_large",
                    "message": str(exc),
                    "details": {"max_pages": exc.max_pages},
                }
            },
        )

    @app.exception_handler(UnsupportedFileTypeError)
    async def unsupported_file_type_handler(
        request: Request, exc: UnsupportedFileTypeError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=400,
            content={
                "error": {"code": "unsupported_file_type", "message": str(exc), "details": {}}
            },
        )

    @app.exception_handler(InvalidApiKeyError)
    async def invalid_api_key_handler(request: Request, exc: InvalidApiKeyError) -> JSONResponse:
        return JSONResponse(
            status_code=401,
            content={"error": {"code": "unauthorized", "message": str(exc), "details": {}}},
        )

    @app.exception_handler(RateLimitExceededError)
    async def rate_limit_handler(request: Request, exc: RateLimitExceededError) -> JSONResponse:
        return JSONResponse(
            status_code=429,
            content={"error": {"code": "rate_limit_exceeded", "message": str(exc), "details": {}}},
            headers={"Retry-After": str(exc.retry_after)},
        )

    @app.exception_handler(LLMProviderError)
    async def llm_provider_handler(request: Request, exc: LLMProviderError) -> JSONResponse:
        return JSONResponse(
            status_code=503,
            content={"error": {"code": "llm_provider_error", "message": str(exc), "details": {}}},
        )

    @app.exception_handler(InsufficientContextError)
    async def insufficient_context_handler(
        request: Request, exc: InsufficientContextError
    ) -> JSONResponse:
        return JSONResponse(
            status_code=200,
            content={"error": {"code": "insufficient_context", "message": str(exc), "details": {}}},
        )

    return app


app = create_app()
