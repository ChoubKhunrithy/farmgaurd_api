import mongomock
import pytest

from src.config.settings import settings


@pytest.fixture(autouse=True)
def fake_mongo(monkeypatch):
    """Replace the real MongoDB with an in-memory mongomock database for every test."""
    database = mongomock.MongoClient()["farmguard_test"]
    monkeypatch.setattr("src.config.database.collections", lambda name: database[name])
    return database


@pytest.fixture(autouse=True)
def test_settings(monkeypatch):
    monkeypatch.setattr(settings, "SECRET_KEY", "test-secret-key-for-tests-0123456789")
    monkeypatch.setattr(settings, "ADMIN_EMAIL", "admin@example.com")
    monkeypatch.setattr(settings, "ADMIN_PASSWORD", "correct horse battery")
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
