from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pymongo import DESCENDING

from ..database import get_database
from ..models import ChatCreate, ChatUpdate
from ..auth import get_current_user

router = APIRouter(prefix="/api/chats", tags=["chats"])


def serialize_chat(document: dict) -> dict:
    document["id"] = str(document["_id"])
    document.pop("_id", None)
    return document


@router.get("")
async def list_chats(user: dict = Depends(get_current_user)):
    database = get_database()
    cursor = database.chats.find({"userId": str(user["_id"])}).sort("updatedAt", DESCENDING)
    return [serialize_chat(chat) async for chat in cursor]


@router.post("")
async def create_chat(payload: ChatCreate, user: dict = Depends(get_current_user)):
    database = get_database()
    chat_id = str(uuid4())
    document = {
        "_id": chat_id,
        "userId": str(user["_id"]),
        "title": payload.title,
        "messages": [],
        "updatedAt": datetime.now(timezone.utc),
    }
    await database.chats.insert_one(document)
    return serialize_chat(document)


@router.get("/{chat_id}")
async def get_chat(chat_id: str, user: dict = Depends(get_current_user)):
    database = get_database()
    document = await database.chats.find_one({"_id": chat_id, "userId": str(user["_id"])})
    if not document:
        raise HTTPException(status_code=404, detail="Chat not found")
    return serialize_chat(document)


@router.put("/{chat_id}")
async def update_chat(
    chat_id: str,
    payload: ChatUpdate,
    user: dict = Depends(get_current_user),
):
    database = get_database()
    changes = {
        key: value
        for key, value in payload.model_dump(exclude_none=True).items()
    }
    changes["updatedAt"] = datetime.now(timezone.utc)
    result = await database.chats.update_one(
        {"_id": chat_id, "userId": str(user["_id"])},
        {"$set": changes},
    )
    if result.matched_count == 0:
        raise HTTPException(status_code=404, detail="Chat not found")
    document = await database.chats.find_one({"_id": chat_id, "userId": str(user["_id"])})
    return serialize_chat(document)


@router.delete("/{chat_id}")
async def delete_chat(chat_id: str, user: dict = Depends(get_current_user)):
    database = get_database()
    result = await database.chats.delete_one(
        {"_id": chat_id, "userId": str(user["_id"])}
    )
    if result.deleted_count == 0:
        raise HTTPException(status_code=404, detail="Chat not found")
    return {"deleted": True}
