import hashlib
import hmac
import os
import re
import secrets
import sqlite3
import time
from pathlib import Path
from typing import Annotated, Literal
from uuid import uuid4
from urllib.parse import urlsplit

from dotenv import load_dotenv
from fastapi import Depends, FastAPI, File, Form, Header, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from starlette.concurrency import run_in_threadpool

from .accounts import Accounts
from .member_credits import MemberCredits, file_fingerprint
from fastapi.staticfiles import StaticFiles
from pydantic import Field
from psycopg import OperationalError as PostgresUnavailable

from .ai import CreditGuard, Sarvam
from .documents import normalize_pdf, parse_document
from .languages import Language
from .schema import Compilation, Graph, Strict
from .store import Store
from .templates import TEMPLATES

load_dotenv()


class Save(Strict):
    graph: Graph
    id: str | None = None
    revision: int = Field(default=0, ge=0)
    publish: bool = False


class Run(Strict):
    graph: Graph
    request: str = Field(min_length=1, max_length=500)
    request_id: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9-]{1,64}$")
    score: float | None = Field(default=None, ge=0, le=100)


class Instruction(Strict):
    text: str = Field(min_length=1, max_length=3000)
    graph: Graph | None = None


class Speech(Strict):
    text: str = Field(min_length=1, max_length=180)
    language: Language = "hi-IN"


class LabelTranslation(Strict):
    label: str = Field(min_length=1, max_length=100)
    target: Literal["ta-IN", "hi-IN", "te-IN", "bn-IN", "kn-IN", "ml-IN",
                    "mr-IN", "gu-IN", "pa-IN", "od-IN"]


class Decision(Strict):
    choice: Literal["yes", "no", "cancel"]


def exam_workflow(instruction):
    english = (re.search(r"\b(?:exam\w*|test scores?)\b", instruction, re.I)
               and re.search(r"\bpass\s*[-/– ]\s*fail\b", instruction, re.I))
    bengali = re.search(r"পরীক্ষা[^।\n]*পাস\s*[-/– ]\s*ফেল", instruction)
    if not (english or bengali):
        return None
    answer = instruction.rsplit("My answer:", 1)[-1].strip()
    percentages = re.findall(r"(?<![\d.-])(\d{1,3}(?:\.\d+)?)\s*(?:%|percent\b|শতাংশ)", answer, re.I)
    if not percentages and "My answer:" in instruction and re.fullmatch(r"\d{1,3}(?:\.\d+)?", answer):
        percentages = [answer]
    if not percentages or float(percentages[-1]) > 100:
        return Compilation(status="needs_clarification",
                           questions=["পাস করতে কত শতাংশ নম্বর প্রয়োজন?" if bengali else
                                      "What score percentage is required to pass? Enter a percentage."],
                           summary="Set the examination pass threshold.")
    threshold = float(percentages[-1])
    graph = Graph.model_validate({
        "title": "Examination pass/fail",
        "nodes": [
            {"id": "score", "kind": "form", "label": "Score entered", "detail": "Enter a percentage"},
            {"id": "check", "kind": "score_check", "label": f"Score at least {threshold:g}%?",
             "threshold": threshold},
            {"id": "pass", "kind": "record", "label": "Pass"},
            {"id": "fail", "kind": "record", "label": "Fail"},
        ],
        "edges": [
            {"source": "score", "target": "check"},
            {"source": "check", "target": "pass", "branch": "yes"},
            {"source": "check", "target": "fail", "branch": "no"},
        ],
    })
    return Compilation(status="ready", graph=graph,
                       summary=f"Built locally from the examination template. Scores of {threshold:g}% or higher pass.")


