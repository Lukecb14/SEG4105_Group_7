"""FastAPI application entry point.

Run locally with:  uvicorn src.app.main:app --reload
"""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI

from .api import router
from .etl import ETLPipeline
from .repositories import ItemRepository, ShipmentRepository
from .services import ItemService, ShipmentService

DEFAULT_DB_PATH = "app.db"


def create_app(db_path: str | None = None) -> FastAPI:
    """Build the app and wire the layers together (API -> service -> repository)."""
    resolved_path = db_path or os.getenv("APP_DB_PATH", DEFAULT_DB_PATH)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.item_service = ItemService(ItemRepository(resolved_path))
        shipment_service = ShipmentService(ShipmentRepository(resolved_path))
        app.state.shipment_service = shipment_service
        app.state.etl_pipeline = ETLPipeline(shipment_service)
        yield

    app = FastAPI(
        title="Shipping Management API",
        description="Shipment tracking, driver assignment, and delivery confirmation.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.include_router(router)
    return app


app = create_app()
