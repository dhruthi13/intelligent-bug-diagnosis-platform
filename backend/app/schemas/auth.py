from typing import Any, Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field


class RegisterRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    username: Optional[str] = Field(default=None, min_length=3, max_length=80)
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8, max_length=128)
    confirm_password: Optional[str] = Field(default=None, min_length=8, max_length=128)
    role: Literal["user", "admin"] = "user"


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=255)
    password: str = Field(..., min_length=1, max_length=128)
    remember_me: bool = False


class ForgotPasswordRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)


class ResetPasswordRequest(BaseModel):
    token: str = Field(..., min_length=16, max_length=255)
    new_password: str = Field(..., min_length=8, max_length=128)


class ChangePasswordRequest(BaseModel):
    current_password: str = Field(..., min_length=1, max_length=128)
    new_password: str = Field(..., min_length=8, max_length=128)


class PreferencesUpdateRequest(BaseModel):
    full_name: Optional[str] = Field(default=None, max_length=120)
    preferences: Optional[Dict[str, Any]] = None


class UserResponse(BaseModel):
    id: int
    username: str
    full_name: Optional[str] = None
    email: str
    role: str
    is_active: bool
    preferences: Dict[str, Any] = Field(default_factory=dict)
    created_at: str

    model_config = ConfigDict(from_attributes=True)
