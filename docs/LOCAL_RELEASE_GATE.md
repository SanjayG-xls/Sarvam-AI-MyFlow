# Local release gate

26 December 2026 IST.

| Gate | Status | Evidence |
| --- | --- | --- |
| Offline tests | PASS | 20 passed with disposable PostgreSQL 17 enabled |
| Signed session ownership | PASS | SQLite restart and tampered-cookie regression |
| Workflow validation and sandbox execution | PASS | Existing offline branch and approval checks |
| Docker build, local runtime, and restart | PASS | [Docker verification](DOCKER_VERIFICATION.md) |
| Seven Sarvam integrations | PARTIALLY VERIFIED | Prior live evidence preserved. No new provider calls. |
| Full multilingual coverage | PARTIALLY VERIFIED | Existing synthetic evidence. Native-speaker checks and broader cases pending. |
| Durable database implementation | PASS | PostgreSQL and SQLite supported. PostgreSQL workflow, signed session and credit state survived app and database restarts. SQLite import verified on a new database. |
| Hosted database and public sandbox | PASS | [Hosted checks](PRODUCTION_VERIFICATION.md) passed with live AI disabled. GitHub Pages remains available. |
| Production security | PARTIALLY VERIFIED | HTTPS, secure cookies, origin enforcement, session isolation and live shutdown verified. Controlled live reviewer access remains disabled. |
| Bengali cutoff | PASS | An offline Bengali fixture asked for a threshold and executed 49, 50 and 51 against Bengali digits for 50. |
