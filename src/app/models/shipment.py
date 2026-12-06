"""Schemas for shipments, drivers, tracking events, and delivery proofs."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ShipmentStatus(StrEnum):
    ORDERED = "ordered"
    PROCESSING = "processing"
    READY_FOR_SHIPMENT = "ready_for_shipment"
    IN_TRANSIT = "in_transit"
    OUT_FOR_DELIVERY = "out_for_delivery"
    DELIVERED = "delivered"
    DELAYED = "delayed"
    FAILED = "failed"


class DriverCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    capacity: int = Field(default=10, ge=1, le=100)


class Driver(BaseModel):
    id: int
    name: str
    email: str
    capacity: int
    is_active: bool


class ShipmentCreate(BaseModel):
    customer_name: str = Field(min_length=1, max_length=100)
    customer_email: str = Field(
        min_length=3, max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$"
    )
    address_line1: str = Field(min_length=1, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str = Field(min_length=1, max_length=100)
    region: str = Field(min_length=1, max_length=100)
    postal_code: str = Field(min_length=1, max_length=20)
    country: str = Field(min_length=2, max_length=100)
    contents: str = Field(min_length=1, max_length=500)
    weight_kg: float | None = Field(default=None, gt=0, le=1000)
    estimated_delivery_at: datetime


class Shipment(BaseModel):
    tracking_number: str
    customer_name: str
    customer_email: str
    address_line1: str
    address_line2: str | None
    city: str
    region: str
    postal_code: str
    country: str
    contents: str
    weight_kg: float | None
    status: ShipmentStatus
    current_location: str | None
    estimated_delivery_at: datetime
    actual_delivered_at: datetime | None
    driver: Driver | None
    created_at: datetime
    updated_at: datetime


class TrackingEventCreate(BaseModel):
    status: ShipmentStatus
    location: str | None = Field(default=None, max_length=200)
    notes: str | None = Field(default=None, max_length=1000)


class TrackingEvent(BaseModel):
    id: int
    status: ShipmentStatus
    location: str | None
    notes: str | None
    created_at: datetime


class ShipmentTracking(BaseModel):
    shipment: Shipment
    events: list[TrackingEvent]


class DriverAssignment(BaseModel):
    driver_id: int | None = None


class DeliveryConfirmation(BaseModel):
    id: int
    tracking_number: str
    delivered_at: datetime
    photo_url: str
    notes: str | None


class ShipmentAlert(BaseModel):
    id: int
    tracking_number: str
    alert_type: str
    message: str
    created_at: datetime
    resolved_at: datetime | None
