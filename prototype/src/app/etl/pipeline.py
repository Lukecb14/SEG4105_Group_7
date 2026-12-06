"""ETL pipeline: Extract, Transform, Load shipment data into the shipping system.

Works on top of the existing ShipmentService from the shipping API.
Accepts batches of shipment records in JSON or CSV, validates them
against the ShipmentCreate schema, and loads each one through the
service layer so all business rules (trimming, tracking-number
generation, initial tracking event) are applied.
"""

import csv
import io
import json
from datetime import datetime, timezone

from pydantic import BaseModel

from ..models import ShipmentCreate
from ..services import ShipmentService


class ETLRecord(BaseModel):
    """A single shipment record from an external data source."""
    customer_name: str
    customer_email: str
    address_line1: str
    address_line2: str | None = None
    city: str
    region: str
    postal_code: str
    country: str = "Canada"
    contents: str
    weight_kg: float | None = None
    estimated_delivery_at: str | None = None


class ETLResult(BaseModel):
    total_records: int
    loaded: int
    errors: int
    error_details: list[str] = []


class ETLPipeline:
    def __init__(self, service: ShipmentService) -> None:
        self._service = service

    # --- Extract ---

    def extract_from_json(self, raw: str) -> list[dict]:
        data = json.loads(raw)
        if isinstance(data, dict):
            data = [data]
        return data

    def extract_from_csv(self, raw: str) -> list[dict]:
        reader = csv.DictReader(io.StringIO(raw))
        return [row for row in reader]

    # --- Transform ---

    def transform(self, raw_records: list[dict]) -> tuple[list[ShipmentCreate], list[str]]:
        valid: list[ShipmentCreate] = []
        errors: list[str] = []

        for i, record in enumerate(raw_records):
            try:
                cleaned = self._clean_record(record)
                etl_rec = ETLRecord(**cleaned)
                shipment = self._to_shipment_create(etl_rec)
                valid.append(shipment)
            except Exception as exc:
                errors.append(f"Record {i + 1}: {exc}")

        return valid, errors

    def _clean_record(self, record: dict) -> dict:
        cleaned = {}
        for key, value in record.items():
            k = key.strip().lower().replace(" ", "_")
            cleaned[k] = value.strip() if isinstance(value, str) else value

        if "weight_kg" in cleaned and cleaned["weight_kg"] is not None:
            cleaned["weight_kg"] = float(cleaned["weight_kg"])

        return cleaned

    def _to_shipment_create(self, rec: ETLRecord) -> ShipmentCreate:
        if rec.estimated_delivery_at:
            eta = datetime.fromisoformat(rec.estimated_delivery_at)
        else:
            eta = datetime.now(timezone.utc)

        return ShipmentCreate(
            customer_name=rec.customer_name,
            customer_email=rec.customer_email,
            address_line1=rec.address_line1,
            address_line2=rec.address_line2,
            city=rec.city,
            region=rec.region,
            postal_code=rec.postal_code,
            country=rec.country,
            contents=rec.contents,
            weight_kg=rec.weight_kg,
            estimated_delivery_at=eta,
        )

    # --- Load ---

    def load(self, shipments: list[ShipmentCreate]) -> tuple[int, list[str]]:
        loaded = 0
        errors: list[str] = []
        for i, shipment in enumerate(shipments):
            try:
                self._service.create_shipment(shipment)
                loaded += 1
            except Exception as exc:
                errors.append(f"Load record {i + 1}: {exc}")
        return loaded, errors

    # --- Run full pipeline ---

    def run(self, raw: str, format: str = "json") -> ETLResult:
        if format == "csv":
            raw_records = self.extract_from_csv(raw)
        else:
            raw_records = self.extract_from_json(raw)

        valid_shipments, transform_errors = self.transform(raw_records)
        loaded_count, load_errors = self.load(valid_shipments)

        all_errors = transform_errors + load_errors
        return ETLResult(
            total_records=len(raw_records),
            loaded=loaded_count,
            errors=len(all_errors),
            error_details=all_errors,
        )
