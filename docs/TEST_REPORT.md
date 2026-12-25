# Test report

Verified locally on 25 December 2026 IST. Regression tests use offline replay or mocked provider responses.

| Check | Result |
| --- | --- |
| `python -m pytest -q` | 16 passed. Covers the previous graph, execution, and browser-session behavior, plus Dictate and Prism request contracts and the local reviewer rate limit. |
| `python tests/browser_check.py` | Passed on Edge at 1440, 768, and 360 px. Exercised approval and revision outcomes, edit preview, undo and redo, publish and reopen, mocked transcript and clarification, and mocked PDF import. |
| `python -m pip check` | No broken requirements. |

Starlette emitted a test-client deprecation warning about its HTTPX integration. For browser checks, install `requirements-dev.txt` alongside `requirements.txt`, then run the app locally. The browser script uses Edge if installed at the standard Windows path. On Linux, install Playwright Chromium with `python -m playwright install chromium`.

## Live evidence

Earlier live checks verified Saaras, 105B, Bulbul, and Translate. The pre-deployment round added a completed Document AI parse, Dictate raw and cleaned text, and four Prism classification cases. The first browser PDF and Dictate compile attempts hit graph validation errors. With the refined compiler prompt, reviewed text from each passed a separate browser compile, confirmation, and approval run. [Integration evidence](SARVAM_INTEGRATIONS.md) · [Pre-deployment report](PRE_DEPLOYMENT_REPORT.md)

Hosted deployment, Docker execution, physical microphone coverage, a formal accessibility audit, and full Indian-language workflow validation remain pending.

## Documentation captures

The [README images](../assets/readme/) come from a running offline instance with fresh SQLite data. The GIF shows the prepared reminder edit, a real waiting approval, and the resulting local outbox. The capture made no live provider requests.
