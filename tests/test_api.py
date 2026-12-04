import time

import pytest
from fastapi.testclient import TestClient

from structured_extractor.main import create_app


@pytest.fixture
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    monkeypatch.setenv("DATABASE_URL", f"sqlite+aiosqlite:///{db_path}")
    monkeypatch.setenv("LLM_PROVIDER", "mock")
    with TestClient(create_app()) as c:
        yield c


def test_healthz_and_metrics(client) -> None:
    assert client.get("/healthz").json()["status"] == "ok"
    metrics_resp = client.get("/metrics")
    assert "extract_requests_total" in metrics_resp.text
    assert metrics_resp.headers["content-type"].startswith("text/plain")


def test_extract_sync(client) -> None:
    payload = {
        "text": "Product: Orbit Headphones\nBrand: Orbit Sound Lab\nPrice: $99\nSKU: SKU-ORBIT-9",
    }
    r = client.post("/extract", json=payload)
    assert r.status_code == 200
    assert r.json()["product"]["title"] == "Orbit Headphones"


def test_job_async(client) -> None:
    r = client.post(
        "/jobs",
        json={"text": "Product: Test Job Widget\nBrand: KitePeak Sports\nPrice: $10\nSKU: SKU-T-1"},
    )
    assert r.status_code == 202
    job_id = r.json()["id"]
    status = "pending"
    for _ in range(100):
        gr = client.get(f"/jobs/{job_id}")
        assert gr.status_code == 200
        status = gr.json()["status"]
        if status in {"completed", "failed"}:
            break
        time.sleep(0.05)
    assert status == "completed"
