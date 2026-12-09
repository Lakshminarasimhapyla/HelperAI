
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .database import close_database, connect_database, get_database
from .routers.chat import router as chat_router
from .routers.chats import router as chats_router
from .routers.auth import router as auth_router

settings = get_settings()


@asynccontextmanager
async def lifespan(app: FastAPI):
    if not settings.jwt_secret_key:
        raise RuntimeError("JWT_SECRET_KEY is not configured")
    await connect_database()
    database = get_database()
    await database.users.create_index("email", unique=True)
    await database.chats.create_index("userId")
    await database.chats.create_index([("userId", 1), ("updatedAt", -1)])
    await database.rate_limits.create_index("expiresAt", expireAfterSeconds=0)
    try:
        yield
    finally:
        await close_database()


app = FastAPI(title="HelperAI API", version="2.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(_, error):
    import logging
    logging.getLogger("helperai").exception("Unhandled API exception")
    return JSONResponse(
        status_code=500,
        content={"detail": "An unexpected error occurred"},
    )


@app.get("/api/health")
async def health():
    database = get_database()
    await database.command("ping")
    return {"status": "ok", "database": "mongodb"}


app.include_router(chat_router)
app.include_router(chats_router)
app.include_router(auth_router)
