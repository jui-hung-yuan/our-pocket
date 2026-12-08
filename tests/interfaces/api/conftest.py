import pytest
from fastapi.testclient import TestClient

from our_pocket.interfaces.api.app import create_app
from our_pocket.interfaces.api.dependencies import get_connection


@pytest.fixture
def client(conn):
    """The API reads the test's connection, rolled back afterwards."""
    app = create_app()
    app.dependency_overrides[get_connection] = lambda: conn
    with TestClient(app) as test_client:
        yield test_client
