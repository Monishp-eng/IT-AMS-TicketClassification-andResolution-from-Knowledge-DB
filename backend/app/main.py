"""FastAPI app factory: CORS, startup (tables → seed → index), module routers.

Run from backend/:  uvicorn app.main:app --reload --port 8000
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core import config
from app.core.db import Base, SessionLocal, engine
from app.core.exceptions import register_exception_handlers
from app.modules.admin.router import router as admin_router
from app.modules.analyst.router import router as analyst_router
from app.modules.auth.router import router as auth_router
from app.modules.evaluation.router import router as evaluation_router
from app.modules.pipeline import service as pipeline_service
from app.modules.tickets.router import router as tickets_router
from app.seed import seed


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        seed(db)
        count = pipeline_service.rebuild_index(db)
    print(f"[startup] retrieval index built over {count} articles")
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="Ticket Resolution Assistant", version="0.1.0", lifespan=lifespan)

    origins = [o.strip() for o in config.FRONTEND_ORIGIN.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins if origins else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["Authorization", "Content-Type"],
    )
    register_exception_handlers(app)

    @app.get("/api/health", tags=["health"])
    def health():
        return {"status": "ok"}

    app.include_router(auth_router, prefix="/api/auth")
    app.include_router(tickets_router, prefix="/api/tickets")
    app.include_router(analyst_router, prefix="/api/analyst")
    app.include_router(admin_router, prefix="/api/admin")
    app.include_router(evaluation_router, prefix="/api/evaluate")
    return app


app = create_app()
