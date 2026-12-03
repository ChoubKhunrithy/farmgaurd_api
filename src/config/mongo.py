from urllib.parse import quote_plus

import certifi
from pymongo import MongoClient

from src.config.settings import settings

_client: MongoClient | None = None


def collections(name: str):
    """Return a MongoDB collection (lazy client, same helper name as nextgen-api)."""
    global _client
    if _client is None:
        url = _build_url()
        kwargs: dict = {"tls": _use_tls(url)}
        if kwargs["tls"]:
            kwargs["tlsCAFile"] = certifi.where()
        _client = MongoClient(url, **kwargs)
    return _client[settings.MONGO_DATABASE][name]


def _use_tls(url: str) -> bool:
    configured = settings.MONGO_TLS.strip().lower()
    if configured:
        return configured in {"1", "true", "yes", "on"}
    return url.startswith("mongodb+srv://") or "tls=true" in url


def _build_url() -> str:
    if settings.MONGO_URI:
        return settings.MONGO_URI
    host, port = settings.MONGO_HOST, settings.MONGO_PORT
    if settings.MONGO_USERNAME and settings.MONGO_PASSWORD:
        user, pwd = quote_plus(settings.MONGO_USERNAME), quote_plus(settings.MONGO_PASSWORD)
        return f"mongodb://{user}:{pwd}@{host}:{port}/?authSource=admin"
    return f"mongodb://{host}:{port}"
