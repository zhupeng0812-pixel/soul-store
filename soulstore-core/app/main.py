from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.router import api
from app.config import settings
from app.db.database import engine
from app.models.base import Base


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()


app = FastAPI(
    title=settings.app_name,
    debug=settings.debug,
    lifespan=lifespan,
)
app.include_router(api)


@app.get("/health")
async def health():
    return {"status": "ok"}
