# Sarvam integrations

MyFlow uses server-side HTTPX adapters and the Sarvam Python SDK for Document AI. The provider key travels in the `api-subscription-key` header. The [credit ledger](CREDIT_USAGE.md) reserves cost before outbound calls, separately from actual Indus spend.

| Product and provider route | MyFlow source | Observed live evidence |
| --- | --- | --- |
| [Saaras v4](https://docs.sarvam.ai/api-reference/speech-to-text/transcribe) · `POST /speech-to-text` | [Transcription adapter](../myflow/ai.py) | Transcribed a synthetic Hindi greeting and a synthetic English command captured through the browser |
| [Sarvam 105B](https://docs.sarvam.ai/api-reference/chat/chat-completions-v2) · `POST /v2/chat/completions` | [Compiler adapter](../myflow/ai.py), [schema](../myflow/schema.py) | Returned schema-valid clarification and a new graph. The browser voice flow compiled and executed a two-step graph with a **Received** output |
| [Bulbul v4 Flash](https://docs.sarvam.ai/api-reference/text-to-speech/convert) · `POST /text-to-speech` | [Speech adapter](../myflow/ai.py) | Generated a WAV for a Hindi greeting using the configured Hindi persona |
| [Sarvam Translate](https://docs.sarvam.ai/api-reference/text/translate-text) · `POST /translate` | [Translation adapter](../myflow/ai.py) | Translated “Coordinator approval” into Tamil in a single-label request |
| [Document AI Parse](https://docs.sarvam.ai/doc-ai/parse/overview) · `POST /doc-ai/v1/job/parse` | [PDF adapter](../myflow/documents.py) | Normalized SOP parsed in 3,625 ms. [Browser extraction](screenshots/document-review.png), later reviewed-text browser compilation and sandbox execution passed |
| [Dictate clip](https://docs.sarvam.ai/api-reference/dictate/clip) · `POST /v2/dictate`, `dictate-v1-2026-11-04` | [Dictate adapter](../myflow/ai.py) | Synthetic clip returned raw and cleaned text in 1,969 ms. [Browser dictation review](screenshots/dictate-review.png), later reviewed-text browser compilation and execution passed |
| [Prism](https://docs.sarvam.ai/api-reference/decisions/systemone) · `POST /v2/systemone`, `sarvam-prism` | [Prism adapter](../myflow/ai.py) | Four classifications matched expected values in 406–437 ms. [Browser advisory review](screenshots/prism-review.png) displayed model confidence |

See the [model catalogue](https://docs.sarvam.ai/api/getting-started/models) and [documentation index](https://docs.sarvam.ai/llms.txt) for provider references.

## Review procedure

Use offline replay for a key-free walkthrough. For live calls, follow the [deployment guide](DEPLOYMENT.md#local-reviewer-mode), use synthetic sample data, and inspect the resulting graph before confirming it. The [test report](TEST_REPORT.md) distinguishes offline regression tests from earlier live checks.
