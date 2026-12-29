"""Deterministic Neon-shaped identity provider confined to tests."""
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from cryptography.fernet import Fernet
from fastapi import HTTPException


class FixtureIdentity:
    issuer = "fixture:neon"

    def __init__(self):
        self.users = {}
        self.sessions = {}

    def call(self, operation, payload=None, cookie=None):
        if operation in ("session", "logout"):
            email = self.sessions.get(cookie)
            if operation == "logout":
                self.sessions.pop(cookie, None)
                return {}, None
            if not email:
                raise HTTPException(401, "This session has ended.")
            user = self.users[email]
            return {"user": {key:user[key] for key in ("id","email","emailVerified")},
                    "session": {"userId":user["id"],
                                "expiresAt":(datetime.now(timezone.utc)+timedelta(hours=1)).isoformat()}}, None
        email = payload["email"]
        row = self.users.get(email)
        if operation == "signup":
            if row:
                raise HTTPException(400, "Existing account")
            self.users[email] = {"id":uuid4().hex, "email":email, "emailVerified":False,
                                 "password":payload["password"]}
        elif operation == "signin":
            if not row or row["password"] != payload["password"]:
                raise HTTPException(400, "These details could not be verified.")
            token = uuid4().hex
            self.sessions[token] = email
            return {}, token
        elif operation in ("verify","reset"):
            if not row or payload["otp"] != "123456":
                raise HTTPException(400, "These details could not be verified.")
            if operation == "verify":
                row["emailVerified"] = True
            else:
                row["password"] = payload["password"]
        return {}, None


def settings():
    os.environ["MYFLOW_ENV"] = "development"
    os.environ["MYFLOW_LIVE_ENABLED"] = "0"
    os.environ["MYFLOW_AUTH_ENCRYPTION_KEY"] = Fernet.generate_key().decode()


if __name__ == "__main__":
    import argparse
    import uvicorn
    from myflow.app import create_app
    args = argparse.ArgumentParser()
    args.add_argument("--port",type=int,default=8780)
    args.add_argument("--legacy",action="store_true")
    config=args.parse_args()
    settings()
    uvicorn.run(create_app(f".tools/auth-browser-{config.port}.sqlite",
                           identity_provider=FixtureIdentity(),legacy_test_mode=config.legacy),
                host="127.0.0.1", port=config.port)
