from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import OAuth2PasswordRequestForm
from pymongo.errors import DuplicateKeyError

from ..database import db
from ..schemas import UserCreate
from ..security import (create_token, current_user, hash_password,
                        require_roles, token_data, verify_password)

router = APIRouter(prefix="/auth", tags=["User Management"])


def public(user: dict) -> dict:
    return {"id": str(user["_id"]), "name": user["name"],
            "email": user["email"], "role": user["role"]}


@router.post("/register", status_code=201)
def register(body: UserCreate):
    user = {"name": body.name, "email": body.email.lower(),
            "password": hash_password(body.password), "role": body.role}
    try:
        db.users.insert_one(user)
    except DuplicateKeyError:
        raise HTTPException(409, "Email already registered")
    return public(user)


@router.post("/login")
def login(form: OAuth2PasswordRequestForm = Depends()):
    # Swagger calls the field "username"; enter the email there
    user = db.users.find_one({"email": form.username.lower()})
    if not user or not verify_password(form.password, user["password"]):
        raise HTTPException(401, "Wrong email or password")
    return {"access_token": create_token(str(user["_id"])), "token_type": "bearer"}


@router.post("/logout")
def logout(data: dict = Depends(token_data)):
    db.revoked_tokens.insert_one({"jti": data["jti"]})
    return {"message": "Logged out"}


@router.get("/me")
def me(user: dict = Depends(current_user)):
    return public(user)


@router.get("/users")
def list_users(_: dict = Depends(require_roles("admin"))):
    return [public(u) for u in db.users.find()]
