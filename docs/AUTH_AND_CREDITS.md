# MyFlow accounts and credits

The homepage and its examples are public. The workspace at `/app` requires an active, verified account. Sign-in and recovery are available at `/auth`.

## Local verification

Run from the repository root in PowerShell.

```powershell
.venv/Scripts/python -m pytest -q
$env:PYTHONPATH='.'
.venv/Scripts/python tests/auth_fixture.py
```

Open http://127.0.0.1:8780/. The test harness uses SQLite, synthetic email addresses and an in-memory identity provider. Its one-time code is defined in the test fixture. The Docker image excludes the fixture. Point `MYFLOW_TEST_POSTGRES` and `MYFLOW_AUTH_TEST_DATABASE` at a disposable loopback database to include PostgreSQL in the test run.

## Managed Neon Auth release gate

Managed Better Auth is now configured on the permanent production branch. It uses mandatory OTP verification and revokes sessions after password reset. The Render origin is trusted and localhost is disabled on that branch. The Render service has a persistent encryption key and the matching Neon Auth URL. Its contract flag remains at 0 pending controlled recovery and rotation verification. The branch currently uses shared email delivery. Neon recommends a verified sender and custom SMTP for production.

The temporary schema-only branch `myflow-auth-check` is configured for email/password, OTP signup verification and password reset revocation. Its OpenAPI schema confirmed the adapter's operations and required request fields. The branch expires December 31, 2026 at 18:08 UTC. Keep production's `MYFLOW_NEON_AUTH_CONTRACT_VERIFIED=0` until a controlled inbox test confirms delivery, verification and session rotation.

1. In Neon Console, select the existing project and an approved non-production branch. In Auth, enable email/password, signup verification by code, OTP recovery and revocation on password reset. Set the application name to MyFlow and trust the exact test origin.
2. Set `MYFLOW_NEON_AUTH_URL` to the branch Auth URL, including its database and Auth path. Compare its `/reference` and `/open-api/generate-schema` to the adapter. Verify session cookies, expiry, verification, recovery and email delivery with the controlled inbox.
3. Store `MYFLOW_AUTH_ENCRYPTION_KEY` as a durable server secret and set the exact `MYFLOW_PUBLIC_ORIGIN`. The production app uses PostgreSQL. Keep the account schema behind the app and use a server-only database role.
4. For production, trust only the exact HTTPS Render origin and configure a verified sender and custom SMTP. Remove localhost trust. Keep `MYFLOW_LIVE_ENABLED=0` through staging and initial cutover. Validate the global provider allowance separately before enabling live requests.

[Neon OpenAPI](https://neon.com/docs/auth/guides/plugins/openapi) · [Email verification](https://neon.com/docs/auth/guides/email-verification) · [OTP recovery](https://neon.com/docs/auth/guides/plugins/email-otp) · [Production checklist](https://neon.com/docs/auth/production-checklist)

## Policy and rollback

Each verified issuer/subject pair has an immutable activation time and a fresh allowance of 25 MyFlow credits every eight hours. Unused credits expire. The database clock, account ledger and existing provider budget govern live dispatch. MyFlow credits and Indus credits are separate. Transcription for review and a subsequent compilation are distinct user actions in the current workspace.

A duplicate request cannot dispatch a second provider call. An uncertain dispatch remains reserved pending operator review. Compare the stored global reference against provider evidence before releasing a confirmed failure. Keep recorded provider expense and the deduplication key. Automated reconciliation and retention are pending.

The migration adds tables in the application-owned `mf_access` schema. Existing workflow and run rows stay on their original owner keys. New member IDs use a separate namespace. Production row counts and any ownership-verified recovery must be handled before migration of guest data. There is no automatic reassignment.

For rollback, turn off live AI before restoring a pre-auth build. Keep all member tables, encrypted results and quota history.

## Local QA results

- Baseline Pytest reported 21 passed and 1 skipped. The account build reported 27 passed with isolated PostgreSQL 17, including workspace ownership, secure production CSRF cookie flags, rejected guest access, account persistence after app recreation, 40 concurrent intents, duplicate requests, fixed-window boundaries, confirmed failures and ambiguous timeout handling, recovery revocation and cross-device credit continuity. An additional PostgreSQL restart preserved the quota rows in the disposable database.
- The browser sign-up and sign-out path passed in Edge and Firefox at 1920, 1440, 1280, 768, 390, 360 and 320 px in both palettes. Edge also ran the existing workspace onboarding, mocked recording, approval, exam, language and responsive checks through a test-only entry. The homepage made no API or external requests before the sign-in boundary.
- A local Docker build and smoke check verified root, health, builder redirect and protected credit API. The image excluded tests and private environment files.
- The branch-specific provider schema, delivery and session contract remain unverified. The authentication interface currently uses English labels. The existing language support for the homepage examples and builder was retained. Combined single-charge voice-to-flow and automatic reconciliation remain open.
- No Sarvam request, Neon write, Git push or deployment occurred.
