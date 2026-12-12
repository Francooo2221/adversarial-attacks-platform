import os
from motor.motor_asyncio import AsyncIOMotorClient

client: AsyncIOMotorClient = None
db_name: str = None


async def connect_db():
    global client, db_name
    client = AsyncIOMotorClient(os.getenv("MONGO_URL", "mongodb://localhost:27017"))
    db_name = os.getenv("MONGO_DB", "mydb")


async def close_db():
    global client
    if client:
        client.close()


def get_collection(name: str):
    return client[db_name][name]
