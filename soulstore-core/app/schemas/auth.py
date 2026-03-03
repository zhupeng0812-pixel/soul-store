import uuid
from pydantic import BaseModel

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"

class RefreshRequest(BaseModel):
    refresh_token: str

class UserInfo(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    email: str | None = None
    phone: str | None = None
    avatar: str | None = None
    type: str
    org_id: uuid.UUID | None = None
    department_ids: list = []
    role_ids: list = []

    model_config = {"from_attributes": True}
