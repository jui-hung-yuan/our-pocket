from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends

from our_pocket.interfaces.api.dependencies import get_batch_service
from our_pocket.interfaces.api.responses import AccountFreshnessResponse
from our_pocket.services import BatchService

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
