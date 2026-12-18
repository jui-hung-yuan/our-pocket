from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from our_pocket.interfaces.api.dependencies import get_backlog_service
from our_pocket.interfaces.api.responses import (
    BacklogMonthResponse,
    ConfirmRequest,
    ConfirmResponse,
    MonthBacklogResponse,
)
from our_pocket.services.categorisation import BacklogService, ConfirmationRow

router = APIRouter(prefix="/backlog", tags=["backlog"])


@router.get("/months")
def read_backlog_months(
    backlog_service: Annotated[BacklogService, Depends(get_backlog_service)],
) -> list[BacklogMonthResponse]:
    """Months with unconfirmed entries, newest first."""
    return [BacklogMonthResponse.model_validate(month) for month in backlog_service.months()]


@router.get("/months/{month}")
def read_backlog_month(
    month: str, backlog_service: Annotated[BacklogService, Depends(get_backlog_service)]
) -> MonthBacklogResponse:
    """A month's entries by counterparty, confirmed or not, the biggest group first."""
    try:
        backlog = backlog_service.month(month)
    except ValueError as error:
        raise HTTPException(422, f"month must be YYYY-MM, not {month!r}") from error
    return MonthBacklogResponse.model_validate(backlog)


@router.post("/confirm")
def confirm_entries(
    request: ConfirmRequest,
    backlog_service: Annotated[BacklogService, Depends(get_backlog_service)],
) -> ConfirmResponse:
    """Confirm entries now, or change what was confirmed; a new confirmation is blind where no
    suggestion is shown. 422 and none confirmed when any pick can't be."""
    rows = [ConfirmationRow(pick.entry_id, pick.subcategory_id) for pick in request.picks]
    return ConfirmResponse(confirmed=backlog_service.confirm(rows))
