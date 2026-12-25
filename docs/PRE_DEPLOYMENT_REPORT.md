# MyFlow pre-deployment report

**25 December 2026 IST · Local verification only · Approval required before deployment**

## Baseline and outcome

At baseline, four Sarvam products had live evidence. Document AI had reported terminal failure, Dictate and Prism were absent, and language evidence was limited to an English workflow, a Hindi speech round-trip, and a Tamil label translation. Fourteen offline tests had passed previously. The existing reservation ceiling had been reached at 250 local units; the user confirmed an Indus balance of 1,099 before this verification round.

The update adds reviewer-facing Dictate and Prism controls, PDF normalization and diagnostics, eleven language selections, localized transcript controls, and transactional live request throttling. Priorities before hosting are complete browser verification on the final build, remaining language work, and a hosting decision that accounts for database persistence.

## Sarvam results

| Product | Endpoint and model | Verification and code |
| --- | --- | --- |
| Saaras | `POST /speech-to-text`, `saaras:v4` | Live synthetic transcripts in all eleven fixtures. [Adapter](../myflow/ai.py) |
| Sarvam 105B | `POST /v2/chat/completions`, `sarvam-105b` | Live typed and spoken-derived graphs, execution assertions, and Bengali clarification. [Adapter](../myflow/ai.py) |
| Bulbul | `POST /text-to-speech`, `bulbul:v4-flash` | Eleven live WAV responses parsed and checked for duration. Native listening pending. [Adapter](../myflow/ai.py) |
| Translate | `POST /translate`, `sarvam-translate:v1` | Ten live step-label translations. Graph semantics remain separate from the preview. [Adapter](../myflow/ai.py) |
| Document AI | `POST /doc-ai/v1/job/parse`, Sarvam Vision | Live job completed, browser displayed extracted content, and a subsequent 105B compile of that procedure executed both approval branches. [Adapter](../myflow/documents.py) |
| Dictate | `POST /v2/dictate`, `dictate-v1-2026-11-04` | Live raw and cleaned results. Dictate removed a filler in the first fixture. The reviewed procedure needed clarification, then compiled with the reminder before approval and executed both branches. [Adapter](../myflow/ai.py) |
| Prism | `POST /v2/systemone`, `sarvam-prism` | Four controlled live adapter cases matched expected classifications. A separate browser advisory review rendered confidence. [Adapter](../myflow/ai.py) |

## Document AI diagnosis

The original submission was accepted and reached terminal `failed` after 3,141 ms. The older adapter did not capture a provider job identifier or failure code. The original cause cannot be attributed to the PDF, SDK, or provider infrastructure from that evidence. SDK 0.1.52 matches the documented minimum and the existing multipart file, language, output format, poll, and ZIP download routes match the provider quickstart.

A normalized one-page event SOP completed in 3,625 ms. The adapter now normalizes PDFs, records job and machine-readable error diagnostics in the private ledger where available, disables SDK retries, bounds polling and downloads, and enforces a one-page input. The browser displayed the actual extracted SOP. Its initial compile returned HTTP 422 on the earlier prompt. With clearer graph constraints, the extracted SOP compiled and both branches produced their expected sandbox outputs. In a separate browser pass, reviewed SOP and Dictate text each compiled, were confirmed, and ran through approval to an outbox record. Image upload and a cancelable browser job timeline remain pending. [Quickstart](https://docs.sarvam.ai/doc-ai/getting-started/quickstart-api)

## Multilingual results

[Complete language matrix](LANGUAGE_MATRIX.md). English and nine Indian languages passed typed and speech-derived exam workflows on synthetic fixtures after the compiler prompt improvement. Bengali needed an explicit clarification for a passing graph. All eleven WAVs parsed and all ten Indian translation previews returned text. Localized controls and preference persistence passed browser smoke checks. The definition of complete language verification remains unmet for real accents, voice edits, broader localized UI, and some semantic checks.

## Testing

- `python -m pytest -q` passed 16 tests, with no failures or skips. Starlette emitted its existing HTTPX test-client deprecation warning.
- `MYFLOW_TEST_URL=http://127.0.0.1:8021 python tests/browser_check.py` passed on Edge at desktop, tablet, and phone widths against an offline local server. The browser suite covers language selection, mocked Dictate and Prism, transcript and document review, replay, publication, and both approval branches.
- `python -m tests.live_verification --live …` and `python -m tests.live_languages --live …` are explicit paid probes. Routine regression tests use mocks.
- The initial live language round produced clarification or invalid graph responses for many exam fixtures. The prompt recheck reused captured speech transcripts and recorded the results separately.

## Security and credits

Provider credentials remain server-side, excluded by ignore rules, and required for reviewer operations. Live actions are limited to eight requests per browser namespace and twenty globally per UTC minute. The counters and credit reservations use SQLite transactions. The app bounds upload size and live request length, validates graphs, sanitizes diagnostics, and uses bounded document polling. Prism reads a proposal and returns advice; it cannot approve or execute it. Outputs continue to target the local sandbox. Exact repeat provider requests are deduplicated; the process keeps a small, short-lived TTS and translation cache. HTTP 402 is never retried.

The last user-confirmed Indus reading was **1,099 credits** before this phase. Actual provider debits after this batch are unconfirmed. Cumulative local reservations reached **346 of 350 units**, including 96 units reserved in this phase. **350 credits remain protected** against the last confirmed Indus reading. [Credit details](CREDIT_USAGE.md)

Remaining security work for a public host includes edge throttling before multipart processing, storage retention, deployment origin and cookie verification, and an isolated reviewer token. Uploaded recordings and PDFs are processed for a request; they are not added to the workspace or workflow database by the routes.

## Deployment decision

**Not ready for public deployment.** The unresolved release items are the remaining multilingual tests, hosted security checks, Docker runtime verification, and persistent hosting. A zero-cost **temporary** sandbox preview is feasible in principle on a Render Free web service with disposable SQLite data and no public reviewer token. Free Render web services lack persistent disks, so the current SQLite architecture cannot promise persistent zero-cost hosting there. A durable target needs a persistent volume or a separately validated datastore migration. No host was provisioned. [Render Free constraints](https://render.com/docs/free) · [Deployment guide](DEPLOYMENT.md)
