from __future__ import annotations

from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException

from .cutout_client import CutoutClient, InfraiError
from .order_workflow import CheckoutRequest, CheckoutResult, OrderWorkflow


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    client = CutoutClient()
    app.state.workflow = OrderWorkflow(client)
    yield
    await client.close()


app = FastAPI(title="Storefront cutout orders", lifespan=lifespan)


@app.post("/orders", response_model=CheckoutResult, status_code=201)
async def checkout(request: CheckoutRequest) -> CheckoutResult:
    try:
        return await app.state.workflow.checkout(request)
    except InfraiError as exc:
        client_status = exc.status_code if 400 <= exc.status_code < 500 else 502
        raise HTTPException(
            status_code=client_status,
            detail={"code": exc.code, "message": str(exc.detail.get("message", exc))},
        ) from exc
