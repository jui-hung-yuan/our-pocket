"""What the API sends, built from the services' dataclasses. The frontend's types are
generated from these (make api-types), so a renamed field fails its type check.

Amounts are floats: the screens only show them, rounded; sums stay Decimal in services."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict

from our_pocket.services import HistoryPoint, Institution

BatchStatus = Literal["staged", "committed", "rejected"]


class AccountFreshnessResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: int
    account: str
    institution: Institution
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


class MonthEndResponse(BaseModel):
    month: str  # "2026-12"
    cash: float
    positions_by_asset_class: dict[str, float]
    total: float

    @classmethod
    def from_point(cls, point: HistoryPoint) -> "MonthEndResponse":
        return cls(
            month=point.day.isoformat()[:7],
            cash=float(point.cash),
            positions_by_asset_class={
                asset_class: float(cost)
                for asset_class, cost in point.positions_by_asset_class.items()
            },
            total=float(point.total),
        )


class PositionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    isin: str
    instrument_name: str | None
    asset_class: str
    quantity: float
    cost: float


class AccountNetWorthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    account_id: int
    account: str
    institution: Institution
    cash: float
    positions_at_cost: float
    total: float
