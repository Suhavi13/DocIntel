"""Shapes of the data going in and out of the API.

Pydantic validates incoming JSON for us (e.g. rejects a malformed email) and
controls exactly which fields go out (e.g. never the password hash).
"""
import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # lets us return a User model directly

    id: uuid.UUID
    email: EmailStr
    created_at: datetime


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