def create_app(db_path=None, *, identity_provider=None, legacy_test_mode=False, sarvam_transport=None):
    app = FastAPI(title="MyFlow", docs_url=None, redoc_url=None, openapi_url=None)
    production = os.getenv("MYFLOW_ENV") == "production"
    database = db_path or os.getenv("DATABASE_URL") or os.getenv("MYFLOW_DB", "data/myflow.sqlite")
    public_origin = (os.getenv("MYFLOW_PUBLIC_ORIGIN") or os.getenv("RENDER_EXTERNAL_URL", "")).rstrip("/")
    if production:
        origin = urlsplit(public_origin)
        if (origin.scheme != "https" or not origin.hostname or origin.path or origin.query
                or origin.fragment or origin.username or origin.password):
            raise RuntimeError("Production requires an exact HTTPS public origin")
        if not str(database).startswith(("postgresql://", "postgres://")):
            raise RuntimeError("Production requires durable PostgreSQL storage")
        if os.getenv("MYFLOW_LIVE_ENABLED") not in {"0", "1"}:
            raise RuntimeError("Explicitly configure production live AI access")
    if production and (legacy_test_mode or sarvam_transport is not None):
        raise RuntimeError("Guest test mode is unavailable in production")
    store = Store(database)
    store.migrate_accounts()
    with store.transaction() as db:
        db.execute("INSERT INTO session_keys VALUES (1, ?) ON CONFLICT (id) DO NOTHING", (secrets.token_bytes(32),))
        session_key = db.execute("SELECT secret FROM session_keys WHERE id=1").fetchone()[0]

    def sign_session(owner, issued):
        payload = f"{owner}.{issued}"
        signature = hmac.new(session_key, payload.encode("ascii"), hashlib.sha256).hexdigest()
        return f"{payload}.{signature}"
    guard = CreditGuard(store)
    sarvam = Sarvam(guard, transport=sarvam_transport)
    accounts = Accounts(store, session_key, production, public_origin, identity_provider)
    member_credits = MemberCredits(accounts, guard)

    def local_reviewer(request: Request):
        return (
            not production and os.getenv("MYFLOW_LOCAL_REVIEWER") == "1"
            and request.client is not None
            and request.client.host in {"127.0.0.1", "::1"}
            and request.url.hostname in {"127.0.0.1", "::1", "localhost"}
        )

    def reviewer_token(request: Request, x_myflow_token: Annotated[str, Header()] = ""):
        if local_reviewer(request):
            return os.getenv("MYFLOW_LIVE_TOKEN", "")
        return x_myflow_token

    def limited_reviewer(request: Request, token: Annotated[str, Depends(reviewer_token)]):
        if not legacy_test_mode:
            token = os.getenv("MYFLOW_LIVE_TOKEN", "")
        if production and os.getenv("MYFLOW_CREDIT_PHASE") != "production":
            raise HTTPException(503, "Live AI production budget is unavailable")
        sarvam.authorize(token)
        now = int(time.time()) // 60
        with store.transaction() as db:
            db.execute("DELETE FROM live_requests WHERE minute < ?", (now - 1,))
            for scope, cap in (("global", 20), (request.state.owner, 8)):
                count = db.execute("SELECT count FROM live_requests WHERE minute=? AND scope=?",
                                   (now, scope)).fetchone()
                if count and count[0] >= cap:
                    raise HTTPException(429, "Live request limit reached. Try again next minute.",
                                        headers={"Retry-After": str(60 - int(time.time()) % 60)})
                db.execute("""INSERT INTO live_requests VALUES (?, ?, 1)
                              ON CONFLICT (minute, scope) DO UPDATE SET count=live_requests.count+1""", (now, scope))
        return token

    web = Path(__file__).parent / "web"
    workspace = web.parent / "workspace.html"
    builder_query_keys = ("workflow", "workflow_id", "run", "approval", "code", "state")
    homepage_paths = {"/", "/brand.svg", "/mosaic/mosaic.js", "/mosaic/mosaic.css", "/mosaic/cursors.css", "/mosaic/paper.js"}

    @app.middleware("http")
    async def protect(request: Request, call_next):
        origin = request.headers.get("origin")
        allowed_origins = (public_origin,) if production else (
            f"http://{request.headers.get('host')}", f"https://{request.headers.get('host')}",
        )
        if ((origin and origin not in allowed_origins)
                or (production and request.method == "POST" and origin != public_origin)):
            return JSONResponse({"detail": "Origin denied"}, 403)
        if request.method == "POST":
            size = request.headers.get("content-length", "")
            if not size.isdecimal() or int(size) > 2_200_000:
                return JSONResponse({"detail": "Request exceeds upload limits"}, 413)
        path = request.url.path
        builder = path in {"/app", "/app/", "/index.html"} or (
            path == "/" and any(key in request.query_params for key in builder_query_keys)
        )
        private_api = path.startswith("/api/") and not (
            path.startswith("/api/auth/") or path == "/api/health"
        )
        homepage = not builder and not private_api
        try:
            if legacy_test_mode and (builder or private_api):
                response = await session_response(request, call_next)
            elif builder or private_api:
                account = await run_in_threadpool(accounts.current, request)
                request.state.member = account
                request.state.owner = account["id"]
                if request.method == "POST":
                    accounts.check_csrf(request)
                response = await call_next(request)
            else:
                response = await call_next(request)
        except HTTPException as error:
            if builder and error.status_code in (401,403):
                response = RedirectResponse("/auth?reason=expired" if request.cookies.get(accounts.cookie) and error.status_code == 401 else "/auth", status_code=303)
            elif builder:
                response = FileResponse(web / "auth/index.html", status_code=503)
            else:
                response = JSONResponse({"detail": error.detail}, error.status_code, headers=error.headers)
        except (sqlite3.OperationalError, PostgresUnavailable):
            response = (FileResponse(web / "auth/index.html", status_code=503) if builder
                        else JSONResponse({"detail":"Workspace storage is temporarily unavailable."}, 503))
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = (
            "microphone=(), camera=(), geolocation=()" if homepage
            else "microphone=(self), camera=(), geolocation=()"
        )
        if production:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; "
            "media-src 'self' data: blob:; frame-ancestors 'none'; object-src 'none'"
        )
        if builder or path == "/auth" or path.startswith("/api"):
            response.headers["Cache-Control"] = "no-store"
        return response

    async def session_response(request, call_next):
        cookie = request.cookies.get("myflow", "")
        now = int(time.time())
        match = re.fullmatch(r"([a-f0-9]{32})\.([0-9]{1,12})\.[a-f0-9]{64}", cookie)
        fresh = True
        owner = None
        if match:
            owner, issued = match.groups()
            fresh = not (0 <= now - int(issued) < 86400
                         and hmac.compare_digest(cookie, sign_session(owner, issued)))
        request.state.owner = uuid4().hex if fresh else owner
        response = await call_next(request)
        if fresh:
            response.set_cookie("myflow", sign_session(request.state.owner, now), httponly=True, samesite="strict",
                                secure=production or os.getenv("MYFLOW_SECURE_COOKIE") == "1", max_age=86400)
        return response

    @app.api_route("/", methods=["GET", "HEAD"])
    def homepage(request: Request):
        legacy = any(key in request.query_params for key in builder_query_keys)
        return FileResponse(workspace if legacy else web / "home/index.html")

    @app.api_route("/index.html", methods=["GET", "HEAD"])
    @app.api_route("/app", methods=["GET", "HEAD"])
    @app.api_route("/app/", methods=["GET", "HEAD"])
    def builder():
        return FileResponse(workspace)

    @app.get("/auth")
    def auth_page(request: Request):
        try:
            accounts.current(request)
        except HTTPException:
            return FileResponse(web / "auth/index.html")
        return RedirectResponse("/app", status_code=303)

    @app.get("/api/auth/csrf")
    def auth_csrf(request: Request):
        return accounts.csrf(request)

    @app.post("/api/auth/logout")
    def auth_logout(request: Request):
        accounts.check_csrf(request)
        return accounts.logout(request)

    @app.post("/api/auth/{operation}")
    async def auth_action(request: Request, operation: str):
        accounts.check_csrf(request)
        if int(request.headers.get("content-length", "0")) > 4096:
            raise HTTPException(413, "Sign-in request is too large.")
        try:
            body = await request.json()
        except (ValueError, UnicodeError):
            raise HTTPException(400, "Invalid sign-in request.") from None
        return await run_in_threadpool(accounts.form, request, operation, body)

    @app.get("/api/me")
    def me(request: Request):
        return {"legacy": True} if legacy_test_mode else request.state.member

    @app.post("/api/me/tour")
    def complete_tour(request: Request):
        with store.transaction() as db:
            db.execute("UPDATE mf_members SET toured=1 WHERE id=?", (request.state.owner,))
        return {"tour_completed": True}

    @app.get("/health")
    @app.get("/api/health")
    def health():
        return {"status": "ok"}

    @app.get("/api/templates")
    def templates():
        exam = exam_workflow("Create an exam pass-fail workflow at 50%")
        return [*TEMPLATES, exam.graph]

    @app.get("/api/workflows")
    def workflows(request: Request):
        return store.workflows(request.state.owner)

    @app.post("/api/workflows")
    def save(data: Save, request: Request):
        return store.save(request.state.owner, data.graph, data.id, data.revision, data.publish)

    @app.post("/api/validate")
    def validate(graph: Graph):
        return graph

    @app.get("/api/runs")
    def runs(request: Request):
        return store.runs(request.state.owner)

    @app.post("/api/runs")
    def run(data: Run, request: Request):
        return store.start(request.state.owner, data.graph, data.request, data.request_id, data.score)

    @app.post("/api/runs/{run_id}")
    def decide(run_id: str, data: Decision, request: Request):
        return store.act(request.state.owner, run_id, data.choice)

    @app.post("/api/replay")
    def replay(data: Instruction):
        if data.graph is None:
            exam = exam_workflow(data.text)
            if exam is not None:
                return exam
            return {"graph": TEMPLATES[0], "summary": "Saved event request example"}
        if not re.search(r"reminder", data.text, re.I):
            raise HTTPException(422, "Try “Add a reminder before approval” in offline replay.")
        graph = data.graph.model_dump()
        approvals = [node for node in graph["nodes"] if node["kind"] == "approval"]
        if len(approvals) != 1 or any(node["id"] == "reminder" for node in graph["nodes"]):
            raise HTTPException(422, "Replay requires one approval and no existing reminder")
        approval = approvals[0]["id"]
        incoming = [edge for edge in graph["edges"] if edge["target"] == approval]
        if len(incoming) != 1:
            raise HTTPException(422, "Replay requires one incoming edge to the approval")
        incoming[0]["target"] = "reminder"
        graph["edges"].append(dict(source="reminder", target=approval))
        graph["nodes"].append(dict(id="reminder", kind="notify",
                                   label="Reminder before approval",
                                   detail="Queue an in-app reminder immediately before review"))
        return {"graph": Graph.model_validate(graph), "summary": "Queue a sandbox reminder before approval"}

    @app.get("/api/credits")
    def credits(request: Request, token: Annotated[str, Depends(reviewer_token)]):
        if not legacy_test_mode:
            owner = request.state.owner
            snapshot = member_credits.balance(owner)
            status = "member_empty" if not snapshot["remaining"] else "unavailable"
            if status != "member_empty" and os.getenv("MYFLOW_LIVE_ENABLED") != "1":
                status = "disabled"
            if status == "unavailable" and (not production or os.getenv("MYFLOW_CREDIT_PHASE") == "production"):
                try:
                    sarvam.authorize(os.getenv("MYFLOW_LIVE_TOKEN", ""))
                    with store.transaction() as db:
                        available, amount = guard.available_in(db)
                        minute = int(time.time()) // 60
                        counts = db.execute("SELECT scope,count FROM live_requests WHERE minute=? AND scope IN (?,?)",
                                            (minute, "global", owner)).fetchall()
                    limited = any(row[1] >= (20 if row[0] == "global" else 8) for row in counts)
                    status = ("budget_exhausted" if available < amount else "rate_limited" if limited else "ready")
                except HTTPException as error:
                    if error.status_code == 402:
                        status = "budget_exhausted"
            return {**snapshot, "live_enabled": status == "ready", "live_status": status}
        expected = os.getenv("MYFLOW_LIVE_TOKEN")
        if not expected or not secrets.compare_digest(expected.encode(), token.encode()):
            return {"mode": "offline replay"}
        return {**guard.summary(), "local_reviewer": local_reviewer(request)}

    def paid(request, operation, inputs, action):
        if legacy_test_mode:
            return action()
        return member_credits.execute(request.state.owner,request.headers.get("idempotency-key"),
                                      operation,inputs,action)

    @app.post("/api/live/compile")
    def compile_graph(request: Request, data: Instruction, token: Annotated[str, Depends(limited_reviewer)]):
        if legacy_test_mode and data.graph is None:
            exam = exam_workflow(data.text)
            if exam is not None:
                return exam
        return paid(request,"compile",data.model_dump(mode="json"),
                    lambda: sarvam.compile(token, data.text, data.graph.model_dump() if data.graph else None))

    @app.post("/api/live/speak")
    def speak(request: Request, data: Speech, token: Annotated[str, Depends(limited_reviewer)]):
        return paid(request,"speak",data.model_dump(mode="json"),lambda: sarvam.speak(token, data.text, data.language))

    @app.post("/api/live/translate-label")
    def translate_label(request: Request, data: LabelTranslation, token: Annotated[str, Depends(limited_reviewer)]):
        if not re.fullmatch(r"[A-Za-z][A-Za-z '\-]{0,99}", data.label):
            raise HTTPException(422, "Translate a plain English label without identifiers")
        return paid(request,"translate",data.model_dump(mode="json"),
                    lambda: sarvam.translate_label(token, data.label, data.target))

    @app.post("/api/live/parse-document")
    def parse_pdf(request: Request, document: Annotated[UploadFile, File()],
                  language: Annotated[Language, Form()], token: Annotated[str, Depends(limited_reviewer)]):
        content = document.file.read(1_000_001)
        if document.content_type != "application/pdf" or len(content) > 1_000_000:
            raise HTTPException(415, "Choose a one-page PDF under 1 MB")
        normalized = normalize_pdf(content)
        return paid(request,"document",[file_fingerprint(content),language],
                    lambda: parse_document(guard, token, normalized, language))

    def read_clip(clip):
        formats = {"audio/webm": ("clip.webm", b"\x1a\x45\xdf\xa3"),
                   "audio/wav": ("clip.wav", b"RIFF")}
        mime = (clip.content_type or "").split(";")[0]
        content = clip.file.read(2_000_001)
        if mime not in formats or len(content) > 2_000_000 or not content.startswith(formats[mime][1]):
            raise HTTPException(415, "Choose a WebM or WAV clip under 2 MB")
        return content, formats[mime][0], mime

    @app.post("/api/live/transcribe")
    def transcribe(request: Request, clip: Annotated[UploadFile, File()], language: Annotated[Language, Form()],
                   token: Annotated[str, Depends(limited_reviewer)]):
        parts = read_clip(clip)
        return paid(request,"transcribe",[file_fingerprint(parts[0]),parts[2],language],
                    lambda: sarvam.transcribe(token, *parts, language))

    @app.post("/api/live/dictate")
    def dictate(request: Request, clip: Annotated[UploadFile, File()], language: Annotated[Language, Form()],
                token: Annotated[str, Depends(limited_reviewer)]):
        parts = read_clip(clip)
        return paid(request,"dictate",[file_fingerprint(parts[0]),parts[2],language],
                    lambda: sarvam.dictate(token, *parts, language))

    @app.post("/api/live/review")
    def review(request: Request, data: Instruction, token: Annotated[str, Depends(limited_reviewer)]):
        return paid(request,"review",data.model_dump(mode="json"),
                    lambda: sarvam.review(token, data.text, data.graph.model_dump() if data.graph else None))

    app.mount("/", StaticFiles(directory=Path(__file__).parent / "web", html=True), name="web")
    return app


app = create_app()
