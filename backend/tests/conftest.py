import dataclasses

import pytest
from fastapi.testclient import TestClient

from backend.catalogue import Catalogue
from backend.config import Settings
from backend.main import create_app
from backend.recommender import Recommender

GOOD = {"username": "asha", "password": "long-enough-1"}


@pytest.fixture(scope="session")
def catalogue():
    return Catalogue(Settings().movies)


@pytest.fixture(scope="session")
def recommender(catalogue):
    return Recommender(catalogue)


@pytest.fixture
def make_client(tmp_path, catalogue, recommender):
    def make(tmdb=None, **changes):
        settings = dataclasses.replace(Settings(), database=tmp_path / "test.db", **changes)
        return TestClient(create_app(settings, catalogue, recommender, tmdb))

    return make


@pytest.fixture
def client(make_client):
    return make_client()


@pytest.fixture
def member(client):
    assert client.post("/api/register", json=GOOD).status_code == 201
    return client
