import logging
import threading
import time
from dataclasses import replace

import pymysql
import pytest

from xray_audit import storage_manager
from xray_audit.collector import AuditCollector
from xray_audit.config import Settings
from xray_audit.memory_storage import MemoryStorage
from xray_audit.tailer import LogTailer


def wait_until(predicate):
    deadline = time.monotonic() + 5
    while not predicate():
        assert time.monotonic() < deadline, "timed out waiting for collector"
        time.sleep(0.01)


@pytest.mark.parametrize("restart_while_unavailable", [False, True])
def test_mysql_recovery_replays_uncommitted_access_events(
    tmp_path, monkeypatch, caplog, restart_while_unavailable,
):
    caplog.set_level(logging.INFO, logger=storage_manager.__name__)
    log = tmp_path / "access.log"
    prefix = "an already processed line\n"
    pending = "".join(
        f"2026/02/20 12:00:00.00000{idx} from 10.0.0.2:52341 accepted "
        f"tcp:example{idx}.com:443 [socks-in -> direct] email: alice@example.com\n"
        for idx in (1, 2)
    )
    log.write_bytes((prefix + pending).encode())
    settings = replace(
        Settings.from_env(), storage_backend="mysql", log_path=str(log),
        control_db_path=str(tmp_path / "control.db"), redis_enabled=False,
        error_log_enabled=False, batch_size=1,
    )
    available = threading.Event()
    written = []
    write_attempts = []
    real_create = storage_manager.create_storage_pair

    class FakeMySQL(MemoryStorage):
        def ingest_events(self, events, node_id):
            assert manager.control.load_state(str(log))[1] == len(prefix)
            write_attempts.append(len(events))
            if len(write_attempts) == 1:
                raise pymysql.err.OperationalError(2013, "connection lost during write")
            written.extend(event.access.dest_host for event in events)
            return super().ingest_events(events, node_id)

    def create(candidate):
        if candidate.storage_backend == "memory":
            return real_create(candidate)
        if not available.is_set():
            raise pymysql.err.OperationalError(2003, "private-connection-detail")
        db = FakeMySQL(candidate)
        return db, db

    monkeypatch.setattr(storage_manager, "MYSQL_RETRY_SECONDS", 0.02)
    monkeypatch.setattr(storage_manager, "create_storage_pair", create)
    manager = storage_manager.StorageManager(settings)
    manager.control.save_state(str(log), log.stat().st_ino, len(prefix))

    def start():
        manager.start_recovery()
        collector = AuditCollector(settings, manager.ingestor, manager.query)
        collector.start()
        return collector

    collector = start()
    try:
        wait_until(lambda: collector.stats_snapshot()["db_write_fail_total"] > 0)
        wait_until(lambda: "MySQL retry failed" in caplog.text)
        assert manager.configured_backend == "mysql"
        assert manager.active_settings.storage_backend == "memory"
        assert manager.control.load_state(str(log))[1] == len(prefix)
        assert written == []
        if restart_while_unavailable:
            collector.stop()
            manager.close()
            manager = storage_manager.StorageManager(settings)
            collector = start()
        available.set()
        wait_until(lambda: manager.control.load_state(str(log))[1] == log.stat().st_size)
        assert written == ["example1.com", "example2.com"]
        assert write_attempts == [2, 2]
        assert manager.active_settings.storage_backend == "mysql"
        assert "exception=OperationalError, code=2003" in caplog.text
        assert "private-connection-detail" not in caplog.text
        assert "MySQL recovered" in caplog.text
    finally:
        collector.stop()
        manager.close()


def test_saved_cursor_from_rotated_file_does_not_skip_new_file(tmp_path):
    log = tmp_path / "access.log"
    log.write_bytes(b"old\n")
    inode = log.stat().st_ino
    log.rename(tmp_path / "access.log.1")
    log.write_bytes(b"new first line\nnew second line\n")
    tailer = LogTailer(str(log))
    tailer.set_state(inode, 4)
    try:
        assert tailer.read_new_lines() == ["new first line\n", "new second line\n"]
    finally:
        tailer.close()
