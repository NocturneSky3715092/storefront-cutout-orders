from __future__ import annotations

import asyncio
import base64
import os
from dataclasses import dataclass
from email.utils import parsedate_to_datetime
from typing import Any
from datetime import datetime, timezone

import httpx


@dataclass(frozen=True)
class InfraiError(Exception):
    code: str
    detail: dict[str, Any]
    status_code: int

    def __str__(self) -> str:
        return f"{self.code} (HTTP {self.status_code})"


class CutoutClient:
    def __init__(
        self,
        api_key: str | None = None,
        *,
        transport: httpx.AsyncBaseTransport | None = None,
        max_attempts: int = 4,
    ) -> None:
        self.api_key = api_key or os.environ["INFRAI_API_KEY"]
        self.max_attempts = max_attempts
        self._http = httpx.AsyncClient(
            base_url="https://api.infrai.cc",
            headers={"Authorization": f"Bearer {self.api_key}"},
            timeout=30.0,
            transport=transport,
        )

    async def close(self) -> None:
        await self._http.aclose()

    async def remove_background(
        self, image: bytes, *, filename: str, order_id: str, format: str = "png"
    ) -> dict[str, Any]:
        for attempt in range(self.max_attempts):
            response = await self._http.request(
                method="POST",
                url="/v1/image/background_remove",
                json={
                    "image": {"base64": base64.b64encode(image).decode("ascii")},
                    "format": format,
                    "idempotency_key": order_id,
                },
            )

            # Decode first: ordinary business rejections also carry the envelope.
            try:
                envelope = response.json()
            except ValueError:
                response.raise_for_status()
                raise RuntimeError("Infrai returned a non-JSON response")

            if response.status_code == 429 and attempt + 1 < self.max_attempts:
                await asyncio.sleep(self._retry_delay(response, attempt))
                continue
            if response.status_code >= 500:
                response.raise_for_status()
            if not envelope.get("ok"):
                error = envelope.get("error") or {}
                raise InfraiError(
                    code=str(error["code"]),
                    detail=error,
                    status_code=response.status_code,
                )
            return dict(envelope.get("data") or {})

        raise RuntimeError("Retry attempts exhausted")

    @staticmethod
    def _retry_delay(response: httpx.Response, attempt: int) -> float:
        value = response.headers.get("Retry-After")
        if value:
            try:
                return max(0.0, float(value))
            except ValueError:
                retry_at = parsedate_to_datetime(value)
                now = datetime.now(timezone.utc)
                return max(0.0, (retry_at - now).total_seconds())
        return float(2**attempt)
