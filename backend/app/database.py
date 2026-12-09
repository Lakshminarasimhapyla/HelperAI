from motor.motor_asyncio import AsyncIOMotorClient

from .config import get_settings


class MongoDatabase:
    client: AsyncIOMotorClient | None = None


mongo = MongoDatabase()


async def connect_database() -> None:
    settings = get_settings()
    mongo.client = AsyncIOMotorClient(
        settings.mongodb_uri,
        serverSelectionTimeoutMS=settings.mongodb_server_selection_timeout_ms,
        connectTimeoutMS=settings.mongodb_connect_timeout_ms,
        socketTimeoutMS=settings.mongodb_socket_timeout_ms,
    )
    await mongo.client.admin.command("ping")


async def close_database() -> None:
    if mongo.client:
        mongo.client.close()
        mongo.client = None


def get_database():
    if mongo.client is None:
        raise RuntimeError("MongoDB is not connected")
    return mongo.client[get_settings().mongodb_database]
