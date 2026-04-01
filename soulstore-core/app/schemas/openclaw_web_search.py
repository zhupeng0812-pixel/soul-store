import uuid
from datetime import datetime

from pydantic import BaseModel


class OrgOpenClawWebSearchConfigUpsert(BaseModel):
    enabled: bool = False
    provider: str = "metaso"
    api_key: str | None = None


class OrgOpenClawWebSearchConfigResponse(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    enabled: bool
    provider: str
    has_api_key: bool = False
    api_key_masked: str = ""
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
