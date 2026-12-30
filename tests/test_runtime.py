import json
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError
from pypdf import PdfWriter

from myflow.ai import CreditGuard, Sarvam
from myflow.app import create_app, exam_workflow
from myflow.documents import parse_document, validate_pdf
from myflow.schema import Graph
from myflow.store import Store
from myflow.templates import TEMPLATES


def test_signed_session_survives_restart_and_rejects_tampering(tmp_path):
    database = tmp_path / "session.sqlite"
    with TestClient(create_app(database, legacy_test_mode=True)) as client:
        saved = client.post("/api/workflows", json={
            "graph": TEMPLATES[0].model_dump(),
        })
        assert saved.status_code == 200
        cookie = client.cookies["myflow"]
    with TestClient(create_app(database, legacy_test_mode=True), cookies={"myflow": cookie}) as client:
        assert len(client.get("/api/workflows").json()) == 1
    replacement = "0" if cookie[-1] != "0" else "1"
    with TestClient(create_app(database, legacy_test_mode=True), cookies={"myflow": cookie[:-1] + replacement}) as client:
        response = client.get("/api/workflows")
        assert response.json() == []
        assert "myflow=" in response.headers["set-cookie"]


def test_bengali_cutoff_clarification(tmp_path):
    instruction = "পরীক্ষার পাস-ফেল ফ্লোচার্ট তৈরি করুন।"
    assert exam_workflow(instruction).status == "needs_clarification"
    graph = exam_workflow(instruction + "\nMy answer: ৫০").graph
    store = Store(tmp_path / "bengali.sqlite")
    for score, expected in [(49, "Fail"), (50, "Pass"), (51, "Pass")]:
        run = store.start("tester", graph, "Synthetic exam", None, score)
        assert run["outbox"][0]["message"] == expected


def test_offline_exam_template_and_custom_cutoff(tmp_path):
    with TestClient(create_app(tmp_path / "offline.sqlite", legacy_test_mode=True)) as client:
        assert client.get("/api/templates").json()[-1]["title"] == "Examination pass/fail"
        instruction = "Create an exam pass-fail workflow"
        assert client.post("/api/replay", json={"text": instruction}).json()["status"] == "needs_clarification"
        graph = client.post("/api/replay", json={
            "text": instruction + "\nMy answer: 60%",
        }).json()["graph"]
        for score, expected in [(59, "Fail"), (60, "Pass")]:
            run = client.post("/api/runs", json={
                "graph": graph, "request": "Exam test", "score": score,
            }).raise_for_status().json()
            assert run["outbox"][0]["message"] == expected


def test_emergency_shutdown_blocks_transport(guard, monkeypatch):
    monkeypatch.setenv("MYFLOW_LIVE_ENABLED", "0")
    def unexpected(_):
        pytest.fail("Emergency shutdown contacted Sarvam")
    with pytest.raises(HTTPException) as error:
        Sarvam(guard, httpx.MockTransport(unexpected)).speak("reviewer", "Hello")
    assert error.value.status_code == 503
    assert guard.summary()["estimated_reserved"] == 0


@pytest.mark.parametrize("choice,output", [("yes", "Send confirmation"), ("no", "Send revision request")])
def test_restart_and_branch(tmp_path, choice, output):
    path = tmp_path / "db.sqlite"
    first = Store(path).start("owner", TEMPLATES[0], "Test", "request")
    assert first["status"] == "waiting"
    second = Store(path)
    assert second.start("owner", TEMPLATES[0], "Test", "request") == first
    result = second.act("owner", first["id"], choice)
    assert result["status"] == "completed"
    assert [item["message"] for item in result["outbox"]] == [output]
    assert sum(event["state"] == "skipped" for event in result["timeline"]) == 1
    with pytest.raises(HTTPException, match="409"):
        second.act("owner", first["id"], choice)


def test_graph_rejects_cycle():
    graph = TEMPLATES[0].model_dump()
    graph["edges"].append(dict(source="yes", target="approval"))
    with pytest.raises(ValidationError, match="Cycles"):
        Graph.model_validate(graph)


