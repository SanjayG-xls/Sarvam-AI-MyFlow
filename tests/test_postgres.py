"""Run against a disposable local PostgreSQL database, without Sarvam calls."""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

from myflow.ai import CreditGuard
from myflow.app import create_app
from myflow.store import Store
from myflow.templates import TEMPLATES


def test_postgres_production_and_restart(monkeypatch):
    url = os.getenv("MYFLOW_TEST_POSTGRES")
    if not url:
        pytest.skip("Set MYFLOW_TEST_POSTGRES to a disposable local database")
    origin = "https://myflow.test"
    monkeypatch.setenv("MYFLOW_ENV", "production")
    monkeypatch.setenv("MYFLOW_PUBLIC_ORIGIN", origin)
    monkeypatch.setenv("MYFLOW_LIVE_ENABLED", "0")
    with TestClient(create_app(url), base_url=origin) as client:
        assert "Secure" in client.get("/health").headers["set-cookie"]
        graph = TEMPLATES[0].model_dump()
        assert client.post("/api/workflows", json={"graph": graph}).status_code == 403
        assert client.post("/api/workflows", headers={"Origin": "https://other.test"},
                           json={"graph": graph}).status_code == 403
        saved = client.post("/api/workflows", headers={"Origin": origin},
                            json={"graph": graph}).raise_for_status().json()
        assert client.post("/api/live/speak", headers={"Origin": origin},
                           json={"text": "No provider call"}).status_code == 503
        token = client.cookies["myflow"]
    with TestClient(create_app(url), base_url=origin, cookies={"myflow": token}) as client:
        assert client.get("/api/workflows").json()[0]["id"] == saved["id"]
    with TestClient(create_app(url), base_url=origin) as client:
        assert client.get("/api/workflows").json() == []

    # Keep this test repeatable without clearing the persisted ledger.
    credits = CreditGuard(Store(url))
    ceiling = credits.summary()["estimated_reserved"] + 2
    monkeypatch.setattr(CreditGuard, "configuration", lambda _: (ceiling, 1))
    identifier = uuid4().hex

    def reserve():
        try:
            credits.reserve("offline-test", identifier)
        except HTTPException as error:
            return error.status_code
        return 200

    with ThreadPoolExecutor(max_workers=4) as pool:
        assert sorted(pool.map(lambda _: reserve(), range(4))) == [200, 409, 409, 409]
    reopened = CreditGuard(Store(url))
    reopened.reserve("offline-test", uuid4().hex)
    with pytest.raises(HTTPException) as error:
        reopened.reserve("offline-test", uuid4().hex)
    assert error.value.status_code == 402
