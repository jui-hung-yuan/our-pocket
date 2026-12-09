from typing import Annotated

from fastapi import APIRouter, Depends

from our_pocket.interfaces.api.dependencies import get_batch_service
from our_pocket.interfaces.api.responses import BatchStatus, BatchSummaryResponse
from our_pocket.services import BatchService

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("")
def read_batch_history(
    batch_service: Annotated[BatchService, Depends(get_batch_service)],
    status: BatchStatus | None = None,
) -> list[BatchSummaryResponse]:
    """Every batch, or those in `status`, newest first (U9)."""
    return [BatchSummaryResponse.model_validate(batch) for batch in batch_service.history(status)]
