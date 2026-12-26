# Production verification

26 December 2026 IST. The public app runs as one Docker web service on Render Free in Singapore. PostgreSQL uses the owner's existing Neon Free project in the Singapore region. Live Sarvam is disabled. [Hosted app](https://myflow-g5cr.onrender.com/) · [GitHub Pages fallback](https://sanjayg-xls.github.io/Sarvam-AI-MyFlow/)

| Check | Result |
| --- | --- |
| Current Neon project | CLI verified project and organization ownership. TLS PostgreSQL connection succeeded. |
| PostgreSQL state | Schema initialized. A synthetic workflow and its signed session survived app recreation. A fresh session saw no saved workflows. |
| Credit ledger | Copied 121 historical entries totaling 346 local reservation units into the empty hosted ledger. No provider calls or ceiling changes. |
| Render deployment | Docker deployment from readiness/final was reported live. Offline GitHub verification passed. |
| Hosted security | HTTPS health check, Secure and HttpOnly cookies with SameSite Strict, cross-origin POST rejection, blocked live AI, and no public .env route passed. |
| Hosted browser | Edge at 390 and 1440 px loaded the graph and completed approval and revision branches. No browser page errors were observed. |
| Restart | Render accepted the manual restart. Follow-up checks found the saved workflow and signed session and confirmed the same credit ledger count and total. |

The free service may sleep and cold start. Live reviewer access remains disabled until spend is reconciled and separately authorized. Neon MCP is registered in Codex and still requires its separate OAuth sign-in. Local CLI authentication is already working. [Render Free limits](https://render.com/docs/free) · [Neon Free limits](https://neon.com/docs/introduction/plans)
