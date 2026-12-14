from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from our_pocket.interfaces.api.dependencies import get_account_service, get_ledger_service
from our_pocket.interfaces.api.responses import MonthEndResponse, PositionResponse
from our_pocket.services import AccountService, LedgerService

router = APIRouter(prefix="/ledger", tags=["ledger"])


@router.get("/month-ends")
def read_month_ends(
    ledger_service: Annotated[LedgerService, Depends(get_ledger_service)],
    account_service: Annotated[AccountService, Depends(get_account_service)],
    account_id: int | None = None,
) -> list[MonthEndResponse]:
    """Cash and positions at cost at each month's end through today, for every account or
    one (U7)."""
    if account_id is not None:
        account_service.get_by_id(account_id)  # unknown: 404, not an empty chart
    return [
        MonthEndResponse.from_point(point)
        for point in ledger_service.month_ends(account_id, through=date.today())
    ]


@router.get("/positions")
def read_positions(
    ledger_service: Annotated[LedgerService, Depends(get_ledger_service)],
    account_service: Annotated[AccountService, Depends(get_account_service)],
    account_id: int | None = None,
) -> list[PositionResponse]:
    """Shares held today per ISIN, at cost, largest first."""
    if account_id is not None:
        account_service.get_by_id(account_id)
    return [
        PositionResponse.model_validate(position)
        for position in ledger_service.positions_at_cost(account_id)
    ]
