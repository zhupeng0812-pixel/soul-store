from datetime import datetime

from pydantic import BaseModel


class OpenClawAppSkillEntry(BaseModel):
    slug: str
    path: str
    updated_at: datetime | None = None


class OpenClawAppSkillListResponse(BaseModel):
    root: str
    root_exists: bool
    entries: list[OpenClawAppSkillEntry]
