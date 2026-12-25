# Language verification

The [native-language fixtures](../tests/language_fixtures.json) ask for an exam-score workflow with an inclusive 60% cutoff. The live runner verifies the graph and checks that 59% reaches the Fail branch and 60% reaches the Pass branch. The browser also checks that the language preference persists and that switching languages fits the tested viewports. [Opt-in live runner](../tests/live_languages.py)

| Language | Live STT | Typed graph | Speech-derived graph | Translation | Localized controls | Live TTS | Execution | Voice edit | Audio / scope |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| English `en-IN` | PASS¹ | PASS | PASS | Source | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Tamil `ta-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PARTIAL² | Synthetic, live and offline UI |
| Hindi `hi-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | PARTIAL² | Synthetic, live and offline UI |
| Telugu `te-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Kannada `kn-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Malayalam `ml-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Bengali `bn-IN` | PASS | PARTIAL³ | PARTIAL³ | PASS | PASS | PASS | PASS³ | NOT TESTED | Synthetic, live and offline UI |
| Marathi `mr-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Gujarati `gu-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Punjabi `pa-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |
| Odia `od-IN` | PASS | PASS | PASS | PASS | PASS | PASS | PASS | NOT TESTED | Synthetic, live and offline UI |

1. English Saaras rendered the cutoff as “sixty.” The initial digit-only assertion flagged it as partial; the returned text preserved the value and the compiled graph used 60.
2. Tamil-English and Hindi-English **typed** edit probes asked for clarification. No resulting voice edit was verified.
3. Bengali typed and speech-derived inputs requested clarification. After an explicit 60% reply to the typed fixture, both execution branches passed. The speech-derived reply path was not separately exercised.

PASS is scoped to the stated fixture. TTS passed WAV parsing and duration checks. Native-speaker listening, real accents, dates, and dialect variation were not assessed. Localisation currently covers transcript-review controls and language preferences. Navigation, generic errors, and system-generated execution feedback remain English. The browser checks covered preference and layout across all eleven choices; they did not constitute a visual glyph audit for every script.

**Final status:** English and nine Indian languages passed the synthetic baseline pipeline. Bengali remains partial for the speech-derived pipeline. Full multilingual product QA remains partial across all languages because voice edits, native-speaker validation, and broader localization are outstanding.

Odia uses `od-IN` for REST STT, TTS, and Translate, and `or-IN` for Dictate. [Provider language coverage](https://docs.sarvam.ai/api/getting-started/supported-languages)
