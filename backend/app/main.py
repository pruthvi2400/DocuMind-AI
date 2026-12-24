from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from starlette.middleware.trustedhost import TrustedHostMiddleware

from app.routes.documents import router as documents_router
from app.routes.health import router as health_router
from app.routes.workspace import router as workspace_router
from app.services.models import local_model


@asynccontextmanager
async def lifespan(app: FastAPI):
    try:
        yield
    finally:
        local_model.close()


app = FastAPI(
    title="DocuMind AI",
    description="Intelligent Document Assistant powered by RAG",
    version="1.0.0",
    lifespan=lifespan,
)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost", "test", "testserver"])


@app.get("/")
def root():
    return {"message": "Welcome to DocuMind AI"}


app.include_router(health_router)
app.include_router(documents_router)
app.include_router(workspace_router)
dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
if dist.is_dir():
    app.mount("/app", StaticFiles(directory=dist, html=True), name="workspace")
