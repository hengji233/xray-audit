from __future__ import annotations

from dataclasses import replace

from fastapi.testclient import TestClient

import xray_audit.api as api_module


def test_management_routes_require_frontend_only_with_auth(tmp_path, monkeypatch):
    frontend = tmp_path / "frontend"
    dashboard = tmp_path / "dashboard"
    frontend.mkdir()
    dashboard.mkdir()
    (dashboard / "index.html").write_text("built-in dashboard")
    monkeypatch.setattr(api_module, "_frontend_dist_dir", frontend)
    monkeypatch.setattr(api_module, "_dashboard_dir", dashboard)
    monkeypatch.setattr(api_module, "settings", replace(api_module.settings, auth_enabled=True))
    client = TestClient(api_module.app)

    for path in ("/", "/login", "/events"):
        response = client.get(path)
        assert response.status_code == 503
        assert "npm run build" in response.text
    assert client.get("/api/v1/auth/me").status_code != 503

    (frontend / "index.html").write_text("Vue frontend")
    assert client.get("/login").text == "Vue frontend"
    (frontend / "index.html").unlink()
    monkeypatch.setattr(api_module, "settings", replace(api_module.settings, auth_enabled=False))
    assert client.get("/").text == "built-in dashboard"


def test_installer_readiness_preserves_health_auth(monkeypatch):
    monkeypatch.setattr(api_module, "settings", replace(
        api_module.settings, auth_enabled=True, auth_allow_anonymous_health=False
    ))
    monkeypatch.setattr(api_module, "_health_snapshot", lambda: {})
    monkeypatch.setenv("AUDIT_INSTALLER_READINESS_TOKEN", "test-token")
    client = TestClient(api_module.app)
    headers = {"X-Audit-Installer-Token": "test-token"}
    assert client.get("/internal/installer-readiness").status_code == 404
    assert client.get("/internal/installer-readiness", headers=headers).status_code == 204
    assert client.get("/api/v1/health", headers=headers).status_code == 401
    monkeypatch.delenv("AUDIT_INSTALLER_READINESS_TOKEN")
    assert client.get("/internal/installer-readiness", headers=headers).status_code == 404


class _StubRedisCache:
    enabled = False

    def get_health(self):
        return None

    def top_domains(self, minutes: int, limit: int):
        return []

    def active_users(self, seconds: int, limit: int):
        return []


class _StubQueryService:
    def collector_state(self, file_path: str):
        return None

    def recent_events(self, seconds: int, limit: int):
        return []

    def query_events(
        self,
        dt_from,
        dt_to,
        email,
        dest_host,
        status,
        detour,
        is_domain,
        page,
        page_size,
    ):
        return 1, [
            {
                "event_time": "2026-02-18T00:00:00",
                "user_email": "u@example.com",
                "dest_host": "example.com",
                "protocol": "tcp",
            }
        ]

    def user_visits_paged(self, email, dt_from, dt_to, page, page_size):
        return 1, [{"event_time": "2026-02-18T00:00:00", "user_email": email}]

    def list_users(self, dt_from, dt_to, page, page_size):
        return 1, [{"user_email": "u@example.com", "count": 1, "last_seen": "2026-02-18T00:00:00", "unique_dest_host_count": 1}]

    def top_domains(self, seconds: int, limit: int):
        return [{"domain": "example.com", "hits": 1}]

    def active_users(self, seconds: int, limit: int):
        return [{"user_email": "u@example.com", "last_seen_unix": 1700000000}]

    def summary_stats(self, window_seconds: int):
        return {"total_events": 10, "unique_users": 2, "unique_domains": 3, "qpm": 120.0}

    def query_error_events(
        self,
        dt_from,
        dt_to,
        level,
        category,
        include_noise,
        keyword,
        page,
        page_size,
    ):
        return 1, [{"event_time": "2026-02-18T00:00:00", "level": "warning", "category": "runtime_warning"}]

    def error_summary_stats(self, window_seconds: int, **filters):
        return {
            "total": 3,
            "error_count": 1,
            "warning_count": 2,
            "info_count": 0,
            "noise_count": 0,
            "top_categories": [{"category": "runtime_warning", "hits": 2}],
        }


class _StubGeoIPService:
    def lookup_batch(self, ips):
        out = {}
        for ip in ips:
            out[ip] = {"ip": ip, "label": "Test / City", "status": "ok", "source": "pconline"}
        return out


class _StubRuntimeConfig:
    def get_bool(self, key: str, fallback: bool):
        return fallback

    def get_int(self, key: str, fallback: int):
        return fallback


def _client() -> TestClient:
    api_module.settings = replace(
        api_module.settings,
        auth_enabled=False,
        auth_allow_anonymous_health=True,
    )
    api_module.query_service = _StubQueryService()
    api_module.redis_cache = _StubRedisCache()
    api_module.geoip_service = _StubGeoIPService()
    api_module.runtime_config = _StubRuntimeConfig()
    return TestClient(api_module.app)


