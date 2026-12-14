from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from our_pocket.interfaces.api.dependencies import get_batch_service, get_ledger_service
from our_pocket.interfaces.api.responses import AccountFreshnessResponse, AccountNetWorthResponse
from our_pocket.services import BatchService, LedgerService

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("/freshness")
def read_freshness(
    batch_service: Annotated[BatchService, Depends(get_batch_service)],
) -> list[AccountFreshnessResponse]:
    """Per account: days since its last commit, data through, batches to review (U8)."""
    return [
        AccountFreshnessResponse.model_validate(freshness)
        for freshness in batch_service.freshness(date.today())
    ]


@router.get("/net-worth")
def read_net_worth_by_account(
    ledger_service: Annotated[LedgerService, Depends(get_ledger_service)],
) -> list[AccountNetWorthResponse]:
    """Per account, by name: cash, positions at cost and their total today."""
    return [
        AccountNetWorthResponse.model_validate(account)
        for account in ledger_service.net_worth_by_account()
    ]
