"""One engine per process, one connection per request."""

from collections.abc import Iterator
from functools import cache

from sqlalchemy import Connection, Engine

from our_pocket.db import get_engine


@cache
def engine() -> Engine:
    return get_engine()


def get_connection() -> Iterator[Connection]:
    """FastAPI dependency. Committed at the end of the request, for routes that write."""
    with engine().begin() as conn:
        yield conn
