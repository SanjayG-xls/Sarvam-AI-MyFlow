"""Opt-in provider probes. Ordinary pytest never invokes this module."""
import argparse
import json
import os
from io import BytesIO
from pathlib import Path

from dotenv import load_dotenv
from fastapi import HTTPException
from pypdf import PdfReader, PdfWriter

from myflow.ai import CreditGuard, Sarvam
from myflow.documents import parse_document
from myflow.store import Store

PRISM_CASES = [
    ("clear", "Manually start and record one sandbox entry named Received.", "ready"),
    ("ambiguous", "Send the report sometime next week.", "ambiguous"),
    ("missing", "Record pass or fail for the submitted exam score. The passing threshold is unspecified.", "missing_value"),
    ("misaligned", "The workflow must wait for a coordinator before logging confirmation.", "misaligned"),
]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", required=True)
    parser.add_argument("--dictate-wav", type=Path)
    parser.add_argument("--document", action="store_true")
    parser.add_argument("--prism", action="store_true")
    args = parser.parse_args()
    if not (args.dictate_wav or args.document or args.prism):
        parser.error("Select an explicit probe")
    load_dotenv()
    token = os.environ["MYFLOW_LIVE_TOKEN"]
    guard = CreditGuard(Store(os.getenv("MYFLOW_DB", "data/myflow.sqlite")))
    guard.configuration()
    sarvam = Sarvam(guard)
    probes = []
    if args.dictate_wav:
        clip = args.dictate_wav.read_bytes()
        probes.append(("dictate", lambda: sarvam.dictate(token, clip, "verification.wav", "audio/wav", "en-IN")))
    if args.prism:
        graph = {"title": "Record immediately", "nodes": [{"id": "save", "kind": "record"}]}
        for name, text, expected in PRISM_CASES:
            def review(text=text, expected=expected):
                output = sarvam.review(token, text, graph if expected == "misaligned" else None)
                return {**output, "expected": expected, "matched": output["choice"] == expected}
            probes.append(("prism_" + name, review))
    if args.document:
        writer = PdfWriter()
        writer.add_page(PdfReader("examples/event-sop.pdf").pages[0])
        writer.add_metadata({"/Title": "MyFlow event procedure verification"})
        pdf = BytesIO()
        writer.write(pdf)
        probes.append(("document", lambda: parse_document(guard, token, pdf.getvalue(), "en-IN")))
    for name, probe in probes:
        try:
            result = probe()
        except HTTPException as exc:
            print(json.dumps({"probe": name, "status": exc.status_code,
                              "detail": exc.detail, "ledger": guard.summary()["attempts"][-1:]}), flush=True)
            if exc.status_code in (401, 402, 403, 429):
                break
        else:
            print(json.dumps({"probe": name, "result": result,
                              "ledger": guard.summary()["attempts"][-1:]}), flush=True)


if __name__ == "__main__":
    main()
