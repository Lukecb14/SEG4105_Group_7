"""Core business logic. Knows nothing about HTTP or SQL."""

from ..models import Item, ItemCreate
from ..repositories import ItemRepository


class InvalidItemError(ValueError):
    """Raised when an item breaks a business rule."""


class DuplicateItemError(ValueError):
    """Raised when an item with the same name already exists."""


class ItemService:
    def __init__(self, repository: ItemRepository) -> None:
        self._repository = repository

    def list_items(self) -> list[Item]:
        return self._repository.list_all()

    def create_item(self, data: ItemCreate) -> Item:
        name = data.name.strip()
        if not name:
            raise InvalidItemError("Item name must not be blank.")
        description = data.description.strip() if data.description else None
        if self._repository.get_by_name(name) is not None:
            raise DuplicateItemError(f"An item named '{name}' already exists.")
        return self._repository.add(name, description or None)
