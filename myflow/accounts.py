"""Narrow same-origin account boundary for an explicitly configured Neon Auth branch."""
import base64
import hashlib
import hmac
import os
import re
import secrets
from datetime import datetime
from urllib.parse import urlsplit
from uuid import uuid4

import httpx
from cryptography.fernet import Fernet, InvalidToken
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, ValidationError

OPERATIONS = {
    "signup": ("POST", "/sign-up/email"),
    "signin": ("POST", "/sign-in/email"),
    "verify": ("POST", "/email-otp/verify-email"),
    "resend": ("POST", "/email-otp/send-verification-otp"),
    "forgot": ("POST", "/email-otp/request-password-reset"),
    "reset": ("POST", "/email-otp/reset-password"),
    "session": ("GET", "/get-session"),
    "logout": ("POST", "/sign-out"),
}
TOKEN_COOKIE = re.compile(r"(?:__Secure-)?(?:neon-auth|neonauth|better-auth)\.session_token")


class NeonIdentity:
    def __init__(self, url, origin):
        parts = urlsplit(url)
        if (parts.scheme != "https" or not parts.hostname
                or not parts.hostname.endswith(".neon.tech")
                or parts.username or parts.password or parts.port
                or parts.query or parts.fragment or not parts.path.rstrip("/").endswith("/auth")):
            raise ValueError("Configure a branch-specific Neon Auth HTTPS URL")
        self.issuer = url.rstrip("/")
        self.origin = origin

    def call(self, operation, payload=None, cookie=None):
        verb, path = OPERATIONS[operation]
        headers = {"Origin": self.origin}
        if cookie:
            headers["Cookie"] = cookie
        if operation == "session":
            path += "?disableCookieCache=true"
        try:
            with httpx.Client(timeout=8, follow_redirects=False, trust_env=False) as client:
                response = client.request(verb, self.issuer + path, json=payload, headers=headers)
        except httpx.HTTPError:
            raise HTTPException(503, "Sign-in service unavailable. Try again.") from None
        if response.status_code == 429:
            raise HTTPException(429, "Please wait before trying again.")
        if response.status_code >= 500 or response.is_redirect:
            raise HTTPException(503, "Sign-in service unavailable. Try again.")
        if response.is_error:
            if operation in {"signin", "verify", "reset"}:
                try:
                    error = response.json()
                except ValueError:
                    error = None
                code = error.get("code") if isinstance(error, dict) else None
                if operation == "signin" and code == "EMAIL_NOT_VERIFIED":
                    raise HTTPException(403, "Verify your email to continue.")
                if operation in {"verify", "reset"}:
                    if code in {"OTP_EXPIRED", "EXPIRED_OTP"}:
                        raise HTTPException(400, "This code has expired. Request a new code.")
                    if code == "INVALID_OTP":
                        raise HTTPException(400, "That code is incorrect. Check it or request a new one.")
            raise HTTPException(401 if operation == "session" else 400,
                                "This session has ended." if operation == "session"
                                else "These details could not be verified.")
        credential = next((f"{name}={value}" for name, value in response.cookies.items()
                           if TOKEN_COOKIE.fullmatch(name) and value and len(value) < 4096
                           and re.fullmatch(r"[A-Za-z0-9_.%=-]+", value)), None)
        try:
            return response.json() if response.content else None, credential
        except ValueError:
            raise HTTPException(503, "Sign-in service returned an unexpected response.") from None


class AuthInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: str = Field(max_length=254)
    password: str = Field(default="", max_length=128)
    code: str = Field(default="", max_length=12)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


