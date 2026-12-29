"""Account allowance and at-most-once dispatch on the existing database transaction lock."""
import hashlib
import hmac
import json
from datetime import datetime, timezone
from math import ceil
from uuid import UUID, uuid4

from fastapi import HTTPException
from fastapi.encoders import jsonable_encoder

LIMIT = 25
WINDOW = 8 * 60 * 60


class MemberCredits:
    def __init__(self, accounts, global_guard):
        self.accounts = accounts
        self.store = accounts.store
        self.guard = global_guard

    def snapshot(self, db, member):
        query = "SELECT activated FROM mf_members WHERE id=?"
        if self.store.postgres:
            query += " FOR UPDATE"
        start = float(db.execute(query, (member,)).fetchone()[0])
        now = self.accounts.now(db)
        if now < start:
            raise HTTPException(503, "Credit clock unavailable.")
        period = int((now - start) // WINDOW)
        used = db.execute("""SELECT count(*) FROM mf_actions WHERE member=? AND period=?
                            AND state<>'released'""", (member, period)).fetchone()[0]
        refill = start + (period+1)*WINDOW
        return period, ceil(refill-now), {
            "remaining": max(0, LIMIT-used), "limit": LIMIT,
            "server_now": datetime.fromtimestamp(now, timezone.utc).isoformat(),
            "next_refill_at": datetime.fromtimestamp(refill, timezone.utc).isoformat(),
        }

    def balance(self, member):
        with self.store.transaction() as db:
            return self.snapshot(db, member)[2]

    def execute(self, member, key, operation, inputs, action):
        try:
            key = str(UUID(key))
        except (ValueError, TypeError, AttributeError):
            raise HTTPException(422, "A valid Idempotency-Key is required.") from None
        canonical = json.dumps([1, operation, inputs], sort_keys=True, ensure_ascii=False, separators=(",", ":"))
        fingerprint = self.accounts.sign(canonical, member)
        global_id = "member:" + uuid4().hex
        with self.store.transaction() as db:
            old = db.execute("SELECT fingerprint,state,result FROM mf_actions WHERE member=? AND id=?",
                             (member, key)).fetchone()
            if old:
                if not hmac.compare_digest(old[0], fingerprint):
                    raise HTTPException(409, "This request key belongs to different inputs.")
                if old[1] in {"succeeded", "released"} and old[2]:
                    return json.loads(self.accounts.cipher.decrypt(old[2].encode()))
                raise HTTPException(409, {"code": old[1], "message": "This request was already submitted."})
            period, seconds, snapshot = self.snapshot(db, member)
            if not snapshot["remaining"]:
                raise HTTPException(429, {"code": "credits_exhausted", **snapshot},
                                    headers={"Retry-After": str(seconds)})
            self.guard.reserve_in(db, operation, global_id)
            db.execute("INSERT INTO mf_actions VALUES(?,?,?,?,?,?,?,?)",
                       (member,key,fingerprint,period,"reserved",None,global_id,self.accounts.now(db)))
        with self.store.transaction() as db:
            claimed = db.execute("""UPDATE mf_actions SET state='running' WHERE member=? AND id=?
                                 AND state='reserved' RETURNING id""", (member,key)).fetchone()
        if not claimed:
            raise HTTPException(409, "This request was already claimed.")
        binding = self.guard.member_dispatch.set(global_id)
        try:
            result = jsonable_encoder(action())
        except HTTPException as error:
            self.finish(member,key,global_id,"review" if error.status_code >= 500 else "released")
            raise
        except Exception:
            self.finish(member,key,global_id,"review")
            raise
        finally:
            self.guard.member_dispatch.reset(binding)
        self.finish(member,key,global_id,"succeeded",result)
        return result

    def finish(self, member, key, global_id, state, result=None):
        with self.store.transaction() as db:
            global_status = db.execute("SELECT status FROM credits WHERE id=?", (global_id,)).fetchone()[0]
            if global_status == "reserved" and state != "review":
                db.execute("UPDATE credits SET amount=0,status='not_dispatched' WHERE id=?", (global_id,))
                if state == "succeeded":
                    state = "released"
            if state == "review" and global_status.isdecimal():
                code = int(global_status)
                if code == 200 or (400 <= code < 500 and code != 408):
                    state = "released"
            if global_status in {"network_error", "dispatching"}:
                state = "review"
            payload = self.accounts.cipher.encrypt(json.dumps(result).encode()).decode() if result is not None else None
            db.execute("""UPDATE mf_actions SET state=?,result=?,updated=? WHERE member=? AND id=?
                          AND state='running'""", (state,payload,self.accounts.now(db),member,key))


def file_fingerprint(content):
    return hashlib.sha256(content).hexdigest()
