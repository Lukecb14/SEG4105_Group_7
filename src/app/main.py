"""FastAPI application entry point.

Run locally with:  uvicorn src.app.main:app --reload
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api import router
from .repositories import ItemRepository
from .services import ItemService

DEFAULT_DB_PATH = "app.db"


def create_app(db_path: str | None = None) -> FastAPI:
    """Build the app and wire the layers together (API -> service -> repository)."""
    resolved_path = db_path or os.getenv("APP_DB_PATH", DEFAULT_DB_PATH)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.item_service = ItemService(ItemRepository(resolved_path))
        yield

    app = FastAPI(title="SEG4105 Group 7 API", version="1.0.0", lifespan=lifespan)
    app.include_router(router)
    return app


app = create_app()
