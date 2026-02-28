import uuid
from datetime import datetime
from pydantic import BaseModel


class PossessionCreate(BaseModel):
    soul_id: uuid.UUID
    shell_id: uuid.UUID


class PossessionResponse(BaseModel):
    id: uuid.UUID
    soul_id: uuid.UUID
    shell_id: uuid.UUID
    created_by: uuid.UUID | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class PossessionListResponse(BaseModel):
    id: uuid.UUID
    soul_id: uuid.UUID
    shell_id: uuid.UUID
    created_at: datetime

    model_config = {"from_attributes": True}
