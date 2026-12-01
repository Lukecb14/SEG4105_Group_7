"""Schemas / domain models shared by every layer."""

from pydantic import BaseModel, Field


class ItemCreate(BaseModel):
    """Payload accepted when creating an item."""

    name: str = Field(min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=500)


class Item(BaseModel):
    """An item as stored and returned by the API."""

    id: int
    name: str
    description: str | None = None
