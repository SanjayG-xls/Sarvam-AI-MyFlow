# Local Docker verification

26 December 2026 IST. Docker Desktop initially reported a missing Linux engine pipe. Starting the installed Docker Desktop restored engine access. Docker Engine 29.10.2 built the image and started the Compose service as UID 10001. The health check returned `{"status":"ok"}`.

The offline Edge smoke suite passed against the container at 1440, 768, and 360 px. A synthetic saved workflow stayed visible to the original session after a container restart, and a fresh browser session saw an empty workflow list. This verifies persistence on the local named SQLite volume. Hosted persistence and a live credit ledger restart test remain unverified.

```powershell
docker compose -p myflow-readiness build
docker compose -p myflow-readiness up -d --wait
$env:MYFLOW_TEST_URL = 'http://127.0.0.1:8000'
.venv/Scripts/python tests/browser_check.py
docker compose -p myflow-readiness restart
docker compose -p myflow-readiness up -d --wait
```
