"""LogMonitor API entrypoint.

Wires the HTTP layer together: creates tables on startup, mounts the domain
routers, and maps service-layer domain errors to HTTP status codes so route
handlers can stay free of HTTP concerns.
"""

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

import app.model  # noqa: F401 -- import registers every table on Base.metadata
from app.core.config import settings
from app.core.redis import close_redis
from app.db.connectdb import async_session, engine
from app.model.base import Base
from app.routes import alerts, anomalies, api_keys, ingest, logs, search, tenants
from app.services.exceptions import AuthError, ConflictError, NotFoundError
from app.workers.scheduler import start_scheduler, stop_scheduler


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Dev convenience: create tables from the models on startup. In production
    # this is replaced by Alembic migrations, but it lets the app run standalone.
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    start_scheduler()  # periodic anomaly scan (no-op unless AI is configured)
    yield
    stop_scheduler()
    await close_redis()
    await engine.dispose()


app = FastAPI(title="LogMonitor", lifespan=lifespan)

# Allow the React frontend (dev server + configured origins) to call the API.
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- Domain error -> HTTP status mapping -------------------------------------
@app.exception_handler(NotFoundError)
async def _not_found(request: Request, exc: NotFoundError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_404_NOT_FOUND, content={"detail": str(exc)})


@app.exception_handler(ConflictError)
async def _conflict(request: Request, exc: ConflictError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_409_CONFLICT, content={"detail": str(exc)})


@app.exception_handler(AuthError)
async def _auth(request: Request, exc: AuthError) -> JSONResponse:
    return JSONResponse(status_code=status.HTTP_401_UNAUTHORIZED, content={"detail": str(exc)})


# --- Routers -----------------------------------------------------------------
app.include_router(tenants.router)
app.include_router(api_keys.router)
app.include_router(ingest.router)
app.include_router(logs.router)
app.include_router(search.router)
app.include_router(anomalies.router)
app.include_router(alerts.router)


@app.get("/health", tags=["meta"])
def health_check():
    return {"status": "ok"}


@app.get("/check-db", tags=["meta"])
async def check_db():
    """Check that the database connection is alive."""
    try:
        async with async_session() as session:
            result = await session.execute(text("SELECT 1"))
            result.scalar_one()
        return {"status": "ok"}
    except Exception as e:  # noqa: BLE001 - report any connectivity error to the caller
        return {"status": "error", "detail": str(e)}