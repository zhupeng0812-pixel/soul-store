import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

UserTypeLiteral = Literal["superadmin", "admin", "normal"]
UserResourceTypeLiteral = Literal["soul", "shell", "openclaw", "template", "skill"]
UserResourceGroupTypeLiteral = Literal[
    "souls",
    "shells",
    "openclaw_instances",
    "templates",
    "skills",
]


class UserCreate(BaseModel):
    username: str
    display_name: str = ""
    email: str | None = None
    phone: str | None = None
    password: str
    type: UserTypeLiteral = "normal"
    org_id: uuid.UUID | None = None
    department_ids: list[uuid.UUID] = []
    role_ids: list[uuid.UUID] = []


class UserUpdate(BaseModel):
    display_name: str | None = None
    email: str | None = None
    phone: str | None = None
    type: UserTypeLiteral | None = None
    status: str | None = None
    org_id: uuid.UUID | None = None
    department_ids: list[uuid.UUID] | None = None
    role_ids: list[uuid.UUID] | None = None


class UserSelfUpdate(BaseModel):
    display_name: str | None = None
    avatar: str | None = None


class UserPasswordChange(BaseModel):
    old_password: str | None = None
    new_password: str


class UserPasswordUpdate(BaseModel):
    password: str


class UserRolesUpdate(BaseModel):
    role_ids: list[uuid.UUID]


class UserResponse(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    email: str | None
    phone: str | None
    avatar: str | None
    type: UserTypeLiteral
    status: str
    org_id: uuid.UUID | None
    department_ids: list
    role_ids: list
    has_password: bool
    last_login_at: datetime | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserListResponse(BaseModel):
    id: uuid.UUID
    username: str
    display_name: str
    type: UserTypeLiteral
    status: str
    org_id: uuid.UUID | None
    department_ids: list = []
    role_ids: list = []
    created_at: datetime

    model_config = {"from_attributes": True}


class PaginatedUserListResponse(BaseModel):
    total: int
    items: list[UserListResponse]


class UserResourceSummary(BaseModel):
    id: uuid.UUID
    resource_type: UserResourceTypeLiteral
    name: str
    subtitle: str | None = None
    status: str | None = None
    created_at: datetime
    updated_at: datetime | None = None
    extra: dict[str, Any] = Field(default_factory=dict)


class UserResourceGroupResponse(BaseModel):
    group_type: UserResourceGroupTypeLiteral
    label: str
    count: int
    items: list[UserResourceSummary] = Field(default_factory=list)


class UserResourceOverviewResponse(BaseModel):
    user: UserResponse
    groups: list[UserResourceGroupResponse] = Field(default_factory=list)
