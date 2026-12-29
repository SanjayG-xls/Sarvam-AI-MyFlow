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
