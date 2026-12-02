"""FastAPI foundation; legacy Flask routes remain available during migration."""
from typing import Literal

from fastapi import FastAPI
from pydantic import BaseModel

from backend.app.settings import get_settings


class HealthResponse(BaseModel):
    service: Literal["inventory-api"] = "inventory-api"
    status: Literal["ok"] = "ok"
    database: Literal["not_checked"] = "not_checked"


app = FastAPI(title="InventoryMS API", version="0.1.0")


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Report process availability; database readiness is not claimed."""
    get_settings()
    return HealthResponse()
