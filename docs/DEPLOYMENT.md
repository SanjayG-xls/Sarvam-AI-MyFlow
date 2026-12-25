# Deployment

The [quickstart](../README.md#quickstart) uses Python 3.12 and SQLite. Docker Compose binds the port to loopback and persists SQLite in a named volume. A public FastAPI service has not been provisioned.

## GitHub Pages demo

[Open the browser sandbox](https://sanjayg-xls.github.io/Sarvam-AI-MyFlow/). GitHub Actions publishes the files in [site/](../site/) with the shared banner and logo. The demo runs the example approval, revision, and reminder actions entirely in the browser. It has no API keys, provider calls, or remote workflow storage.

## Local reviewer mode

Create a local `.env` from [`.env.example`](../.env.example). Set the following values using your own key, a private reviewer token, and the actual balance last checked in Indus. The date below is a placeholder format.

```dotenv
SARVAM_API_KEY=<server-side-key-from-indus>
MYFLOW_LIVE_TOKEN=<private-random-reviewer-token>
MYFLOW_LOCAL_REVIEWER=1
MYFLOW_VERIFIED_BALANCE=<confirmed-indus-balance>
MYFLOW_VERIFIED_AT=<ISO-8601-timestamp>
MYFLOW_ACTION_CAP=<operator-approved-per-request-reservation>
MYFLOW_CREDIT_PHASE=smoke
```

Use the quickstart's loopback binding and `--no-proxy-headers` with no reverse proxy. Open the loopback address and check that the builder displays **Live Sarvam**. Allow microphone access to record, or upload a supported short clip. [Indus key management](https://indus.sarvam.ai/key-management) · [Credit accounting](CREDIT_USAGE.md)

## Local Compose

```sh
docker compose up --build
```

Open [localhost:8000](http://127.0.0.1:8000) to use offline replay. The Compose file does not inject live credentials. The configuration includes a named storage volume. Docker runtime verification is pending.

## Proposed hosted reviewer service

Use one FastAPI process with persistent storage, HTTPS, edge request throttling, and a reviewer access gate. Set `MYFLOW_LOCAL_REVIEWER=0` for proxied or hosted environments and `MYFLOW_SECURE_COOKIE=1` for HTTPS. Put credentials in the host secret manager. Mount persistent storage at `/app/data`, preserve the original Host header, and check `/api/health`. Review storage retention and limits before exposing the service, then run the offline browser checks against the candidate URL. No hosting provider or public URL has been approved.

Render Free can host a temporary, disposable SQLite preview. A free web service does not support a persistent disk, so an instance restart can erase the preview data. Do not enable live reviewer access on a public sandbox unless the operator approves and configures it. [Render Free limits](https://render.com/docs/free) · [Pre-deployment report](PRE_DEPLOYMENT_REPORT.md)
