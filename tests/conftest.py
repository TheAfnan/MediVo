"""Shared, opt-in fixtures for the isolated test cluster."""

import pytest

from server.api import make_app
from server.db import ROOT, Store
from tests.test_portal import client


@pytest.fixture(scope="session")
def store():
    return Store(ROOT / ".test-api")


@pytest.fixture
def db(store):
    store.setup(reset=True)
    return store


@pytest.fixture
def app(db):
    return make_app(db)


@pytest.fixture
def patient(app):
    return client(app)


@pytest.fixture
def inbox(app, db):
    operator = client(app)
    assert (
        operator.post("/api/inbox/unlock", json={"pin": db.pin.decode()}).status_code
        == 200
    )
    return operator
