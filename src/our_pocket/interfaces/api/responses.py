"""What the API sends, built from the services' dataclasses. The frontend's types are
generated from these (make api-types), so a renamed field fails its type check."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

BatchStatus = Literal["staged", "committed", "rejected"]


class AccountFreshnessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account: str
    institution: str
    last_committed_on: date | None
    days_since_commit: int | None
    data_through: date | None
    staged_count: int
    is_stale: bool


class BatchSummaryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    account: str
    file_name: str
    status: BatchStatus
    imported_on: date
    decided_on: date | None
    data_through: date | None
    row_count: int
    duplicate_count: int
    new_count: int
    decision_note: str | None
