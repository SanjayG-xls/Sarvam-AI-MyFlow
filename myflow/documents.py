import hashlib
import re
import time
from io import BytesIO
from urllib.parse import urlsplit
from zipfile import BadZipFile, ZipFile

import httpx
from fastapi import HTTPException
from pypdf import PdfReader, PdfWriter
from pypdf.errors import PdfReadError
from sarvamai import SarvamAI
from sarvamai.core.api_error import ApiError

from .ai import Sarvam


MAX_RESULT_BYTES = 2_000_000
TERMINAL_FAILURES = {"failed", "rejected", "partially_completed"}


def validate_pdf(content):
    if not content.startswith(b"%PDF-"):
        raise HTTPException(415, "Choose a one-page PDF")
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted or len(reader.pages) != 1:
            raise HTTPException(422, "Use a one-page PDF without password protection")
    except (PdfReadError, ValueError, RecursionError, OSError):
        raise HTTPException(422, "The PDF could not be read") from None
    return reader


def normalize_pdf(content):
    reader = validate_pdf(content)
    writer = PdfWriter()
    writer.add_page(reader.pages[0])
    writer.add_metadata({"/Title": "MyFlow procedure"})
    output = BytesIO()
    writer.write(output)
    if output.tell() > 1_000_000:
        raise HTTPException(413, "Normalized PDF exceeds the upload limit")
    return output.getvalue()


def read_markdown(archive):
    try:
        with ZipFile(BytesIO(archive)) as result:
            files = [entry for entry in result.infolist()
                     if not entry.is_dir() and entry.filename.lower().endswith(".md")]
            if len(files) != 1 or files[0].file_size > MAX_RESULT_BYTES:
                raise HTTPException(502, "Expected one Markdown result for the page")
            with result.open(files[0]) as file:
                text = file.read(MAX_RESULT_BYTES + 1).decode("utf-8")
    except (BadZipFile, UnicodeError, RuntimeError):
        raise HTTPException(502, "Sarvam returned an unreadable document archive") from None
    if not text.strip() or len(text) > MAX_RESULT_BYTES:
        raise HTTPException(502, "Sarvam returned empty or oversized document text")
    return text.strip()


def download_result(url):
    address = urlsplit(url)
    host = address.hostname or ""
    if (address.scheme != "https" or address.username or address.password
            or address.port not in (None, 443) or not (
                host == "storage.googleapis.com" or host.endswith((
                    ".storage.googleapis.com", ".amazonaws.com", ".blob.core.windows.net",
                    ".r2.cloudflarestorage.com", ".sarvam.ai",
                ))
            )):
        raise HTTPException(502, "Sarvam returned an unexpected document storage address")
    with httpx.Client(timeout=15, trust_env=False, follow_redirects=False) as client:
        with client.stream("GET", url) as response:
            response.raise_for_status()
            result = bytearray()
            for chunk in response.iter_bytes():
                result.extend(chunk)
                if len(result) > MAX_RESULT_BYTES:
                    raise HTTPException(502, "Document result exceeded the download limit")
    return bytes(result)


def parse_document(guard, token, content, language, *, sdk=SarvamAI, download=download_result):
    key = Sarvam.authorize(token)
    validate_pdf(content)
    request_id = hashlib.sha256(b"doc-ai:" + language.encode() + content).hexdigest()
    guard.reserve("sarvam-vision-v1", request_id)
    start = time.monotonic()
    status = "network_error"
    evidence = {}
    try:
        client = sdk(api_subscription_key=key, timeout=15)
        options = {"max_retries": 0}
        job = client.doc_ai.parse(
            file=[("procedure.pdf", BytesIO(content), "application/pdf")],
            language=language, output_format="md", request_options=options,
        )
        if re.fullmatch(r"[A-Za-z0-9_-]{1,96}", job.job_id):
            evidence["job_id"] = job.job_id
        deadline = time.monotonic() + 40
        while time.monotonic() < deadline:
            current = client.doc_ai.get_status(job_id=job.job_id, request_options=options)
            if current.status == "completed":
                link = client.doc_ai.get_download_url(job_id=job.job_id, request_options=options)
                text = read_markdown(download(link.url))
                status = "completed"
                evidence["pages"] = 1
                return {"text": text[:3000], "page": 1, "truncated": len(text) > 3000}
            if current.status in TERMINAL_FAILURES:
                status = current.status
                error = getattr(current, "error", None)
                if error is None:
                    error = next((item.error for item in getattr(current, "documents", None) or []
                                  if getattr(item, "error", None)), None)
                code = getattr(error, "code", None)
                if isinstance(code, str) and re.fullmatch(r"[A-Z_]{1,64}", code):
                    evidence["error_code"] = code
                support_id = getattr(error, "request_id", None)
                if isinstance(support_id, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,96}", support_id):
                    evidence["provider_request_id"] = support_id
                evidence["retryable"] = getattr(error, "retryable", False) is True
                reason = evidence.get("error_code", status)
                raise HTTPException(502, f"Sarvam could not fully parse the page ({reason})")
            time.sleep(2)
        status = "poll_timeout"
        raise HTTPException(504, "Document processing did not finish within the wait window")
    except ApiError as exc:
        status = exc.status_code or "network_error"
        raise HTTPException(status if status in (401, 402, 403, 429) else 502,
                            "Sarvam Document AI rejected the request") from None
    except (httpx.HTTPError, ValueError):
        raise HTTPException(502, "Document AI network or response error") from None
    finally:
        evidence["latency_ms"] = round((time.monotonic() - start) * 1000)
        guard.settle(request_id, status, evidence)
