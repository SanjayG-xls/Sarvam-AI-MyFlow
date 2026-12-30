from datetime import datetime, timedelta, timezone
import time

from fastapi import HTTPException
import pytest

from myflow.ai import CreditGuard
from myflow.provider_budget import reconcile
from myflow.store import Store


def test_checkpoint_preserves_reserve_and_outstanding_spend(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_CREDIT_PHASE", "production")
    store = Store(tmp_path / "budget.sqlite")
    guard = CreditGuard(store)
    with store.transaction() as db:
        db.execute("INSERT INTO credits VALUES(?,?,?,?,?,?)",
                   ("settled","fixture",50,"200",time.time()-10,"{}"))
        db.execute("INSERT INTO credits VALUES(?,?,?,?,?,?)",
                   ("pending","fixture",20,"dispatching",time.time()-10,"{}"))
    now = datetime.now(timezone.utc)
    with pytest.raises(ValueError):
        reconcile(store,400,51,10,now,[])
    with pytest.raises(ValueError):
        reconcile(store,400,50,10,now,["pending"])
    reconcile(store,400,50,10,now,["settled"])
    for i in range(3):
        guard.reserve("fixture",str(i))
    with pytest.raises(HTTPException) as rejected:
        CreditGuard(Store(store.path)).reserve("fixture","over")
    assert rejected.value.status_code == 402
    guard.settle("0",402,{})
    next_check = now + timedelta(microseconds=1)
    if next_check < datetime.now(timezone.utc):
        reconcile(store,450,100,10,next_check,[])
    with pytest.raises(HTTPException) as frozen:
        guard.reserve("fixture","blocked-after-provider-402")
    assert frozen.value.status_code == 402

@pytest.mark.parametrize("age", [60,3600,28800,86340,86400,86460,172800,259200,
                                  604800,1209600,2592000,7776000])
def test_budget_survives_age_and_reconnection(tmp_path, monkeypatch, age):
    monkeypatch.setenv("MYFLOW_CREDIT_PHASE", "production")
    store = Store(tmp_path / "aged.sqlite")
    observed = datetime.now(timezone.utc)
    reconcile(store, 450, 100, 10, observed, [])
    CreditGuard(store).reserve("fixture", "first")
    monkeypatch.setattr("myflow.ai.time.time", lambda: observed.timestamp() + age)
    restarted = CreditGuard(Store(store.path))
    with restarted.store.transaction() as db:
        assert restarted.available_in(db) == (90, 10)


def test_production_fails_closed_without_valid_checkpoint(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_CREDIT_PHASE", "production")
    store = Store(tmp_path / "missing.sqlite")
    guard = CreditGuard(store)
    with pytest.raises(HTTPException, match="awaiting verification"):
        guard.reserve("fixture","missing")
    future = datetime.now(timezone.utc) + timedelta(hours=1)
    with pytest.raises(ValueError):
        reconcile(store,450,100,10,future,[])
    with store.transaction() as db:
        db.execute("INSERT INTO provider_budget VALUES(?,?,?,?,?)",
                   ("future",future.timestamp(),450,100,10))
    with pytest.raises(HTTPException, match="budget is unavailable"):
        guard.reserve("fixture","future")


def test_provider_denial_requires_reconciliation(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_CREDIT_PHASE", "production")
    store = Store(tmp_path / "denial.sqlite")
    guard = CreditGuard(store)
    reconcile(store,450,100,10,datetime.now(timezone.utc),[])
    guard.reserve("fixture","denied")
    guard.settle("denied",402,{})
    with pytest.raises(HTTPException) as error:
        guard.reserve("fixture","blocked")
    assert error.value.status_code == 402
    reconcile(store,450,100,10,datetime.now(timezone.utc),["denied"])
    guard.reserve("fixture","restored")


def test_production_budget_with_postgres_row_adapter(tmp_path, monkeypatch):
    from myflow.store import IndexedRow

    monkeypatch.setenv("MYFLOW_CREDIT_PHASE", "production")
    store = Store(tmp_path / "postgres-row-shape.sqlite")
    reconcile(store, 1039, 689, 5, datetime.now(timezone.utc), [])
    with store.transaction() as db:
        db.execute("INSERT INTO credits VALUES(?,?,?,?,?,?)",
                   ("history","fixture",346,"200",time.time()-10,"{}"))
        # Exercise the exact dict-style rows returned by the production adapter.
        class CursorAdapter:
            def execute(self, sql, params=()):
                cursor = db.execute(sql, params)
                class Rows:
                    def __iter__(self):
                        return (IndexedRow(dict(row)) for row in cursor)
                    def fetchone(self):
                        row = cursor.fetchone()
                        return IndexedRow(dict(row)) if row is not None else None
                return Rows()
        assert CreditGuard(store).available_in(CursorAdapter()) == (343, 5)