class Accounts:
    def __init__(self, store, secret, production, origin, provider=None):
        self.store = store
        self.secret = secret
        self.cookie = "__Host-myflow-member" if production else "myflow-local-member"
        self.csrf_cookie = "__Host-myflow-csrf" if production else "myflow-local-csrf"
        self.production = production
        self.origin = origin
        key = os.getenv("MYFLOW_AUTH_ENCRYPTION_KEY")
        url = os.getenv("MYFLOW_NEON_AUTH_URL")
        self.provider = provider
        if production and provider is not None:
            raise RuntimeError("Production does not accept injected identity providers")
        if url and key and origin and os.getenv("MYFLOW_NEON_AUTH_CONTRACT_VERIFIED") == "1" and provider is None:
            self.provider = NeonIdentity(url, origin)
        self.cipher = Fernet(key.encode()) if key else None
        if production and not self.cipher:
            self.provider = None

    def now(self, db):
        query = ("SELECT extract(epoch from clock_timestamp())" if self.store.postgres
                 else "SELECT (julianday('now') - 2440587.5) * 86400")
        return float(db.execute(query).fetchone()[0])

    def sign(self, token, binding=""):
        return hmac.new(self.secret, (token + ":" + binding).encode(), hashlib.sha256).hexdigest()

    def origin_for(self, request):
        return self.origin or str(request.base_url).rstrip("/")

    def csrf(self, request):
        raw = request.cookies.get(self.cookie, "")
        old = request.cookies.get(self.csrf_cookie, "")
        previous, _, signature = old.partition(".")
        if raw:
            # The same signed-in session can safely open multiple tabs at once.
            value = base64.urlsafe_b64encode(bytes.fromhex(self.sign("csrf",raw))).decode().rstrip("=")
        elif (re.fullmatch(r"[A-Za-z0-9_-]{43}", previous) and
              hmac.compare_digest(signature, self.sign(previous, raw))):
            value = previous
        else:
            value = secrets.token_urlsafe(32)
        token = value + "." + self.sign(value, raw)
        response = JSONResponse({"csrf": token})
        self.set_cookie(response, self.csrf_cookie, token, max_age=3600)
        return response

    def set_cookie(self, response, name, value, *, max_age):
        response.set_cookie(name, value, path="/", max_age=max_age, secure=self.production,
                            httponly=True, samesite="lax")

    def check_csrf(self, request):
        token = request.headers.get("X-MyFlow-CSRF", "")
        value, _, signature = token.partition(".")
        if (request.headers.get("Origin") != self.origin_for(request)
                or not re.fullmatch(r"[A-Za-z0-9_-]{43}", value)
                or not re.fullmatch(r"[a-f0-9]{64}", signature)
                or not hmac.compare_digest(token, request.cookies.get(self.csrf_cookie, ""))
                or not hmac.compare_digest(signature, self.sign(value, request.cookies.get(self.cookie, "")))):
            raise HTTPException(403, "Refresh this page and try again.")

    def require_provider(self):
        if self.provider is None or self.cipher is None:
            raise HTTPException(503, "Sign-in is temporarily unavailable. The homepage examples are still available.")
        return self.provider

    def read_provider_session(self, cookie):
        payload, rotated = self.require_provider().call("session", cookie=cookie)
        if not isinstance(payload, dict):
            raise HTTPException(401, "This session has ended.")
        user, session = payload.get("user"), payload.get("session")
        if not isinstance(user, dict) or not isinstance(session, dict):
            raise HTTPException(401, "This session has ended.")
        subject, email = user.get("id"), user.get("email")
        if (not isinstance(subject, str) or not subject or len(subject) > 255
                or session.get("userId") != subject or not isinstance(email, str) or len(email) > 254):
            raise HTTPException(401, "This session has ended.")
        if user.get("emailVerified") is not True:
            raise HTTPException(403, "Verify your email to continue.")
        try:
            expiry = datetime.fromisoformat(session["expiresAt"].replace("Z", "+00:00"))
            if expiry.tzinfo is None:
                raise ValueError
        except (KeyError, AttributeError, ValueError):
            raise HTTPException(401, "This session has ended.") from None
        return subject, email.lower(), expiry.timestamp(), rotated or cookie

    def activate(self, request, credential):
        subject, email, expiry, credential = self.read_provider_session(credential)
        raw = secrets.token_urlsafe(32)
        provider = self.require_provider()
        with self.store.transaction() as db:
            now = self.now(db)
            if expiry <= now:
                raise HTTPException(401, "This session has ended.")
            initial = "member:" + uuid4().hex
            db.execute("""INSERT INTO mf_members (id,issuer,subject,email,activated,toured) VALUES(?,?,?,?,?,0)
                          ON CONFLICT (issuer,subject) DO NOTHING""", (initial, provider.issuer, subject, email, now))
            member = db.execute("SELECT id FROM mf_members WHERE issuer=? AND subject=?",
                                (provider.issuer, subject)).fetchone()[0]
            db.execute("UPDATE mf_members SET email=? WHERE id=?", (email, member))
            db.execute("DELETE FROM mf_sessions WHERE expiry<=?", (now,))
            old = request.cookies.get(self.cookie)
            if old:
                db.execute("DELETE FROM mf_sessions WHERE token=?", (digest(old),))
            expiry = min(expiry, now + 86400)
            db.execute("INSERT INTO mf_sessions VALUES(?,?,?,?)",
                       (digest(raw), member, expiry, self.cipher.encrypt(credential.encode()).decode()))
        response = JSONResponse({"authenticated": True})
        self.set_cookie(response, self.cookie, raw, max_age=int(expiry - now))
        return response

    def current(self, request):
        raw = request.cookies.get(self.cookie)
        if not raw or not re.fullmatch(r"[A-Za-z0-9_-]{43}", raw):
            raise HTTPException(401, "Sign in to open the workspace.")
        key = digest(raw)
        with self.store.transaction() as db:
            row = db.execute("""SELECT s.member,s.expiry,s.credential,m.issuer,m.subject,m.email,m.toured
                                FROM mf_sessions s JOIN mf_members m ON m.id=s.member WHERE s.token=?""",
                             (key,)).fetchone()
            if not row or row["expiry"] <= self.now(db):
                raise HTTPException(401, "This session has ended.")
        try:
            provider = self.require_provider()
            if row["issuer"] != provider.issuer:
                raise HTTPException(401, "This session has ended.")
            credential = self.cipher.decrypt(row["credential"].encode()).decode()
        except (InvalidToken, UnicodeError):
            raise HTTPException(401, "This session has ended.") from None
        subject, email, expiry, rotated = self.read_provider_session(credential)
        with self.store.transaction() as db:
            now = self.now(db)
            if subject != row["subject"] or expiry <= now:
                raise HTTPException(401, "This session has ended.")
            if not db.execute("SELECT 1 FROM mf_sessions WHERE token=?", (key,)).fetchone():
                raise HTTPException(401, "This session has ended.")
            if rotated != credential or expiry < row["expiry"]:
                db.execute("UPDATE mf_sessions SET credential=?,expiry=? WHERE token=? AND credential=?",
                           (self.cipher.encrypt(rotated.encode()).decode(), min(expiry,row["expiry"]), key,row["credential"]))
        return {"id": row["member"], "email": email, "tour_completed": bool(row["toured"])}

    def throttle(self, request, operation, email):
        with self.store.transaction() as db:
            now = self.now(db)
            db.execute("DELETE FROM mf_auth_limits WHERE expires<=?", (now,))
            ip = request.client.host if request.client else "unknown"
            group = "email" if operation in {"signup", "resend", "forgot"} else operation
            for scope, cap in (("ip:" + ip, 24), ("account:" + email, 5)):
                key = self.sign(group, scope)
                row = db.execute("SELECT count FROM mf_auth_limits WHERE id=?", (key,)).fetchone()
                if row and row[0] >= cap:
                    raise HTTPException(429, "Please wait before trying again.")
                db.execute("""INSERT INTO mf_auth_limits VALUES(?,?,1)
                              ON CONFLICT(id) DO UPDATE SET count=mf_auth_limits.count+1""", (key, now+600))
            if operation in {"signup", "resend", "forgot"}:
                key = self.sign("cooldown", email)
                if db.execute("SELECT 1 FROM mf_auth_limits WHERE id=?", (key,)).fetchone():
                    raise HTTPException(429, "Please wait one minute before requesting another code.",
                                        headers={"Retry-After": "60"})
                db.execute("INSERT INTO mf_auth_limits VALUES(?,?,1)", (key, now+60))

    def form(self, request, operation, body):
        if operation not in {"signup", "signin", "verify", "resend", "forgot", "reset"}:
            raise HTTPException(404, "Unknown sign-in action.")
        try:
            data = AuthInput.model_validate(body)
            email = data.email.strip().lower()
            if not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
                raise ValueError
            if operation in {"signin", "signup", "reset"} and not 8 <= len(data.password) <= 128:
                raise ValueError
            if operation in {"verify", "reset"} and not re.fullmatch(r"[0-9]{6}", data.code):
                raise ValueError
        except (ValidationError, ValueError):
            raise HTTPException(422, "Check the email, password or six-digit code.") from None
        provider = self.require_provider()
        self.throttle(request, operation, email)
        payload = {"email": email}
        if operation in {"signin", "signup", "reset"}:
            payload["password"] = data.password
        if operation == "signup":
            payload["name"] = email.split("@")[0][:80]
        if operation in {"verify", "reset"}:
            payload["otp"] = data.code
        if operation == "resend":
            payload["type"] = "email-verification"
        try:
            info, credential = provider.call(operation, payload)
        except HTTPException as error:
            if operation in {"signup", "resend", "forgot"} and error.status_code == 400:
                return JSONResponse({"authenticated": False})
            raise
        if operation == "reset":
            with self.store.transaction() as db:
                db.execute("DELETE FROM mf_sessions WHERE member IN (SELECT id FROM mf_members WHERE issuer=? AND email=?)",
                           (provider.issuer, email))
        if operation in {"signin", "verify"} and credential:
            return self.activate(request, credential)
        if operation == "signin":
            user = info.get("user") if isinstance(info, dict) else None
            if isinstance(user, dict) and user.get("emailVerified") is False:
                raise HTTPException(403, "Verify your email to continue.")
            raise HTTPException(503, "Sign-in succeeded but the provider session could not be opened. Try again.")
        return JSONResponse({"authenticated": False})

    def logout(self, request):
        raw = request.cookies.get(self.cookie, "")
        with self.store.transaction() as db:
            row = db.execute("SELECT credential FROM mf_sessions WHERE token=?", (digest(raw),)).fetchone()
            db.execute("DELETE FROM mf_sessions WHERE token=?", (digest(raw),))
        if row and self.provider and self.cipher:
            for attempt in range(2):
                try:
                    self.provider.call("logout", cookie=self.cipher.decrypt(row[0].encode()).decode())
                    break
                except InvalidToken:
                    break
                except HTTPException as error:
                    if error.status_code != 503 or attempt:
                        break
        response = JSONResponse({"signed_out": True})
        self.set_cookie(response, self.cookie, "", max_age=0)
        self.set_cookie(response, self.csrf_cookie, "", max_age=0)
        return response
