from contextlib import asynccontextmanager
from fastapi import FastAPI
from app.api import cultivar, planting, auth
from app.core.database import engine
from app.middleware import RequestIdMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    yield
    await engine.dispose()

app = FastAPI(title="Насіннєва лабораторія", lifespan=lifespan)

app.add_middleware(RequestIdMiddleware)
app.include_router(cultivar.router, prefix="/api/v1")
app.include_router(planting.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")

@app.get("/health")
async def health_check():
    return {"status": "ok"}