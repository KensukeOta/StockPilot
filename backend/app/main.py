from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import router
from app.core.config import Settings
from app.core.logging import configure_logging
from app.core.middleware import RequestMiddleware


def create_app(settings: Settings | None = None) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.settings = settings if settings is not None else Settings()
        configure_logging()
        from app.infrastructure.database import build_engine, database_url

        url = database_url(app.state.settings)
        engine = build_engine(url) if url is not None else None
        app.state.db_engine = engine
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    app = FastAPI(title="StockPilot API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestMiddleware)
    app.include_router(router)
    return app


app = create_app()
