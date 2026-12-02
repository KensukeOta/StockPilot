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
        yield

    app = FastAPI(title="StockPilot API", version="0.1.0", lifespan=lifespan)
    app.add_middleware(RequestMiddleware)
    app.include_router(router)
    return app


app = create_app()
