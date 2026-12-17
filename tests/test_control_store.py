from __future__ import annotations

from dataclasses import replace

import pymysql
import pytest

from xray_audit import storage_manager

from xray_audit.config import Settings
from xray_audit.control_store import ControlStore
from xray_audit.storage_factory import create_ingestor
from xray_audit.storage_manager import StorageManager, StorageUnavailable


@pytest.fixture(autouse=True)
def unavailable_mysql(monkeypatch):
    def connect(settings):
        raise pymysql.err.OperationalError(2003, "offline")
    monkeypatch.setattr(storage_manager, "create_storage_pair", connect)


def _settings(tmp_path):
    return replace(
        Settings.from_env(),
        storage_backend="memory",
        control_db_path=str(tmp_path / "control.db"),
        control_key="",
        redis_enabled=False,
    )


def test_control_store_persists_auth_and_runtime_config(tmp_path) -> None:
    settings = _settings(tmp_path)
    store = ControlStore(settings)
    store.admin_user_create("admin", "hash", must_change_password=True)
    store.runtime_config_upsert({"AUDIT_BATCH_SIZE": 10}, changed_by="admin", source_ip="127.0.0.1")

    reopened = ControlStore(settings)
    assert reopened.admin_user_get("admin")["must_change_password"] == 1
    assert reopened.runtime_config_all()[0]["value_json"] == "10"
    assert reopened.runtime_config_history(1, 10)[0] == 1


def test_storage_credentials_are_encrypted_and_never_returned(tmp_path) -> None:
    settings = _settings(tmp_path)
    manager = StorageManager(settings)
    manager.save_pending(
        "mysql",
        {"mysql_host": "db.internal", "mysql_password": "top-secret-password"},
    )

    raw = (tmp_path / "control.db").read_bytes()
    assert b"top-secret-password" not in raw
    public = manager.public_config()
    assert public["config"]["mysql_password_configured"] is True
    assert "mysql_password" not in public["config"]
    assert public["pending_backend"] == "mysql"


def test_legacy_memory_config_reports_unavailable_mysql(tmp_path) -> None:
    manager = StorageManager(_settings(tmp_path))
    status = manager.public_config()
    assert status["configured_backend"] == "mysql"
    assert status["active_backend"] is None
    assert status["database_available"] is False
    assert status["status"] == "unavailable"
    with pytest.raises(StorageUnavailable, match="MySQL connection failed"):
        manager.ingestor.ingest_error_events([], "node-1")


def test_removed_d1_backend_in_environment_stops_startup(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("AUDIT_STORAGE_BACKEND", "d1")
    monkeypatch.setenv("AUDIT_D1_TIMEOUT_SECONDS", "obsolete-value")
    settings = replace(_settings(tmp_path), storage_backend=Settings.from_env().storage_backend)
    with pytest.raises(ValueError, match="Cloudflare D1 support was removed"):
        StorageManager(settings)
    with pytest.raises(ValueError, match="Cloudflare D1 support was removed"):
        create_ingestor(settings)


def test_saved_active_d1_backend_stops_startup(tmp_path) -> None:
    settings = _settings(tmp_path)
    store = ControlStore(settings)
    store.save_storage_config("d1", {}, {"d1_gateway_token": "saved-token"})
    store.mark_storage_active("d1")

    with pytest.raises(ValueError, match="Cloudflare D1 support was removed"):
        StorageManager(settings)
    assert store.load_storage_config()["active_backend"] == "d1"


def test_pending_d1_is_hidden_without_changing_saved_data(tmp_path) -> None:
    settings = _settings(tmp_path)
    store = ControlStore(settings)
    store.save_storage_config("d1", {"d1_gateway_url": "https://example.test"}, {"d1_gateway_token": "saved-token"})

    manager = StorageManager(settings)
    public = manager.public_config()
    assert public["active_backend"] is None
    assert public["pending_backend"] is None
    assert public["status"] == "unavailable"
    assert all(not key.startswith("d1_") for key in public["config"])
    assert store.load_storage_config()["pending_backend"] == "d1"
    assert store.load_storage_config()["secrets"]["d1_gateway_token"] == "saved-token"


def test_collector_cursor_persists_without_persisting_audit_events(tmp_path) -> None:
    settings = _settings(tmp_path)
    manager = StorageManager(settings)
    manager.ingestor.save_state("/var/log/xray/access.log", 42, 12345)

    reopened = StorageManager(settings)
    assert reopened.ingestor.load_state("/var/log/xray/access.log") == (42, 12345)
    with pytest.raises(StorageUnavailable, match="MySQL connection failed"):
        reopened.query.recent_events(seconds=3600, limit=10)


def test_pending_mysql_settings_do_not_replace_active_settings_after_restart(tmp_path):
    settings = replace(_settings(tmp_path), mysql_host="active.example", mysql_password="existing-secret")
    manager = StorageManager(settings)
    manager.save_pending("mysql", {"mysql_host": "pending.example", "mysql_password": "new-secret"})

    restarted = StorageManager(settings)
    assert restarted.active_settings.mysql_host == "active.example"
    assert restarted.active_settings.mysql_password == "existing-secret"
    assert restarted.public_config()["config"]["mysql_host"] == "pending.example"
