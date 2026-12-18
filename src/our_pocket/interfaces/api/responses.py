"""What the API sends, built from the services' dataclasses. The frontend's types are
generated from these (make api-types), so a renamed field fails its type check.

Amounts are floats: the screens only show them, rounded; sums stay Decimal in services."""

from datetime import date
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from our_pocket.services import HistoryPoint, Institution
from our_pocket.services.categorisation.models import Confidence, Source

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


class ImportResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    status: BatchStatus
    refusal: str | None


class FlagResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    severity: Literal["error", "warning"]
    code: str
    message: str
    field: str | None


class SuggestionResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subcategory_id: int
    source: Source
    confidence: Confidence
    reason: str


class ReviewRowResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    staged_row_id: int
    line_number: int
    booking_date: date | None
    entry_type: str | None
    counterparty_name: str | None
    description: str | None
    cash_effect: float | None
    currency: str | None
    flags: list[FlagResponse]
    suggestion: SuggestionResponse | None
    confirmable: bool
    blind: bool
    raw: dict[str, str]


class BatchReviewResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    account_id: int
    account: str
    file_name: str
    status: BatchStatus
    row_count: int
    duplicate_count: int
    batch_flags: list[FlagResponse]
    rows: list[ReviewRowResponse]


class PickRequest(BaseModel):
    staged_row_id: int
    subcategory_id: int


class CommitRequest(BaseModel):
    accept_warnings: bool = False
    picks: list[PickRequest] = []


class CommitResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    batch_id: int
    inserted: int
    skipped_duplicates: int
    confirmed: int
    unreviewed: int


class RejectRequest(BaseModel):
    reason: str


class SubcategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    subcategory_id: int
    name: str
    entries: int  # confirmed
    rules: int  # accepted
    entry_types: list[str]


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    category_id: int
    name: str
    in_spending: bool
    subcategories: list[SubcategoryResponse]


# A name with something besides spaces; a blank one is a 422 before any service sees it.
Name = Annotated[str, Field(pattern=r"\S")]


class NewCategoryRequest(BaseModel):
    name: Name
    in_spending: bool = True


class NameRequest(BaseModel):
    name: Name


class MoveSubcategoryRequest(BaseModel):
    category_id: int
    before: int | None = None  # a subcategory id; None: last


class CreatedResponse(BaseModel):
    id: int


class BacklogMonthResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: str  # "2026-04"
    unconfirmed: int


class BacklogEntryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_id: int
    booking_date: date
    account: str
    counterparty_name: str | None
    description: str | None
    amount: float
    suggestion: SuggestionResponse | None
    blind: bool
    confirmed_subcategory_id: int | None


class CounterpartyGroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    name: str
    entries: list[BacklogEntryResponse]
    mixed: bool


class MonthBacklogResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    month: str
    groups: list[CounterpartyGroupResponse]


class EntryPickRequest(BaseModel):
    entry_id: int
    subcategory_id: int


class ConfirmRequest(BaseModel):
    picks: list[EntryPickRequest]


class ConfirmResponse(BaseModel):
    confirmed: int


class MixedRequest(BaseModel):
    counterparty_name: str
    mixed: bool
