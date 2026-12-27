from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Request, status
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select

from backend.app.config import get_settings
from backend.app.database import Base, SessionLocal, engine, run_auth_migrations
from backend.app.mcp_server import current_mcp_user_id, mcp
from backend.app.models.user import User
from backend.app.routers import auth as auth_router
from backend.app.routers import cart as cart_router
from backend.app.routers import chat as chat_router
from backend.app.routers import eval as eval_router
from backend.app.routers import orders as orders_router
from backend.app.routers import profile as profile_router
from backend.app.routers import restaurants as restaurants_router
from backend.app.security.tokens import hash_token
from backend.app.services.seed_service import seed_database


class MCPBearerAuthMiddleware:
    """ASGI middleware that authenticates every /mcp request via Bearer token."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        headers = {k.decode("latin1").lower(): v.decode("latin1") for k, v in scope.get("headers", [])}
        auth_header = headers.get("authorization", "")
        if not auth_header.lower().startswith("bearer "):
            resp = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"error": {"code": 401, "message": "Missing or invalid Bearer token"}},
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        raw_token = auth_header[7:].strip()
        if not raw_token:
            resp = JSONResponse(
                status_code=status.HTTP_401_UNAUTHORIZED,
                content={"error": {"code": 401, "message": "Empty Bearer token"}},
                headers={"WWW-Authenticate": "Bearer"},
            )
            await resp(scope, receive, send)
            return

        token_digest = hash_token(raw_token)
        with SessionLocal() as db:
            user = db.scalar(select(User).where(User.token_hash == token_digest))
            if user is None:
                resp = JSONResponse(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    content={"error": {"code": 401, "message": "Invalid or expired Bearer token"}},
                    headers={"WWW-Authenticate": "Bearer"},
                )
                await resp(scope, receive, send)
                return
            user_id = user.id

        ctx_token = current_mcp_user_id.set(user_id)
        try:
            await self.app(scope, receive, send)
        finally:
            current_mcp_user_id.reset(ctx_token)


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    if settings.AUTO_MIGRATE_ON_STARTUP:
        Base.metadata.create_all(bind=engine)
        run_auth_migrations(engine)
        db = SessionLocal()
        try:
            seed_database(db)
        finally:
            db.close()
    async with mcp.session_manager.run():
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        lifespan=lifespan,
    )
    cors_origins = [o.strip() for o in settings.CORS_ORIGINS.split(",") if o.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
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
    app.include_router(auth_router.router)
    app.include_router(restaurants_router.router)
    app.include_router(profile_router.router)
    app.include_router(cart_router.router)
    app.include_router(orders_router.router)
    app.include_router(chat_router.router)

    mcp.settings.streamable_http_path = "/"
    mcp._session_manager = None
    app.mount("/mcp", MCPBearerAuthMiddleware(mcp.streamable_http_app()))

    return app


app = create_app()
