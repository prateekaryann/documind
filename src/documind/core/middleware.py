import time

import structlog
from redis import Redis
from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from documind.core.config import settings

logger = structlog.get_logger()


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(self, app: object) -> None:
        super().__init__(app)
        try:
            self.redis = Redis.from_url(settings.redis_url, decode_responses=True)
            self.redis.ping()
        except Exception:
            logger.warning("Redis unavailable, rate limiting disabled (fail-open)")
            self.redis = None

    async def dispatch(
        self, request: Request, call_next: RequestResponseEndpoint
    ) -> Response:
        if request.url.path in ("/health", "/docs", "/redoc", "/openapi.json"):
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        if not api_key or not self.redis:
            return await call_next(request)

        is_upload = request.method == "POST" and "/documents" in request.url.path
        limit = (
            settings.rate_limit_upload_per_minute
            if is_upload
            else settings.rate_limit_qa_per_minute
        )
        key_prefix = "upload" if is_upload else "qa"
        redis_key = f"ratelimit:{key_prefix}:{api_key[:16]}"

        try:
            current = self.redis.get(redis_key)
            count = int(current) if current else 0

            if count >= limit:
                ttl = self.redis.ttl(redis_key)
                retry_after = max(ttl, 1)
                return JSONResponse(
                    status_code=429,
                    content={
                        "error": {
                            "code": "rate_limit_exceeded",
                            "message": f"Rate limit exceeded. Retry after {retry_after}s",
                            "details": {},
                        }
                    },
                    headers={
                        "Retry-After": str(retry_after),
                        "X-RateLimit-Limit": str(limit),
                        "X-RateLimit-Remaining": "0",
                        "X-RateLimit-Reset": str(int(time.time()) + retry_after),
                    },
                )

            pipe = self.redis.pipeline()
            pipe.incr(redis_key)
            pipe.expire(redis_key, 60)
            pipe.execute()

            response = await call_next(request)
            remaining = max(limit - count - 1, 0)
            response.headers["X-RateLimit-Limit"] = str(limit)
            response.headers["X-RateLimit-Remaining"] = str(remaining)
            response.headers["X-RateLimit-Reset"] = str(int(time.time()) + 60)
            return response

        except Exception:
            logger.warning("Rate limit check failed, allowing request (fail-open)")
            return await call_next(request)
