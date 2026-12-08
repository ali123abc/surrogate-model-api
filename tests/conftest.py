from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from surrogate_model_api.main import app
from surrogate_model_api.storage import InMemoryStore, get_store


@pytest.fixture
def client() -> Iterator[TestClient]:
    store = InMemoryStore()
    app.dependency_overrides[get_store] = lambda: store
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_store, None)
