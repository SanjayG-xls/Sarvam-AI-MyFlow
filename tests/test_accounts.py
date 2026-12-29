from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4
import os

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from auth_fixture import FixtureIdentity
from myflow.app import create_app
from myflow.ai import CreditGuard
from myflow.store import Store

ORIGIN = "http://testserver"


@pytest.fixture
def auth(monkeypatch,tmp_path):
    for name,value in {
        "MYFLOW_ENV":"development","MYFLOW_LIVE_ENABLED":"1",
        "MYFLOW_AUTH_ENCRYPTION_KEY":Fernet.generate_key().decode(),
        "MYFLOW_LIVE_TOKEN":"fixture","SARVAM_API_KEY":"fixture",
        "MYFLOW_ACTION_CAP":"1","MYFLOW_VERIFIED_BALANCE":"1099","MYFLOW_VERIFIED_AT":"test",
        "MYFLOW_CREDIT_PHASE":"smoke",
    }.items():
        monkeypatch.setenv(name,value)
    identity=FixtureIdentity()
    calls=[]
    def fake(request):
        calls.append(request.url.path)
        if b"timeout" in request.content:
            raise httpx.ReadTimeout("fake timeout")
        if b"rejected" in request.content:
            return httpx.Response(400)
        return httpx.Response(200,json={"audios":["fixture-audio"]})
    db=os.getenv("MYFLOW_AUTH_TEST_DATABASE") or tmp_path/"accounts.sqlite"
    app=create_app(db,identity_provider=identity,sarvam_transport=httpx.MockTransport(fake))
    ceiling = CreditGuard(Store(db)).summary()["estimated_reserved"] + 50
    monkeypatch.setattr(CreditGuard, "configuration", lambda _: (ceiling, 1))
    return db,identity,calls,app


def post(client,path,data,key=None):
    csrf=client.get("/api/auth/csrf").json()["csrf"]
    headers={"Origin":ORIGIN,"X-MyFlow-CSRF":csrf}
    if key:
        headers["Idempotency-Key"]=key
    return client.post(path,headers=headers,json=data)


def activate(client,email):
    assert post(client,"/api/auth/signup",{"email":email,"password":"test-pass"}).is_success
    assert post(client,"/api/auth/signin",{"email":email,"password":"test-pass"}).status_code==403
    assert post(client,"/api/auth/verify",{"email":email,"code":"111111"}).status_code==400
    assert post(client,"/api/auth/verify",{"email":email,"code":"123456"}).is_success
    assert post(client,"/api/auth/signin",{"email":email,"password":"test-pass"}).json()["authenticated"]


def test_session_owner_csrf_revocation_and_restart(auth):
    db,provider,calls,app=auth
    with TestClient(app) as first:
        assert first.get("/api/me").status_code==401
        assert first.post("/api/auth/signup",json={}).status_code==403
        addr=f"{uuid4().hex}@example.test"
        activate(first,addr)
        member=first.get("/api/me").json()["id"]
        assert first.get("/auth",follow_redirects=False).headers["location"]=="/app"
        assert first.get("/app").headers["cache-control"]=="no-store"
        assert first.get("/api/credits").json()["remaining"]==25
        cookie=first.cookies.get("myflow-local-member")
        graph=first.get("/api/templates").json()[0]
        assert post(first,"/api/workflows",{"graph":graph,"publish":False}).is_success
        with TestClient(create_app(db,identity_provider=provider),cookies={"myflow-local-member":cookie}) as restarted:
            assert restarted.get("/api/me").json()["id"]==member
            assert len(restarted.get("/api/workflows").json())==1
        assert post(first,"/api/auth/logout",{}).is_success
        assert first.get("/api/me").status_code==401
        activate(first,f"{uuid4().hex}@example.test")
        assert first.get("/api/workflows").json()==[]
        assert first.get("/api/me").json()["id"]!=member
        provider.sessions.clear()
        assert first.get("/api/me").status_code==401
    assert not calls


def test_concurrent_credits_and_deduplication(auth):
    _,_,calls,app=auth
    with TestClient(app) as principal:
        activate(principal,f"{uuid4().hex}@example.test")
        cookies=dict(principal.cookies)
        csrf=principal.get("/api/auth/csrf").json()["csrf"]
        cookies=dict(principal.cookies)
        def action(payload):
            key,label=payload
            with TestClient(app,cookies=cookies) as client:
                return client.post("/api/live/speak",json={"text":label,"language":"hi-IN"},
                                   headers={"Origin":ORIGIN,"X-MyFlow-CSRF":csrf,"Idempotency-Key":key})
        shared=str(uuid4())
        with ThreadPoolExecutor(max_workers=10) as pool:
            duplicates=list(pool.map(action,[(shared,"same")] * 10))
        assert len(calls)==1
        assert all(r.status_code in (200,409,429) for r in duplicates)
        # Reset only the fixture rate bucket to isolate the account allowance race.
        with Store(auth[0]).transaction() as connection:
            connection.execute("DELETE FROM live_requests")
        assert action((shared,"mismatch")).status_code==409
        with Store(auth[0]).transaction() as connection:
            connection.execute("DELETE FROM live_requests")
        # Test quota independently of the separate production 8/min abuse limit.
        with ThreadPoolExecutor(max_workers=10) as pool:
            for wave in range(5):
                with Store(auth[0]).transaction() as connection:
                    connection.execute("DELETE FROM live_requests")
                list(pool.map(action,[(str(uuid4()),f"sample {wave}-{i}") for i in range(8)]))
        assert len(calls)==25
        assert principal.get("/api/credits").json()["remaining"]==0
        with Store(auth[0]).transaction() as connection:
            connection.execute("DELETE FROM live_requests")
        denied=action((str(uuid4()),"over limit"))
        assert denied.status_code==429 and denied.json()["detail"]["code"]=="credits_exhausted"
        assert "retry-after" in denied.headers

