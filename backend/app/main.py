from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.app.config import get_settings
from backend.app.database import Base, SessionLocal, engine
from backend.app.routers import cart as cart_router
from backend.app.routers import eval as eval_router
from backend.app.routers import orders as orders_router
from backend.app.routers import profile as profile_router
from backend.app.routers import restaurants as restaurants_router
from backend.app.services.seed_service import seed_database


@asynccontextmanager
async def lifespan(_: FastAPI):
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.status_code,
                    "message": exc.detail,
                }
            },
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(_: Request, exc: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": status.HTTP_422_UNPROCESSABLE_CONTENT,
                    "message": "Validation error",
                    "details": jsonable_encoder(exc.errors()),
                }
            },
        )

    @app.get("/health", tags=["health"])
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(eval_router.router)
    app.include_router(restaurants_router.router)
    app.include_router(profile_router.router)
    app.include_router(cart_router.router)
    app.include_router(orders_router.router)

    return app


app = create_app()
