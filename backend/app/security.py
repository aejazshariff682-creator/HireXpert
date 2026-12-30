import os
import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt
from bson import ObjectId
from fastapi import Depends, HTTPException
from fastapi.security import OAuth2PasswordBearer

from .database import db

SECRET_KEY = os.environ["SECRET_KEY"]
oauth2 = OAuth2PasswordBearer(tokenUrl="auth/login")


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode()[:72], hashed.encode())


def create_token(user_id: str) -> str:
    payload = {
        "sub": user_id,
        "jti": str(uuid.uuid4()),
        "exp": datetime.now(timezone.utc) + timedelta(hours=2),
    }
    return jwt.encode(payload, SECRET_KEY, algorithm="HS256")


def token_data(token: str = Depends(oauth2)) -> dict:
    try:
        data = jwt.decode(token, SECRET_KEY, algorithms=["HS256"])
    except jwt.PyJWTError:
        raise HTTPException(401, "Invalid or expired token")
    if db.revoked_tokens.find_one({"jti": data["jti"]}):
        raise HTTPException(401, "Logged out. Please log in again")
    return data


def current_user(data: dict = Depends(token_data)) -> dict:
    user = db.users.find_one({"_id": ObjectId(data["sub"])})
    if not user:
        raise HTTPException(401, "User not found")
    return user


def require_roles(*roles: str):
    def check(user: dict = Depends(current_user)) -> dict:
        if user["role"] not in roles:
            raise HTTPException(403, "You do not have permission")
        return user
    return check
