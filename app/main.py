from contextlib import asynccontextmanager
from fastapi import FastAPI

from app.api import cultivar, planting, auth
from app.core.config import settings


@asynccontextmanager
async def lifespan(app: FastAPI):
    print("Старт застосунку")
    yield
    print("Зупинка застосунку")


app = FastAPI(title=settings.app_name, lifespan=lifespan)

app.include_router(cultivar.router, prefix="/api/v1")
app.include_router(planting.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")


@app.get("/health")
async def health_check():
    return {"status": "ok"}