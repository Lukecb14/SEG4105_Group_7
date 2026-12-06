"""Shipping workflows and business rules."""

import sqlite3
from uuid import uuid4

from ..models import (
    DeliveryConfirmation,
    Driver,
    DriverCreate,
    Shipment,
    ShipmentAlert,
    ShipmentCreate,
    ShipmentStatus,
    ShipmentTracking,
    TrackingEventCreate,
)
from ..repositories import ShipmentRepository

MAX_PROOF_SIZE = 10 * 1024 * 1024
ALLOWED_PHOTO_TYPES = {"image/jpeg", "image/png", "image/webp", "image/gif"}


class ShipmentNotFoundError(LookupError):
    """Raised when a shipment or driver does not exist."""


class InvalidShipmentOperationError(ValueError):
    """Raised when an operation is not valid for the shipment's current state."""


class NoAvailableDriverError(ValueError):
    """Raised when no active driver has available capacity."""


class DuplicateDriverError(ValueError):
    """Raised when a driver email is already registered."""


class InvalidPhotoError(ValueError):
    """Raised when a delivery proof is not an acceptable image."""


class ShipmentService:
    def __init__(self, repository: ShipmentRepository) -> None:
        self._repository = repository

    def create_driver(self, data: DriverCreate) -> Driver:
        name = data.name.strip()
        email = data.email.strip().lower()
        if not name or "@" not in email:
            raise ValueError("Driver name and a valid email address are required.")
        try:
            return self._repository.create_driver(name, email, data.capacity)
        except sqlite3.IntegrityError as exc:
            raise DuplicateDriverError(
                f"A driver with email '{email}' already exists."
            ) from exc

    def list_drivers(self) -> list[Driver]:
        return self._repository.list_drivers()

    def create_shipment(self, data: ShipmentCreate) -> Shipment:
        values = data.model_dump(mode="json")
        for field in (
            "customer_name",
            "address_line1",
            "city",
            "region",
            "postal_code",
            "country",
            "contents",
        ):
            values[field] = values[field].strip()
            if not values[field]:
                raise ValueError(
                    f"{field.replace('_', ' ').capitalize()} must not be blank."
                )
        values["customer_email"] = values["customer_email"].strip().lower()
        if "@" not in values["customer_email"]:
            raise ValueError("A valid customer email address is required.")
        if values["address_line2"]:
            values["address_line2"] = values["address_line2"].strip() or None
        tracking_number = f"TRK-{uuid4().hex[:12].upper()}"
        return self._repository.create_shipment(tracking_number, values)

    def list_shipments(self) -> list[Shipment]:
        return self._repository.list_shipments()

    def get_tracking(self, tracking_number: str) -> ShipmentTracking:
        shipment_id = self._require_shipment_id(tracking_number)
        shipment = self._repository.get_shipment(tracking_number)
        if shipment is None:
            raise ShipmentNotFoundError(tracking_number)
        return ShipmentTracking(
            shipment=shipment,
            events=self._repository.list_events(shipment_id),
        )

    def add_tracking_event(
        self, tracking_number: str, data: TrackingEventCreate
    ) -> ShipmentTracking:
        shipment_id = self._require_shipment_id(tracking_number)
        current = self._repository.get_shipment(tracking_number)
        if current is None:
            raise ShipmentNotFoundError(tracking_number)
        if current.status in (ShipmentStatus.DELIVERED, ShipmentStatus.FAILED):
            raise InvalidShipmentOperationError(
                "A delivered or failed shipment cannot receive tracking updates."
            )
        if data.status == ShipmentStatus.DELIVERED:
            raise InvalidShipmentOperationError(
                "Use the delivery confirmation endpoint to mark a shipment delivered."
            )
        self._repository.add_tracking_event(
            shipment_id,
            data.status,
            data.location.strip() if data.location else None,
            data.notes.strip() if data.notes else None,
            data.status in (ShipmentStatus.DELAYED, ShipmentStatus.FAILED),
        )
        return self.get_tracking(tracking_number)

    def assign_driver(self, tracking_number: str) -> Shipment:
        shipment_id = self._require_shipment_id(tracking_number)
        current = self._repository.get_shipment(tracking_number)
        if current is None:
            raise ShipmentNotFoundError(tracking_number)
        if current.status in (ShipmentStatus.DELIVERED, ShipmentStatus.FAILED):
            raise InvalidShipmentOperationError(
                "A delivered or failed shipment cannot be assigned a driver."
            )
        shipment = self._repository.assign_driver(shipment_id, None)
        if shipment is None:
            raise NoAvailableDriverError("No active driver has available capacity.")
        return shipment

    def override_driver(self, tracking_number: str, driver_id: int) -> Shipment:
        shipment_id = self._require_shipment_id(tracking_number)
        current = self._repository.get_shipment(tracking_number)
        if current is None:
            raise ShipmentNotFoundError(tracking_number)
        if current.status in (ShipmentStatus.DELIVERED, ShipmentStatus.FAILED):
            raise InvalidShipmentOperationError(
                "A delivered or failed shipment cannot be assigned a driver."
            )
        shipment = self._repository.assign_driver(shipment_id, driver_id)
        if shipment is None:
            raise ShipmentNotFoundError("Shipment or active driver was not found.")
        return shipment

    def confirm_delivery(
        self,
        tracking_number: str,
        filename: str,
        content_type: str,
        photo_data: bytes,
        notes: str | None,
    ) -> DeliveryConfirmation:
        shipment_id = self._require_shipment_id(tracking_number)
        shipment = self._repository.get_shipment(tracking_number)
        if shipment is None:
            raise ShipmentNotFoundError(tracking_number)
        if shipment.status in (ShipmentStatus.DELIVERED, ShipmentStatus.FAILED):
            raise InvalidShipmentOperationError(
                "This shipment can no longer be confirmed as delivered."
            )
        if content_type.lower() not in ALLOWED_PHOTO_TYPES:
            raise InvalidPhotoError("Delivery proof must be JPEG, PNG, WebP, or GIF.")
        if not photo_data:
            raise InvalidPhotoError("Delivery proof image must not be empty.")
        if len(photo_data) > MAX_PROOF_SIZE:
            raise InvalidPhotoError("Delivery proof image exceeds the 10 MB limit.")
        try:
            self._repository.add_confirmation(
                shipment_id,
                filename,
                content_type,
                photo_data,
                notes.strip() if notes else None,
            )
        except sqlite3.IntegrityError as exc:
            raise InvalidShipmentOperationError(
                "A delivery confirmation already exists for this shipment."
            ) from exc
        confirmation = self._repository.get_confirmation(shipment_id)
        if confirmation is None:
            raise RuntimeError("The delivery confirmation was not persisted.")
        return confirmation

    def get_confirmation_photo(
        self, tracking_number: str
    ) -> tuple[bytes, str, str]:
        shipment_id = self._require_shipment_id(tracking_number)
        photo = self._repository.get_confirmation_photo(shipment_id)
        if photo is None:
            raise ShipmentNotFoundError("Delivery confirmation photo was not found.")
        return photo

    def list_alerts(self, unresolved_only: bool = True) -> list[ShipmentAlert]:
        return self._repository.list_alerts(unresolved_only)

    def _require_shipment_id(self, tracking_number: str) -> int:
        shipment_id = self._repository.get_shipment_id(tracking_number)
        if shipment_id is None:
            raise ShipmentNotFoundError(tracking_number)
        return shipment_id
