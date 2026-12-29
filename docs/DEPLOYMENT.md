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

## Persistent zero-cost candidate

Use a Render Free web service with a Neon Free PostgreSQL database. Neon publishes a $0 plan with compute and storage quotas. Supabase Free also provides PostgreSQL, with project and inactivity limits. Neon is the candidate because the app only needs PostgreSQL with scale-to-zero, and does not need Supabase's bundled services. [Neon Free limits](https://neon.com/docs/introduction/plans) · [Supabase Free limits](https://supabase.com/pricing) · [Render Free limits](https://render.com/docs/free)

The [Render blueprint](../render.yaml) starts with live AI disabled. Set `DATABASE_URL` through the provider's secret configuration, using the Neon PostgreSQL URL with TLS required. Production uses Render's assigned HTTPS origin from `RENDER_EXTERNAL_URL` unless `MYFLOW_PUBLIC_ORIGIN` is explicitly configured. Production startup requires PostgreSQL and an explicit live mode. Browser POST requests must carry the configured origin. Cross-origin credentials are not enabled. The container serves both frontend and backend.

Schema initialization adds missing tables and history-ordering columns under a PostgreSQL transaction lock. SQLite remains the local default when no database URL is supplied. Existing SQLite data stays in its original database. Do not cut over an existing live-credit environment to an empty ledger without reconciling it against Indus and carrying forward any local reservations that still apply. Leave live AI disabled during cutover and hosted verification.

To move existing data, stop writes first and take a consistent SQLite backup. From the repository root, run `python -m scripts.migrate_sqlite path/to/backup.sqlite` with the new PostgreSQL URL in `DATABASE_URL` before starting the destination app. The script refuses a destination that already contains application state, then imports the workflows, runs, private session key, and credit and rate records in one destination transaction.

Keep `MYFLOW_LIVE_ENABLED=0` for the initial release or emergency shutdown. Do not configure a Sarvam key or reviewer token for the initial public sandbox. Health checks never call Sarvam.

## Local account build

Before deploying the account build, complete the branch-specific auth contract and controlled inbox checks in [Accounts and credits](AUTH_AND_CREDITS.md). Keep live AI disabled until the member session and existing provider cap have been verified.