def test_session_replay_and_revision(tmp_path):
    app = create_app(tmp_path / "db.sqlite", legacy_test_mode=True)
    with TestClient(app) as client, TestClient(app) as guest:
        graph = client.get("/api/templates").json()[0]
        preview = client.post("/api/replay", json={"text": "Add a reminder before approval", "graph": graph})
        assert preview.status_code == 200
        graph = preview.json()["graph"]
        result = client.post("/api/workflows", json={"graph": graph}).json()
        assert guest.get("/api/workflows").json() == []
        assert client.post("/api/workflows", json={"graph": graph, "id": result["id"]}).status_code == 409
        run = client.post("/api/runs", json={"graph": graph, "request": "Sample"}).json()
        assert run["outbox"][0]["node"] == "reminder"
        assert guest.post("/api/runs/" + run["id"], json={"choice": "yes"}).status_code == 404
        assert client.post("/api/runs/" + run["id"], json={"choice": "cancel"}).json()["status"] == "cancelled"
        assert client.post("/api/live/speak", json={"text": "Hello"}).status_code == 403


@pytest.fixture
def guard(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_VERIFIED_BALANCE", "1000")
    monkeypatch.setenv("MYFLOW_VERIFIED_AT", "test")
    monkeypatch.setenv("MYFLOW_ACTION_CAP", "10")
    monkeypatch.setenv("MYFLOW_LIVE_TOKEN", "reviewer")
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    return CreditGuard(Store(tmp_path / "credit.sqlite"))


def test_concurrent_credit_cap(guard):
    def reserve(index):
        try:
            guard.reserve("model", str(index))
        except HTTPException as exc:
            assert exc.status_code == 402
            return False
        return True

    with ThreadPoolExecutor(max_workers=8) as pool:
        assert sum(pool.map(reserve, range(20))) == 5
    assert guard.summary()["estimated_reserved"] == 50


@pytest.mark.parametrize("status", [402, 429])
def test_provider_stops_without_retry(guard, status):
    requests = []

    def handler(request):
        requests.append(request)
        assert request.headers["api-subscription-key"] == "test-key"
        assert request.url.path == "/text-to-speech"
        return httpx.Response(status, json={})

    sarvam = Sarvam(guard, httpx.MockTransport(handler))
    with pytest.raises(HTTPException) as captured:
        sarvam.speak("reviewer", "Hello")
    assert captured.value.status_code == status
    with pytest.raises(HTTPException, match="409"):
        sarvam.speak("reviewer", "Hello")
    assert len(requests) == 1


def test_malformed_compiler_output(guard):
    def handler(request):
        assert request.url.path == "/v2/chat/completions"
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    sarvam = Sarvam(guard, httpx.MockTransport(handler))
    with pytest.raises(HTTPException) as error:
        sarvam.compile("reviewer", "Build a workflow", None)
    assert error.value.status_code == 422
    assert error.value.detail["code"] == "unusable_workflow"
    assert error.value.detail["questions"]


def test_compiler_clarification_contract(guard):
    def handler(request):
        body = json.loads(request.content)
        assert body["response_format"] == {"type": "json_object"}
        prompt = body["messages"][0]["content"]
        assert "needs_clarification" in prompt and "unsupported" in prompt
        assert "Do not invent node types" in prompt
        answer = {"status": "needs_clarification", "graph": None,
                  "questions": ["What information will you enter and what should happen next?"],
                  "summary": ""}
        return httpx.Response(200, json={"choices":[{"message":{"content":json.dumps(answer)}}]})

    result = Sarvam(guard, httpx.MockTransport(handler)).compile(
        "reviewer", "Profit or loss in stock market", None)
    assert result.status == "needs_clarification" and result.graph is None and result.questions


def test_bulbul_to_saaras_adapter_contract(guard):
    greeting = "\u0928\u092e\u0938\u094d\u0915\u093e\u0930"

    def handler(request):
        if request.url.path == "/text-to-speech":
            body = json.loads(request.content)
            assert body["text"] == greeting
            assert body["language_code"] == "hi-IN"
            return httpx.Response(200, json={"audios": ["UklGRg=="]})
        assert request.url.path == "/speech-to-text"
        assert b"saaras:v4" in request.content
        assert b"codemix" in request.content
        assert b"clip.wav" in request.content
        return httpx.Response(200, json={"transcript": greeting})

    sarvam = Sarvam(guard, httpx.MockTransport(handler))
    assert sarvam.speak("reviewer", greeting)["audio"] == "UklGRg=="
    assert sarvam.transcribe("reviewer", b"RIFF", "clip.wav", "audio/wav", "hi-IN") == {
        "transcript": greeting,
    }


def sample_pdf(pages):
    writer = PdfWriter()
    for _ in range(pages):
        writer.add_blank_page(width=100, height=100)
    stream = BytesIO()
    writer.write(stream)
    return stream.getvalue()


def test_document_one_page_and_archive(guard):
    with pytest.raises(HTTPException, match="one-page"):
        validate_pdf(sample_pdf(2))
    archive = BytesIO()
    with ZipFile(archive, "w") as output:
        output.writestr("procedure.md", "Collect the request.")
    doc_ai = SimpleNamespace(
        parse=lambda **_: SimpleNamespace(job_id="job"),
        get_status=lambda **_: SimpleNamespace(status="completed"),
        get_download_url=lambda **_: SimpleNamespace(url="https://storage.googleapis.com/test"),
    )
    result = parse_document(
        guard, "reviewer", sample_pdf(1), "en-IN",
        sdk=lambda **_: SimpleNamespace(doc_ai=doc_ai),
        download=lambda _: archive.getvalue(),
    )
    assert result == {"text": "Collect the request.", "page": 1, "truncated": False}
    assert guard.summary()["attempts"][0]["evidence"]["pages"] == 1


def test_local_reviewer_stays_on_loopback(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_LOCAL_REVIEWER", "1")
    monkeypatch.setenv("MYFLOW_LIVE_TOKEN", "server-only")
    app = create_app(tmp_path / "local.sqlite", legacy_test_mode=True)
    with TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 40000)) as local:
        response = local.get("/api/credits")
        assert response.json()["local_reviewer"] is True
        assert "server-only" not in response.text
        assert local.get("/api/credits", headers={
            "Origin": "https://example.invalid",
        }).status_code == 403
    with TestClient(app, base_url="http://127.0.0.1", client=("192.0.2.5", 40000)) as remote:
        assert remote.get("/api/credits").json() == {"mode": "offline replay"}
    with TestClient(app, base_url="http://example.invalid", client=("127.0.0.1", 40000)) as proxied:
        assert proxied.get("/api/credits").json() == {"mode": "offline replay"}


