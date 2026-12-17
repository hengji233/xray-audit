from __future__ import annotations

import logging
import threading
from dataclasses import replace
from typing import Any, Dict

import pymysql

from .config import Settings
from .control_store import ControlStore
from .storage_factory import check_storage_backend, create_storage_pair

logger = logging.getLogger(__name__)
MYSQL_RETRY_SECONDS = 5


class StorageUnavailable(RuntimeError):
    """The configured backend has not recovered yet."""


_CONTROL_METHODS = {
    "collector_state",
    "admin_user_count", "admin_user_get", "admin_user_create", "admin_user_update_login_success",
    "admin_user_bump_token_version", "admin_user_change_password", "auth_event_insert",
    "runtime_config_all", "runtime_config_upsert", "runtime_config_history",
}


class RoutedQueryService:
    def __init__(self, control: ControlStore, audit_query: Any) -> None:
        self.control = control
        self._audit_query = audit_query
        self._lock = threading.RLock()

    def replace_audit_query(self, query: Any) -> None:
        with self._lock:
            self._audit_query = query

    def __getattr__(self, name: str) -> Any:
        target = self.control if name in _CONTROL_METHODS else self._audit_query
        if target is None:
            raise StorageUnavailable("MySQL connection failed")
        return getattr(target, name)


class RoutedIngestor:
    """Persist collector cursors locally while routing audit events externally."""

    def __init__(self, control: ControlStore, audit_ingestor: Any) -> None:
        self.control = control
        self._audit_ingestor = audit_ingestor

    def load_state(self, file_path: str):
        return self.control.load_state(file_path)

    def save_state(self, file_path: str, inode: int | None, offset: int) -> None:
        self.control.save_state(file_path, inode, offset)

    def _backend(self):
        backend = self._audit_ingestor
        if backend is None:
            raise StorageUnavailable("MySQL connection failed")
        return backend

    def ensure_available(self) -> None:
        self._backend()

    def ingest_events(self, events, node_id: str):
        return self._backend().ingest_events(events, node_id)

    def ingest_error_events(self, events, node_id: str):
        return self._backend().ingest_error_events(events, node_id)

    def prune_old_events(self, retention_days: int, delete_batch_size: int) -> int:
        return self._backend().prune_old_events(retention_days, delete_batch_size)

    def close(self) -> None:
        return None


