# Sarvam integration matrix

Evidence below comes from prior live verification. This readiness pass used offline tests and did not change provider contracts.

| Feature | Model and route | Evidence and scope |
| --- | --- | --- |
| Speech recognition | `saaras:v4`, `POST /speech-to-text` | Eleven synthetic language fixtures produced transcripts. Physical microphones and accent coverage require further testing. |
| Structured workflows | `sarvam-105b`, `POST /v2/chat/completions` | Typed and speech-derived score workflows, Bengali clarification, and reviewed document compilation. |
| Spoken feedback | `bulbul:v4-flash`, `POST /text-to-speech` | Eleven synthetic WAV responses parsed. Native listening review is pending. |
| Label preview | `sarvam-translate:v1`, `POST /translate` | Ten Indian-language label translations. The graph remains canonical. |
| Procedure extraction | Sarvam Vision, `POST /doc-ai/v1/job/parse` | One-page SOP parsed. Reviewed text compiled and executed in a separate run. |
| Procedure dictation | `dictate-v1-2026-11-04`, `POST /v2/dictate` | Live English synthetic clip returned raw and cleaned text. |
| Advisory review | `sarvam-prism`, `POST /v2/systemone` | Four controlled classification cases matched expectations. Results never authorize execution. |

[Source and live evidence](SARVAM_INTEGRATIONS.md) · [Language evidence](LANGUAGE_MATRIX.md) · [Sarvam documentation](https://docs.sarvam.ai/llms.txt)
