from datetime import datetime

from pydantic import BaseModel, Field


class DatabasePoolSnapshot(BaseModel):
    implementation: str
    size: int
    checked_in: int
    checked_out: int
    overflow: int
    raw_status: str


class DatabaseTransactionSnapshot(BaseModel):
    idle_in_transaction: int
    oldest_idle_in_transaction_seconds: float | None = None
    idle_in_transaction_session_timeout: str


class DatabaseRuntimeHealthResponse(BaseModel):
    status: str
    checked_at: datetime
    issues: list[str] = Field(default_factory=list)
    pool: DatabasePoolSnapshot
    transactions: DatabaseTransactionSnapshot
