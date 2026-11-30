"""Controller layer: HTTP routes and request validation."""

from fastapi import APIRouter, Depends, HTTPException, Request, status

from ..models import Item, ItemCreate
from ..services import DuplicateItemError, InvalidItemError, ItemService

router = APIRouter()


def get_item_service(request: Request) -> ItemService:
    return request.app.state.item_service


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
