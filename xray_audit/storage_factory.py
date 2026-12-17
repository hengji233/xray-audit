from __future__ import annotations

from typing import Protocol

from .config import Settings
from .storage import AuditQueryService, MySQLIngestor


def check_storage_backend(value: str) -> str:
    backend = value.strip().lower()
    if backend == "d1":
        raise ValueError(
            "Cloudflare D1 support was removed. Use the previous release to export data "
            "and switch to MySQL before upgrading."
        )
    if backend == "memory":
        return "mysql"  # Upgrade legacy configuration using the configured MySQL connection.
    if backend != "mysql":
        raise ValueError(f"unsupported storage backend: {value}")
    return backend


class Ingestor(Protocol):
    def close(self) -> None: ...


class QueryService(Protocol):
    pass


def create_ingestor(settings: Settings) -> MySQLIngestor:
    check_storage_backend(settings.storage_backend)
    return MySQLIngestor(settings)


def create_query_service(settings: Settings) -> AuditQueryService:
    check_storage_backend(settings.storage_backend)
    return AuditQueryService(settings)


def create_storage_pair(settings: Settings):
    return create_ingestor(settings), create_query_service(settings)