def test_events_query_invalid_datetime_returns_400() -> None:
    client = _client()
    resp = client.get("/api/v1/events/query", params={"from": "bad", "to": "2026-02-18T00:00:00"})
    assert resp.status_code == 400


def test_events_query_bad_page_size_returns_400() -> None:
    client = _client()
    resp = client.get(
        "/api/v1/events/query",
        params={
            "from": "2026-02-18T00:00:00",
            "to": "2026-02-18T01:00:00",
            "page_size": 9999,
        },
    )
    assert resp.status_code == 400


def test_events_query_success() -> None:
    client = _client()
    resp = client.get(
        "/api/v1/events/query",
        params={
            "from": "2026-02-18T00:00:00",
            "to": "2026-02-18T01:00:00",
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert len(body["items"]) == 1
    assert "raw_line" not in body["items"][0]


def test_users_list_page_out_of_range_returns_400() -> None:
    client = _client()
    resp = client.get(
        "/api/v1/users/list",
        params={
            "from": "2026-02-18T00:00:00",
            "to": "2026-02-18T01:00:00",
            "page": 0,
        },
    )
    assert resp.status_code == 400


def test_summary_supports_hour_window() -> None:
    client = _client()
    resp = client.get("/api/v1/stats/summary", params={"window": "1h"})
    assert resp.status_code == 200
    assert resp.json()["window"] == "1h"


def test_geoip_batch_success() -> None:
    client = _client()
    resp = client.post("/api/v1/geoip/batch", json={"ips": ["8.8.8.8"]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["count"] == 1
    assert "8.8.8.8" in body["items"]


def test_query_errors_success() -> None:
    client = _client()
    resp = client.get(
        "/api/v1/errors/query",
        params={
            "from": "2026-02-18T00:00:00",
            "to": "2026-02-18T01:00:00",
        },
    )
    assert resp.status_code == 200
    assert resp.json()["total"] == 1
    assert resp.json()["persistent"] is True


def test_error_summary_success() -> None:
    client = _client()
    resp = client.get("/api/v1/errors/summary", params={"window": "1h"})
    assert resp.status_code == 200
    assert resp.json()["total"] == 3
    assert resp.json()["persistent"] is True


def test_health_contains_monitor_fields(monkeypatch) -> None:
    client = _client()
    monkeypatch.setattr(api_module.storage_manager, "database_available", lambda: False)
    resp = client.get("/api/v1/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["storage_backend"] is None
    assert body["database_available"] is False
    assert "MySQL connection failed" in body["database_error"]
    assert "storage_state" in body
    assert "collector_lag_seconds" in body
    assert "api_metrics" in body
    assert "alerts" in body


def test_metrics_endpoint_text() -> None:
    client = _client()
    resp = client.get("/api/v1/metrics")
    assert resp.status_code == 200
    text = resp.text
    assert "xray_audit_api_requests_total" in text
    assert "xray_audit_api_responses_5xx_total" in text


def test_storage_api_never_echoes_secret() -> None:
    client = _client()
    response = client.put(
        "/api/v1/storage/config",
        json={
            "backend": "mysql",
            "config": {
                "mysql_host": "db.example.invalid",
                "mysql_password": "not-returned-secret",
            },
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["pending_backend"] == "mysql"
    assert body["config"]["mysql_password_configured"] is True
    assert "mysql_password" not in body["config"]
    assert "not-returned-secret" not in response.text


def test_memory_storage_is_rejected() -> None:
    client = _client()
    response = client.post("/api/v1/storage/test", json={"backend": "memory", "config": {}})
    assert response.status_code == 422


def test_storage_api_rejects_removed_d1_backend_and_fields() -> None:
    client = _client()
    for method, action in (("PUT", "config"), ("POST", "test"), ("POST", "activate")):
        response = client.request(
            method, f"/api/v1/storage/{action}", json={"backend": "d1", "config": {}}
        )
        assert response.status_code == 422

    response = client.put(
        "/api/v1/storage/config",
        json={"backend": "mysql", "config": {"d1_gateway_url": "https://example.test"}},
    )
    assert response.status_code == 400


def test_log_file_status_reports_readability(tmp_path, monkeypatch) -> None:
    path = tmp_path / "access.log"
    assert api_module._log_file_status(str(path)) == "missing"
    path.write_text("sample\n")
    assert api_module._log_file_status(str(path)) == "readable"
    assert api_module._log_file_status(str(path), False) == "disabled"
    def denied(*args, **kwargs):
        raise PermissionError("denied")
    monkeypatch.setattr("builtins.open", denied)
    assert api_module._log_file_status(str(path)) == "unreadable"


def test_audit_queries_return_503_when_mysql_is_unavailable(monkeypatch):
    client = _client()
    query = api_module.storage_manager.query
    monkeypatch.setattr(query, "_audit_query", None)
    monkeypatch.setattr(api_module, "query_service", query)

    response = client.get("/api/v1/errors/summary")
    assert response.status_code == 503
    assert "MySQL connection failed" in response.json()["detail"]
