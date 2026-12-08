from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Connection

from our_pocket.interfaces.api.database import get_connection
from our_pocket.interfaces.api.responses import BatchStatus, BatchSummaryResponse
from our_pocket.services import BatchService

router = APIRouter(prefix="/batches", tags=["batches"])


@router.get("")
def read_batch_history(
    conn: Annotated[Connection, Depends(get_connection)],
    status: BatchStatus | None = None,
) -> list[BatchSummaryResponse]:
    """Every batch, or those in `status`, newest first (U9)."""
    return [
        BatchSummaryResponse.model_validate(batch) for batch in BatchService(conn).history(status)
    ]
