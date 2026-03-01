import uuid
from datetime import datetime
from pydantic import BaseModel, Field


class EcsSshConfig(BaseModel):
    host: str
    port: int = 22
    username: str
    auth_type: str = "password"  # password | key
    password: str | None = None
    private_key: str | None = None
    passphrase: str | None = None


class EcsSshConfigResponse(BaseModel):
    host: str
    port: int
    username: str
    auth_type: str


class EcsCreate(BaseModel):
    name: str
    description: str | None = None
    provider: str = "aliyun"
    region: str | None = None
    instance_id: str | None = None
    instance_type: str | None = None
    image_id: str | None = None
    network: dict = {}
    hardware: dict = {}
    ssh: EcsSshConfig
    tags: list[str] = []


class EcsUpdate(BaseModel):
    name: str | None = None
    description: str | None = None
    region: str | None = None
    instance_id: str | None = None
    instance_type: str | None = None
    image_id: str | None = None
    network: dict | None = None
    hardware: dict | None = None
    ssh: EcsSshConfig | None = None
    tags: list[str] | None = None
    status: str | None = None


class EcsResponse(BaseModel):
    id: uuid.UUID
    name: str
    description: str | None
    provider: str
    region: str | None
    instance_id: str | None
    instance_type: str | None
    image_id: str | None
    network: dict | None
    hardware: dict | None
    ssh: EcsSshConfigResponse
    status: str
    shell_id: uuid.UUID | None
    org_id: uuid.UUID | None
    owner_id: uuid.UUID
    tags: list[str]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class EcsListResponse(BaseModel):
    id: uuid.UUID
    name: str
    provider: str
    region: str | None
    status: str
    shell_id: uuid.UUID | None
    tags: list[str] | None
    network: dict | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class SshExecRequest(BaseModel):
    command: str = Field(..., max_length=4096)
    timeout: int = Field(30, ge=1, le=300)
    working_directory: str | None = None


class SshExecResponse(BaseModel):
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int


class SshTestResult(BaseModel):
    success: bool
    message: str
    server_info: dict | None = None
