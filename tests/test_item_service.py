"""Unit tests for the service layer against a real SQLite repository."""

import pytest

from src.app.models import ItemCreate
from src.app.repositories import ItemRepository
from src.app.services import DuplicateItemError, ItemService


@pytest.fixture
def service(tmp_path):
    return ItemService(ItemRepository(str(tmp_path / "test.db")))


def test_create_item_trims_whitespace(service):
    item = service.create_item(ItemCreate(name=" Lamp ", description="  "))
    assert item.name == "Lamp"
    assert item.description is None


def test_duplicate_item_raises(service):
    service.create_item(ItemCreate(name="Lamp"))
    with pytest.raises(DuplicateItemError):
        service.create_item(ItemCreate(name="Lamp"))


def test_list_items_returns_in_insert_order(service):
    service.create_item(ItemCreate(name="A"))
    service.create_item(ItemCreate(name="B"))
    assert [item.name for item in service.list_items()] == ["A", "B"]
