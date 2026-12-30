from typing import Literal
from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    name: str = Field(min_length=2)
    email: EmailStr
    password: str = Field(min_length=8, max_length=64)
    # admin is deliberately not allowed here (see create_admin.py)
    role: Literal["candidate", "recruiter"] = "candidate"


class JobCreate(BaseModel):
    title: str = Field(min_length=2)
    description: str
    skills: list[str] = Field(min_length=1)
    requirements: str = ""
    location: str = ""


class JobUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=2)
    description: str | None = None
    skills: list[str] | None = Field(default=None, min_length=1)
    requirements: str | None = None
    location: str | None = None
    status: Literal["open", "closed"] | None = None
