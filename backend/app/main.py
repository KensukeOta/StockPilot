from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.errors import register_error_handlers
from app.api.router import router
from app.core.body_limit import AuthBodyLimitMiddleware
from app.core.config import Settings
from app.core.csrf import CSRFMiddleware
from app.core.logging import configure_logging
from app.core.middleware import RequestMiddleware
from app.infrastructure.rate_limit import hmac_key
from app.infrastructure.redis import build_redis, redis_url


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings if settings is not None else Settings()
        configure_logging()
        from app.infrastructure.database import build_engine, database_url

        redis_address = redis_url(app.state.settings)
        secret = hmac_key(app.state.settings)
        url = database_url(app.state.settings)
        engine = build_engine(url) if url is not None else None
        app.state.db_engine = engine
        try:
            client = build_redis(redis_address) if redis_address else None
            app.state.redis_client = client
            app.state.rate_limit_secret = secret
            try:
                yield
            finally:
                if client is not None:
                    client.close()
                    client.connection_pool.disconnect()
        finally:
            if engine is not None:
                engine.dispose()

    app = FastAPI(title="StockPilot API", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.add_middleware(AuthBodyLimitMiddleware)
    app.add_middleware(CSRFMiddleware)
    app.add_middleware(RequestMiddleware)
    app.include_router(router)
    return app


app = create_app()
