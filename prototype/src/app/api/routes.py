"""HTTP routes and request validation."""

import json

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response

from ..etl import ETLPipeline
from ..etl.pipeline import ETLResult
from ..models import (
    DeliveryConfirmation,
    Driver,
    DriverAssignment,
    DriverCreate,
    Item,
    ItemCreate,
    Shipment,
    ShipmentAlert,
    ShipmentCreate,
    ShipmentTracking,
    TrackingEventCreate,
)
from ..services import (
    DuplicateDriverError,
    DuplicateItemError,
    InvalidItemError,
    InvalidPhotoError,
    InvalidShipmentOperationError,
    ItemService,
    NoAvailableDriverError,
    ShipmentNotFoundError,
    ShipmentService,
)

router = APIRouter()


def get_item_service(request: Request) -> ItemService:
    return request.app.state.item_service


def get_shipment_service(request: Request) -> ShipmentService:
    return request.app.state.shipment_service


def get_etl(request: Request) -> ETLPipeline:
    return request.app.state.etl_pipeline


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/items", response_model=list[Item])
def list_items(service: ItemService = Depends(get_item_service)) -> list[Item]:
    return service.list_items()


@router.post("/items", response_model=Item, status_code=status.HTTP_201_CREATED)
def create_item(
    payload: ItemCreate, service: ItemService = Depends(get_item_service)
) -> Item:
    try:
        return service.create_item(payload)
    except InvalidItemError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except DuplicateItemError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post("/drivers", response_model=Driver, status_code=status.HTTP_201_CREATED)
def create_driver(
    payload: DriverCreate,
    service: ShipmentService = Depends(get_shipment_service),
) -> Driver:
    try:
        return service.create_driver(payload)
    except DuplicateDriverError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.get("/drivers", response_model=list[Driver])
def list_drivers(
    service: ShipmentService = Depends(get_shipment_service),
) -> list[Driver]:
    return service.list_drivers()


@router.post(
    "/shipments", response_model=Shipment, status_code=status.HTTP_201_CREATED
)
def create_shipment(
    payload: ShipmentCreate,
    service: ShipmentService = Depends(get_shipment_service),
) -> Shipment:
    try:
        return service.create_shipment(payload)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc


@router.get("/shipments", response_model=list[Shipment])
def list_shipments(
    service: ShipmentService = Depends(get_shipment_service),
) -> list[Shipment]:
    return service.list_shipments()


@router.get("/shipments/{tracking_number}", response_model=ShipmentTracking)
def track_shipment(
    tracking_number: str,
    service: ShipmentService = Depends(get_shipment_service),
) -> ShipmentTracking:
    try:
        return service.get_tracking(tracking_number)
    except ShipmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.post(
    "/shipments/{tracking_number}/events", response_model=ShipmentTracking
)
def add_tracking_event(
    tracking_number: str,
    payload: TrackingEventCreate,
    service: ShipmentService = Depends(get_shipment_service),
) -> ShipmentTracking:
    try:
        return service.add_tracking_event(tracking_number, payload)
    except ShipmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidShipmentOperationError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post(
    "/shipments/{tracking_number}/assign-driver", response_model=Shipment
)
def assign_driver(
    tracking_number: str,
    service: ShipmentService = Depends(get_shipment_service),
) -> Shipment:
    try:
        return service.assign_driver(tracking_number)
    except ShipmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except NoAvailableDriverError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    except InvalidShipmentOperationError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post(
    "/shipments/{tracking_number}/override-driver", response_model=Shipment
)
def override_driver(
    tracking_number: str,
    payload: DriverAssignment,
    service: ShipmentService = Depends(get_shipment_service),
) -> Shipment:
    if payload.driver_id is None:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "driver_id is required for a manual driver override.",
        )
    try:
        return service.override_driver(tracking_number, payload.driver_id)
    except ShipmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidShipmentOperationError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.post(
    "/shipments/{tracking_number}/confirmation",
    response_model=DeliveryConfirmation,
    status_code=status.HTTP_201_CREATED,
)
async def confirm_delivery(
    tracking_number: str,
    photo: UploadFile = File(...),
    notes: str | None = Form(default=None, max_length=1000),
    service: ShipmentService = Depends(get_shipment_service),
) -> DeliveryConfirmation:
    photo_data = await photo.read(10 * 1024 * 1024 + 1)
    try:
        return service.confirm_delivery(
            tracking_number,
            photo.filename or "delivery-proof",
            photo.content_type or "",
            photo_data,
            notes,
        )
    except ShipmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc
    except InvalidPhotoError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except InvalidShipmentOperationError as exc:
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc


@router.get("/shipments/{tracking_number}/confirmation/photo")
def get_delivery_photo(
    tracking_number: str,
    service: ShipmentService = Depends(get_shipment_service),
) -> Response:
    try:
        data, content_type, _filename = service.get_confirmation_photo(tracking_number)
        return Response(
            content=data,
            media_type=content_type,
            headers={"X-Content-Type-Options": "nosniff"},
        )
    except ShipmentNotFoundError as exc:
        raise HTTPException(status.HTTP_404_NOT_FOUND, str(exc)) from exc


@router.get("/alerts", response_model=list[ShipmentAlert])
def list_alerts(
    unresolved_only: bool = True,
    service: ShipmentService = Depends(get_shipment_service),
) -> list[ShipmentAlert]:
    return service.list_alerts(unresolved_only)


# --- ETL ---

@router.post("/etl/ingest", response_model=ETLResult)
def etl_ingest(
    payload: dict,
    etl: ETLPipeline = Depends(get_etl),
) -> ETLResult:
    raw = payload.get("data", "")
    fmt = payload.get("format", "json")
    try:
        return etl.run(raw, fmt)
    except (ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail=str(exc))
