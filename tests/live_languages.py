"""Opt-in synthetic multilingual QA, with deterministic branch assertions."""
import argparse
import base64
import json
import os
import unicodedata
import wave
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException

from myflow.ai import CreditGuard, Sarvam
from myflow.store import Store


def check_graph(result, store, owner):
    if result.status != "ready":
        return {"status": result.status, "questions": result.questions}
    graph = result.graph
    checks = [node for node in graph.nodes if node.kind == "score_check"]
    if len(checks) != 1 or checks[0].threshold != 60:
        return {"status": "FAIL", "reason": "Expected one score check at 60%"}
    check = checks[0]
    targets = {edge.branch: edge.target for edge in graph.edges if edge.source == check.id}
    runs = [store.start(owner, graph, "Synthetic examination", None, score) for score in (59, 60)]
    outputs = [[item["node"] for item in run["outbox"]] for run in runs]
    ok = all(run["status"] == "completed" for run in runs)
    ok = ok and outputs == [[targets["no"]], [targets["yes"]]]
    return {"status": "PASS" if ok else "FAIL", "outputs": outputs,
            "labels": [[item["message"] for item in run["outbox"]] for run in runs]}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--case", action="append")
    parser.add_argument("--recheck", type=Path, help="Reuse existing synthetic transcripts without speech calls")
    args = parser.parse_args()
    load_dotenv()
    token = os.environ["MYFLOW_LIVE_TOKEN"]
    store = Store(os.getenv("MYFLOW_DB", "data/myflow.sqlite"))
    guard = CreditGuard(store)
    guard.configuration()
    provider = Sarvam(guard)
    cases = json.loads(Path("tests/language_fixtures.json").read_text(encoding="utf-8"))
    existing = {} if not args.recheck else {
        row["language"]: row for row in map(json.loads, args.recheck.read_text(encoding="utf-8-sig").splitlines())
    }
    for language in args.case or cases:
        text = cases[language]
        result = {"language": language, "audio_type": "synthetic"}
        def run(name, attempt):
            try:
                value = attempt()
            except HTTPException as exc:
                result[name] = {"status": exc.status_code, "detail": exc.detail}
                if exc.status_code in (401, 402, 403, 429):
                    print(json.dumps(result), flush=True)
                    raise SystemExit(2) from None
                return None
            return value

        typed = run("typed", lambda: provider.compile(token, text, None))
        if typed:
            result["typed"] = check_graph(typed, store, "language-verification")
        if args.recheck:
            prior = existing[language]
            result["tts"], result["stt"] = prior.get("tts"), prior.get("stt")
            transcript = (result["stt"] or {}).get("transcript")
            if transcript:
                compiled = typed if transcript == text else run(
                    "spoken", lambda: provider.compile(token, transcript, None))
                if compiled:
                    result["spoken"] = check_graph(compiled, store, "language-verification")
            if language != "en-IN":
                translation = run("translation", lambda: provider.translate_label(
                    token, "Examination result", language))
                if translation:
                    result["translation"] = {"status": "PASS", **translation}
            print(json.dumps(result), flush=True)
            continue
        speech = run("tts", lambda: provider.speak(token, text, language))
        if speech:
            try:
                data = base64.b64decode(speech["audio"], validate=True)
                with wave.open(BytesIO(data)) as wav:
                    length = wav.getnframes() / wav.getframerate()
                    if not 0 < length <= 30:
                        raise ValueError
                result["tts"] = {"status": "PASS", "seconds": round(length, 2)}
            except (ValueError, EOFError, wave.Error, KeyError):
                result["tts"] = {"status": "FAIL", "detail": "Invalid or oversized WAV"}
                data = None
            if data:
                raw = run("stt", lambda: provider.transcribe(token, data, "fixture.wav", "audio/wav", language))
                if raw:
                    transcript = raw["transcript"]
                    number = "".join(str(unicodedata.digit(char)) if char.isdecimal() else char
                                     for char in transcript)
                    result["stt"] = {"status": "PASS" if "60" in number else "PARTIAL",
                                     "transcript": transcript}
                    if transcript:
                        compiled = typed if transcript == text else run(
                            "spoken", lambda: provider.compile(token, transcript, None))
                        if compiled:
                            result["spoken"] = check_graph(compiled, store, "language-verification")
        print(json.dumps(result), flush=True)


if __name__ == "__main__":
    main()