class StorageManager:
    def __init__(self, settings: Settings) -> None:
        self.base_settings = settings
        self.control = ControlStore(settings)
        self._lock = threading.RLock()
        initial = self._settings_for_initial_backend(settings)
        self.configured_backend = initial.storage_backend
        self._mysql_recovery = None
        self._retry_stop = threading.Event()
        self._retry_thread: threading.Thread | None = None
        self.active_settings = initial
        try:
            audit_ingestor, query = self._open_backend(initial)
        except Exception as error:
            self._log_mysql_failure("startup connection failed; retrying", error)
            self._mysql_recovery = initial
            audit_ingestor, query = None, None
        self._audit_ingestor = audit_ingestor
        self.ingestor = RoutedIngestor(self.control, audit_ingestor)
        self.query = RoutedQueryService(self.control, query)

    @staticmethod
    def _log_mysql_failure(message: str, error: Exception) -> None:
        # Driver messages may include credentials, connection details, or SQL.
        code = error.args[0] if error.args and type(error.args[0]) is int else None
        logger.warning("MySQL %s (exception=%s, code=%s)", message, type(error).__name__, code)

    @staticmethod
    def _open_backend(settings: Settings):
        ingestor, query = create_storage_pair(settings)
        try:
            query.check_schema()
        except Exception:
            StorageManager._close_backend(ingestor, query)
            raise
        return ingestor, query

    @staticmethod
    def _close_backend(ingestor, query) -> None:
        if ingestor is not None:
            ingestor.close()
        close = getattr(query, "close", None)
        if close and query is not ingestor:
            close()

    def start_recovery(self) -> None:
        with self._lock:
            if self._mysql_recovery is None or (self._retry_thread and self._retry_thread.is_alive()):
                return
            self._retry_thread = threading.Thread(target=self._recover_mysql, daemon=True, name="audit-mysql-recovery")
            self._retry_thread.start()

    def _recover_mysql(self) -> None:
        while not self._retry_stop.wait(MYSQL_RETRY_SECONDS):
            with self._lock:
                candidate = self._mysql_recovery
                if candidate is None:
                    return
                try:
                    ingestor, query = self._open_backend(candidate)
                except Exception as error:
                    self._log_mysql_failure("retry failed", error)
                    continue
                old_ingestor, old_query = self._audit_ingestor, self.query._audit_query
                self._audit_ingestor = ingestor
                self.ingestor._audit_ingestor = ingestor
                self.query.replace_audit_query(query)
                self.active_settings = candidate
                self._mysql_recovery = None
                self._close_backend(old_ingestor, old_query)
                logger.info("MySQL recovered; resuming access event ingestion")
                return

    def _settings_for_initial_backend(self, settings: Settings) -> Settings:
        saved = self.control.load_storage_config(active=True)
        backend = saved["active_backend"] if saved["exists"] else settings.storage_backend
        backend = check_storage_backend(backend)
        return self._candidate_settings(backend, saved["config"], saved["secrets"])

    def _candidate_settings(self, backend: str, config: Dict[str, Any], secrets: Dict[str, str]) -> Settings:
        if backend != "mysql":
            raise ValueError("backend must be mysql")
        values: Dict[str, Any] = {"storage_backend": backend}
        allowed = {
            "mysql_host", "mysql_port", "mysql_user", "mysql_db", "mysql_charset",
        }
        values.update({key: value for key, value in config.items() if key in allowed})
        if secrets.get("mysql_password"):
            values["mysql_password"] = secrets["mysql_password"]
        return replace(self.base_settings, **values)

    def database_available(self) -> bool:
        query = self.query._audit_query
        if query is None:
            return False
        try:
            query.check_schema()
        except pymysql.MySQLError:
            return False
        return True

    def public_config(self) -> Dict[str, Any]:
        saved = self.control.load_storage_config()
        defaults = self.base_settings
        config = {
            "mysql_host": saved["config"].get("mysql_host", defaults.mysql_host),
            "mysql_port": int(saved["config"].get("mysql_port", defaults.mysql_port)),
            "mysql_user": saved["config"].get("mysql_user", defaults.mysql_user),
            "mysql_db": saved["config"].get("mysql_db", defaults.mysql_db),
            "mysql_charset": saved["config"].get("mysql_charset", defaults.mysql_charset),
            "mysql_password_configured": bool(saved["secrets"].get("mysql_password") or defaults.mysql_password),
        }
        pending_backend = saved["pending_backend"]
        if pending_backend != "mysql":
            pending_backend = None
        available = self.database_available()
        status = "pending" if pending_backend else "active"
        return {
            "active_backend": "mysql" if available else None,
            "database_available": available,
            "database_error": None if available else "MySQL connection failed. Audit writes are paused.",
            "configured_backend": self.configured_backend,
            "pending_backend": pending_backend,
            "status": status if available else "unavailable",
            "config": config,
        }

    def save_pending(self, backend: str, config: Dict[str, Any]) -> None:
        if backend != "mysql":
            raise ValueError("backend must be mysql")
        password = config.get("mysql_password")
        secrets = {"mysql_password": str(password)} if password else {}
        plain = {key: value for key, value in config.items() if key != "mysql_password"}
        with self._lock:
            self.control.save_storage_config(backend, plain, secrets)

    def test(self, backend: str, config: Dict[str, Any] | None = None) -> None:
        saved = self.control.load_storage_config()
        merged = {**saved["config"], **(config or {})}
        secrets = dict(saved["secrets"])
        password = (config or {}).get("mysql_password")
        if password:
            secrets["mysql_password"] = str(password)
        candidate = self._candidate_settings(backend, merged, secrets)
        ingestor, query = self._open_backend(candidate)
        self._close_backend(ingestor, query)

    def activate(self, backend: str) -> tuple[Settings, Any]:
        with self._lock:
            saved = self.control.load_storage_config()
            candidate = self._candidate_settings(backend, saved["config"], saved["secrets"])
            new_ingestor, new_query = self._open_backend(candidate)
            try:
                self.control.mark_storage_active(backend)
            except Exception:
                self._close_backend(new_ingestor, new_query)
                raise
            old_ingestor = self._audit_ingestor
            old_query = self.query._audit_query
            self._audit_ingestor = new_ingestor
            self.ingestor = RoutedIngestor(self.control, new_ingestor)
            self.query.replace_audit_query(new_query)
            self.active_settings = candidate
            self.configured_backend = backend
            self._mysql_recovery = None
        self._close_backend(old_ingestor, old_query)
        return candidate, self.ingestor

    def close(self) -> None:
        self._retry_stop.set()
        with self._lock:
            self._mysql_recovery = None
            self._close_backend(self._audit_ingestor, self.query._audit_query)
