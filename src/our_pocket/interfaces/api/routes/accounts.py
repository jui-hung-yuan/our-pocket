from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import Connection

from our_pocket.interfaces.api.database import get_connection
from our_pocket.interfaces.api.responses import AccountFreshnessResponse
from our_pocket.services import BatchService

router = APIRouter(prefix="/accounts", tags=["accounts"])


@router.get("/freshness")
def read_freshness(
    conn: Annotated[Connection, Depends(get_connection)],
) -> list[AccountFreshnessResponse]:
    """Per account: days since its last commit, data through, batches to review (U8)."""
    return [
        AccountFreshnessResponse.model_validate(freshness)
        for freshness in BatchService(conn).freshness(date.today())
    ]
