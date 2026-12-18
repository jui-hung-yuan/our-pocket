"""What routes are given: services on one connection per request, from one engine per process.

The only module of the API that touches SQLAlchemy, so routes can't build SQL (D-045).
"""

from collections.abc import Iterator
from functools import cache
from typing import Annotated

from fastapi import Depends
from sqlalchemy import Connection, Engine

from our_pocket.db import get_engine
from our_pocket.services import (
    AccountService,
    BatchService,
    ImportService,
    LedgerService,
    ReviewService,
)
from our_pocket.services.categories import CategoryService
from our_pocket.services.categorisation import BacklogService, MixedCounterpartyService


@cache
def create_shared_engine() -> Engine:
    return get_engine()


def get_connection() -> Iterator[Connection]:
    """Committed at the end of the request, for routes that write."""
    with create_shared_engine().begin() as conn:
        yield conn


def get_batch_service(conn: Annotated[Connection, Depends(get_connection)]) -> BatchService:
    return BatchService(conn)


def get_ledger_service(conn: Annotated[Connection, Depends(get_connection)]) -> LedgerService:
    return LedgerService(conn)


def get_account_service(conn: Annotated[Connection, Depends(get_connection)]) -> AccountService:
    return AccountService(conn)


def get_import_service(conn: Annotated[Connection, Depends(get_connection)]) -> ImportService:
    return ImportService(conn)


def get_review_service(conn: Annotated[Connection, Depends(get_connection)]) -> ReviewService:
    return ReviewService(conn)


def get_category_service(
    conn: Annotated[Connection, Depends(get_connection)],
) -> CategoryService:
    return CategoryService(conn)


def get_mixed_counterparty_service(
    conn: Annotated[Connection, Depends(get_connection)],
) -> MixedCounterpartyService:
    return MixedCounterpartyService(conn)


def get_backlog_service(
    conn: Annotated[Connection, Depends(get_connection)],
) -> BacklogService:
    return BacklogService(conn)
