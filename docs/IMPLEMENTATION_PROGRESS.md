# Implementation progress

26 December 2026 IST. Stage A started on readiness/final. Baseline main commit b5092fa passed 16 offline tests. Added signed cookie sessions, a provider-free health route, dynamic container port and offline CI. Docker Desktop initially had no running daemon. Starting it restored the Linux engine connection. Stage B is gated on durable storage, container verification, and the remaining local QA. No live Sarvam calls were made in this pass.

Docker image built and became healthy. Offline Edge checks passed in three viewport widths against the container. Saved workflow and session persisted across container restart. Public datastore and the remaining local QA still gate Stage B.

Added PostgreSQL transactions and idempotent schema initialization, alongside SQLite. A disposable PostgreSQL 17 test run passed all 20 offline tests. The same Dockerized app passed Edge at 1440, 768 and 360 px. App and database container restarts retained workflow, session, and credit rows. SQLite import was verified. Added a Bengali cutoff regression, strict production origin and cookie settings, and live-disabled Render Free configuration. Neon and Render account authentication remain external blockers. No Sarvam calls or public changes were made.

Installed Neon CLI 9.25.0 using the project-local Node toolchain and installed Render CLI 2.46.1 from its official Windows release after verifying the published checksum. Both browser login flows started. Render blueprint validation requires an authenticated workspace. The local PostgreSQL suite still passes all 20 tests. Existing cloud resources have not been modified.

Completed both CLI authorizations, linked the existing Neon Free project, preserved the existing local environment, and validated the Render blueprint. A Render Free service in Singapore deployed with live AI disabled. Public browser checks, session isolation and post-restart state checks passed. See [production verification](PRODUCTION_VERIFICATION.md).

27 December 2026 IST. Implemented and locally verified the Mosaic creation panel, onboarding and guided exam workflow. Captures and test scope are in the [Mosaic UX report](MOSAIC_UX_IMPLEMENTATION.md). Public deployment was not changed during the redesign.
