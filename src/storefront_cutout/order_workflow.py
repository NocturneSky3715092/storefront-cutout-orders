from __future__ import annotations

import base64
import binascii
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol
from uuid import uuid4

try:
    from pydantic import BaseModel, Field, field_validator
except ModuleNotFoundError:  # Support source-only runtime checks before installation.
    BaseModel = None


if BaseModel is not None:
    class CheckoutRequest(BaseModel):
        sku: str = Field(min_length=1, max_length=80)
        customer_email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
        filename: str = Field(min_length=1, max_length=200)
        image_base64: str = Field(min_length=1)
        output_format: str = Field(default="png", pattern=r"^(png|webp)$")

        @field_validator("image_base64")
        @classmethod
        def valid_base64(cls, value: str) -> str:
            try:
                base64.b64decode(value, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError("image_base64 must contain valid base64") from exc
            return value
else:
    @dataclass
    class CheckoutRequest:
        sku: str
        customer_email: str
        filename: str
        image_base64: str
        output_format: str = "png"

        def __post_init__(self) -> None:
            try:
                base64.b64decode(self.image_base64, validate=True)
            except (binascii.Error, ValueError) as exc:
                raise ValueError("image_base64 must contain valid base64") from exc


class OrderState(StrEnum):
    CHECKED_OUT = "checked_out"
    FULFILLED = "fulfilled"


if BaseModel is not None:
    class CustomerUpdate(BaseModel):
        channel: str
        recipient: str
        message: str


    class Receipt(BaseModel):
        order_id: str
        sku: str
        state: OrderState


    class CheckoutResult(BaseModel):
        receipt: Receipt
        processed_image: dict[str, Any]
        customer_update: CustomerUpdate
else:
    @dataclass
    class CustomerUpdate:
        channel: str
        recipient: str
        message: str


    @dataclass
    class Receipt:
        order_id: str
        sku: str
        state: OrderState


    @dataclass
    class CheckoutResult:
        receipt: Receipt
        processed_image: dict[str, Any]
        customer_update: CustomerUpdate


class BackgroundRemover(Protocol):
    async def remove_background(
        self, image: bytes, *, filename: str, order_id: str, format: str
    ) -> dict[str, Any]:
        raise RuntimeError("Protocol methods are supplied by the client")


@dataclass
class OrderWorkflow:
    remover: BackgroundRemover

    async def checkout(self, request: CheckoutRequest) -> CheckoutResult:
        order_id = f"ord_{uuid4().hex}"
        image = base64.b64decode(request.image_base64, validate=True)
        processed = await self.remover.remove_background(
            image,
            filename=request.filename,
            order_id=order_id,
            format=request.output_format,
        )

        receipt = Receipt(
            order_id=order_id,
            sku=request.sku,
            state=OrderState.FULFILLED,
        )
        update = CustomerUpdate(
            channel="email",
            recipient=request.customer_email,
            message=f"Listing image for {request.sku} is ready.",
        )
        return CheckoutResult(
            receipt=receipt,
            processed_image=processed,
            customer_update=update,
        )
