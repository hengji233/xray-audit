from __future__ import annotations

from typing import Protocol

from .config import Settings
from .memory_storage import MemoryStorage
from .storage import AuditQueryService, MySQLIngestor


def check_storage_backend(value: str) -> str:
    backend = value.strip().lower()
    if backend == "d1":
        raise ValueError(
            "Cloudflare D1 support was removed. Use the previous release to export data "
            "and switch to MySQL or memory before upgrading."
        )
    return backend


_memory_instances: dict[int, MemoryStorage] = {}


def _memory_storage(settings: Settings) -> MemoryStorage:
    return _memory_instances.setdefault(id(settings), MemoryStorage(settings))


class Ingestor(Protocol):
    def close(self) -> None: ...


class QueryService(Protocol):
    pass


def create_ingestor(settings: Settings) -> MySQLIngestor | MemoryStorage:
    backend = check_storage_backend(settings.storage_backend)
    if backend == "mysql":
        return MySQLIngestor(settings)
    if backend == "memory":
        return _memory_storage(settings)
    raise ValueError(f"unsupported storage backend: {settings.storage_backend}")


def create_query_service(settings: Settings) -> AuditQueryService | MemoryStorage:
    backend = check_storage_backend(settings.storage_backend)
    if backend == "mysql":
        return AuditQueryService(settings)
    if backend == "memory":
        return _memory_storage(settings)
    raise ValueError(f"unsupported storage backend: {settings.storage_backend}")


def create_storage_pair(settings: Settings):
    if settings.storage_backend.strip().lower() == "memory":
        storage = MemoryStorage(settings)
        return storage, storage
    return create_ingestor(settings), create_query_service(settings)