@pytest.mark.parametrize("score,expected", [(49.99, "Fail"), (50, "Pass"), (100, "Pass")])
def test_examination_workflow(tmp_path, score, expected):
    instruction = "Create me a pass-fail flowchart for examinations."
    assert exam_workflow(instruction).status == "needs_clarification"
    result = exam_workflow(instruction + "\nMy answer: 50")
    assert result.status == "ready"
    run = Store(tmp_path / "exam.sqlite").start("user", result.graph, "Sample", None, score)
    assert [output["message"] for output in run["outbox"]] == [expected]


def test_dictate_and_prism_contracts(guard):
    def handler(request):
        assert request.headers["api-subscription-key"] == "test-key"
        if request.url.path == "/v2/dictate":
            assert b"or-IN" in request.content
            assert b"dictate-v1-2026-11-04" in request.content
            return httpx.Response(200, json={
                "transcript": "um, save the correction", "text": "Save the correction.",
                "degraded": None,
            })
        assert request.url.path == "/v2/systemone"
        assert json.loads(request.content)["model"] == "sarvam-prism"
        return httpx.Response(200, json={"answers": {
            "readiness": {"choice": "ambiguous", "confidence": 0.7},
        }})

    sarvam = Sarvam(guard, httpx.MockTransport(handler))
    result = sarvam.dictate("reviewer", b"RIFF", "clip.wav", "audio/wav", "od-IN")
    assert result["transcript"] == "Save the correction."
    assert result["raw_transcript"].startswith("um")
    assert sarvam.review("reviewer", "Send it sometime", None)["choice"] == "ambiguous"


def test_reviewer_session_rate_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("MYFLOW_LIVE_TOKEN", "reviewer")
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    with TestClient(create_app(tmp_path / "rate.sqlite", legacy_test_mode=True)) as client:
        for _ in range(8):
            response = client.post("/api/live/compile",
                                   headers={"X-Myflow-Token": "reviewer"},
                                   json={"text": "Create an exam pass-fail workflow at 60%"})
            assert response.status_code == 200
        rejected = client.post("/api/live/compile", headers={"X-Myflow-Token": "reviewer"},
                               json={"text": "Create an exam pass-fail workflow at 60%"})
        assert rejected.status_code == 429
        assert rejected.headers["Retry-After"].isdigit()
