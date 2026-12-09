from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Response, status

from ..auth import (
    clear_auth_cookie,
    create_access_token,
    get_current_user,
    hash_password,
    normalize_email,
    set_auth_cookie,
    verify_password,
)
from ..database import get_database
from ..config import get_settings
from ..models import UserCreate, UserLogin
from ..rate_limit import rate_limit_by_ip

router = APIRouter(prefix="/api/auth", tags=["authentication"])
settings = get_settings()


@router.post(
    "/register",
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_by_ip(
        "register",
        settings.register_rate_limit,
        settings.register_rate_window_seconds,
    ))],
)
async def register(payload: UserCreate, response: Response):
    database = get_database()
    email = normalize_email(payload.email)
    if await database.users.find_one({"email": email}):
        raise HTTPException(status_code=409, detail="An account already exists for this email")

    user_id = str(uuid4())
    user = {
        "_id": user_id,
        "email": email,
        "passwordHash": hash_password(payload.password),
        "createdAt": datetime.now(timezone.utc),
    }
    await database.users.insert_one(user)
    set_auth_cookie(response, create_access_token(user_id))
    return {"id": user_id, "email": email}


@router.post(
    "/login",
    dependencies=[Depends(rate_limit_by_ip(
        "login",
        settings.login_rate_limit,
        settings.login_rate_window_seconds,
    ))],
)
async def login(payload: UserLogin, response: Response):
    database = get_database()
    email = normalize_email(payload.email)
    user = await database.users.find_one({"email": email})
    if not user or not verify_password(payload.password, user["passwordHash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
        )

    set_auth_cookie(response, create_access_token(str(user["_id"])))
    return {"id": str(user["_id"]), "email": email}


@router.post("/logout")
async def logout(response: Response):
    clear_auth_cookie(response)
    return {"loggedOut": True}


@router.get("/me")
async def me(user: dict = Depends(get_current_user)):
    return {"id": str(user["_id"]), "email": user["email"]}
