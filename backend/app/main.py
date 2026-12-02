"""FastAPI foundation; legacy Flask routes remain available during migration."""

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from pydantic import BaseModel
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.responses import JSONResponse

from backend.app.analytics import router as analytics_router
from backend.app.deps import get_engine
from backend.app.forecast import router as forecast_router
from backend.app.operations import router as operations_router
from backend.app.settings import get_settings


class HealthResponse(BaseModel):
    service: Literal["inventory-api"] = "inventory-api"
    status: Literal["ok"] = "ok"
    database: Literal["not_checked"] = "not_checked"


app = FastAPI(title="InventoryMS API", version="0.1.0")
app.include_router(operations_router)
app.include_router(analytics_router)
app.include_router(forecast_router)


@app.exception_handler(HTTPException)
def http_error(_request: Request, exc: HTTPException) -> JSONResponse:
    return JSONResponse(
        content={"success": False, "error": exc.detail}, status_code=exc.status_code
    )


@app.exception_handler(RequestValidationError)
def validation_error(_request: Request, _exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        content={"success": False, "error": "Validation failed"}, status_code=422
    )


@app.exception_handler(SQLAlchemyError)
def database_error(_request: Request, _exc: SQLAlchemyError) -> JSONResponse:
    return JSONResponse(
        content={"success": False, "error": "Database operation failed"}, status_code=500
    )


@app.get("/api/v1/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    """Report process availability; database readiness is not claimed."""
    get_settings()
    return HealthResponse()


@app.get("/api/v1/ready", tags=["system"])
def readiness(engine: Annotated[Engine, Depends(get_engine)]) -> dict[str, str]:
    """Report database readiness without disclosing a connection string."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except (HTTPException, SQLAlchemyError) as exc:
        raise HTTPException(503, "Database unavailable") from exc
    return {"service": "inventory-api", "status": "ready", "database": "connected"}