def test_atomic_quota_boundary_and_parallel_intents(auth, monkeypatch):
    from datetime import datetime, timezone

    from myflow.accounts import Accounts
    from myflow.ai import CreditGuard
    from myflow.member_credits import MemberCredits, WINDOW

    db,provider,_,app=auth
    store=Store(db)
    with TestClient(app) as principal:
        activate(principal,f"{uuid4().hex}@example.test")
        member=principal.get("/api/me").json()["id"]

    with store.transaction() as connection:
        anchor=float(connection.execute("SELECT activated FROM mf_members WHERE id=?",(member,)).fetchone()[0])
    clock=[anchor+WINDOW-1]
    guard=CreditGuard(store)
    monkeypatch.setattr(guard,"configuration",lambda: (1000,1))
    accounts=Accounts(store,b"fixture digest key for member quota",False,ORIGIN,provider)
    monkeypatch.setattr(accounts,"now",lambda _: clock[0])
    service=MemberCredits(accounts,guard)
    seen=[]

    def call(key):
        from fastapi import HTTPException

        def dispatch():
            guard.reserve("fixture","provider-id")
            seen.append(key)
            guard.settle("provider-id",200,{})
            return {"complete":True}
        try:
            service.execute(member,key,"fixture",{"key":key},dispatch)
            return 200
        except HTTPException as error:
            return error.status_code

    with ThreadPoolExecutor(max_workers=16) as pool:
        outcomes=list(pool.map(call,[str(uuid4()) for _ in range(40)]))
    assert outcomes.count(200)==25 and outcomes.count(429)==15 and len(seen)==25
    assert service.balance(member)["remaining"]==0
    clock[0]=anchor+WINDOW
    balance=service.balance(member)
    assert balance["remaining"]==25
    assert datetime.fromisoformat(balance["next_refill_at"]).astimezone(timezone.utc).timestamp()==pytest.approx(anchor+2*WINDOW)
    clock[0]=anchor+9*WINDOW+1
    assert service.balance(member)["remaining"]==25


def test_definitive_failure_refunds_but_network_uncertainty_holds(auth):
    db,_,calls,app=auth
    with TestClient(app) as client:
        activate(client,f"{uuid4().hex}@example.test")
        rejected=post(client,"/api/live/speak",{"text":"rejected","language":"hi-IN"},str(uuid4()))
        assert rejected.status_code==502
        assert client.get("/api/credits").json()["remaining"]==25
        key=str(uuid4())
        timeout=post(client,"/api/live/speak",{"text":"timeout","language":"hi-IN"},key)
        assert timeout.status_code==502
        assert client.get("/api/credits").json()["remaining"]==24
        retry=post(client,"/api/live/speak",{"text":"timeout","language":"hi-IN"},key)
        assert retry.status_code==409 and retry.json()["detail"]["code"]=="review"
        assert len(calls)==2

def test_recovery_revokes_other_device_and_does_not_reset_credits(auth):
    _,provider,calls,app=auth
    address=f"{uuid4().hex}@example.test"
    with TestClient(app) as first, TestClient(app) as second:
        activate(first,address)
        assert post(first,"/api/auth/resend",{"email":address}).status_code==429
        assert post(second,"/api/auth/signin",{"email":address,"password":"bad-pass"}).status_code==400
        assert post(second,"/api/auth/signin",{"email":address,"password":"test-pass"}).is_success
        assert post(first,"/api/live/speak",{"text":"one credit","language":"hi-IN"},str(uuid4())).is_success
        assert second.get("/api/credits").json()["remaining"]==24
        assert post(first,"/api/auth/reset",{"email":address,"password":"new-passphrase","code":"123456"}).is_success
        assert first.get("/api/me").status_code==401
        assert second.get("/api/me").status_code==401
        assert post(second,"/api/auth/signin",{"email":address,"password":"new-passphrase"}).is_success
        assert second.get("/api/credits").json()["remaining"]==24
        assert len(calls)==1

def test_neon_adapter_accepts_managed_session_cookie(monkeypatch):
    from myflow.accounts import NeonIdentity

    original_client = httpx.Client
    def send(request):
        if request.url.path.endswith("/sign-in/email"):
            return httpx.Response(
                200, json={"user":{"emailVerified":True}},
                headers={"Set-Cookie":"__Secure-neon-auth.session_token=local.fixture; Secure; HttpOnly"},
            )
        assert request.headers["cookie"] == "__Secure-neon-auth.session_token=local.fixture"
        return httpx.Response(200, json={"user":{"emailVerified":True}})
    def factory(**kwargs):
        return original_client(transport=httpx.MockTransport(send), **kwargs)
    monkeypatch.setattr(httpx,"Client",factory)
    provider = NeonIdentity("https://fixture.neon.tech/neondb/auth",ORIGIN)
    _, cookie = provider.call("signin", {"email":"test@example.test"})
    result, _ = provider.call("session", cookie=cookie)
    assert result["user"]["emailVerified"] is True
