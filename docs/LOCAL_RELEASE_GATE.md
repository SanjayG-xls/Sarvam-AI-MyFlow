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
| Hosted database and full application | BLOCKED | Authenticated Neon and Render access needed. GitHub Pages remains the public fallback. |
| Production security | PARTIALLY VERIFIED | Local production-origin, secure-cookie, session isolation, shutdown and budget tests passed. Verify HTTPS and the same controls on the public host. |
| Bengali cutoff | PASS | An offline Bengali fixture asked for a threshold and executed 49, 50 and 51 against Bengali digits for 50. |
