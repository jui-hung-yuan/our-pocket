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
    account: str | None = None,
) -> list[MonthEndResponse]:
    """Cash and positions at cost at each month's end through today, for every account or
    one (U7)."""
    if account is not None:
        account_service.get(account)  # unknown: 404, not an empty chart
    return [
        MonthEndResponse.from_point(point)
        for point in ledger_service.month_ends(account, through=date.today())
    ]


@router.get("/positions")
def read_positions(
    ledger_service: Annotated[LedgerService, Depends(get_ledger_service)],
    account_service: Annotated[AccountService, Depends(get_account_service)],
    account: str | None = None,
) -> list[PositionResponse]:
    """Shares held today per ISIN, at cost, largest first."""
    if account is not None:
        account_service.get(account)
    return [
        PositionResponse.model_validate(position)
        for position in ledger_service.positions_at_cost(account)
    ]
