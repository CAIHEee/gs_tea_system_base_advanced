from app.monitoring_runtime import monitoring_runtime


def test_health_endpoint_exposes_request_headers_and_runtime_metrics(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert "X-Request-ID" in response.headers
    assert "X-Response-Time" in response.headers
    payload = response.json()
    assert payload["data"]["status"] == "healthy"
    assert "request_total" in payload["data"]
    assert "slow_request_total" in payload["data"]


def test_monitoring_metrics_endpoint_returns_admin_and_rag_metrics(client, monkeypatch):
    from app.api import monitoring as monitoring_api

    def fake_probe_rag(path: str, *, timeout: float):
        assert path == "/metrics"
        assert timeout == 10
        monitoring_runtime.update_dependency("rag_service", status="ok", latency_ms=12.5)
        return {"requests": 10, "errors": 0}, 12.5

    monkeypatch.setattr(monitoring_api, "_probe_rag", fake_probe_rag)

    response = client.get("/api/monitoring/metrics")

    assert response.status_code == 200
    payload = response.json()["data"]
    assert "admin_backend" in payload
    assert payload["rag_service"]["requests"] == 10
    assert payload["rag_latency_ms"] == 12.5


def test_monitoring_alerts_endpoint_reports_local_warning_alerts(client, monkeypatch):
    from app.api import monitoring as monitoring_api

    monitoring_runtime.record_request(
        path="/demo",
        method="GET",
        status_code=500,
        duration_ms=2500,
        slow_threshold_ms=1500,
    )

    monkeypatch.setattr(monitoring_api, "_probe_rag", lambda path, timeout: ({"count": 0, "alerts": []}, 8.0))

    response = client.get("/api/monitoring/alerts")

    assert response.status_code == 200
    admin_alerts = response.json()["data"]["admin_backend"]
    assert any(alert["message"] == "Slow requests have been observed on admin backend" for alert in admin_alerts)
    assert any(alert["message"] == "Admin backend has recorded request errors" for alert in admin_alerts)
