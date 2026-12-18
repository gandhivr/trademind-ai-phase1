import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, EmailStr


class UserProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    phone_number: Optional[str] = None
    risk_tolerance: str
    default_exchange: str
    avatar_url: Optional[str] = None
    bio: Optional[str] = None


class UserProfileUpdate(BaseModel):
    phone_number: Optional[str] = None
    risk_tolerance: Optional[str] = None  # CONSERVATIVE, MODERATE, AGGRESSIVE
    default_exchange: Optional[str] = None  # NSE, BSE
    avatar_url: Optional[str] = None
    bio: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: str
    is_active: bool
    is_verified: bool
    workspace_type: str
    created_at: datetime
    profile: Optional[UserProfileResponse] = None
