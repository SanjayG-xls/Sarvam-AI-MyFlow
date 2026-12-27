# Mosaic workspace redesign

27 December 2026 IST. The new creation panel follows the supplied Mosaic mockup with a cobalt sidebar, dotted ivory canvas, centered input panel, and pastel examples. Existing graph controls and storage routes remain in use. The active toolbar groups input, workflow review, run, and advanced controls.

## Interactions

- Speak uses the existing recorder with an elapsed timer, cancellation, and a waveform driven by microphone samples. The raw and cleaned transcript remain reviewable. Refinement sends the same clip to Dictate only after confirmation.
- Type uses a multiline draft saved locally. Upload reads text locally and offers one-page PDFs through the existing reviewer-gated Document AI route. Extracted instructions open for editing before submission.
- Examples load executable sandbox graphs without provider calls. The tour highlights actual controls, and closing it restores the original workspace. It verifies the sample threshold by changing it from 50% to 60%.
- The interface uses restrained CSS transitions, reduced-motion support, and optional synthesized tap feedback. Sounds are off by default.
- The language preference and existing transcript translations are retained. New primary controls are translated for the eleven existing language choices. Welcome, tutorial, and extended messages still need translation and native-speaker review.

## Verification

- The existing Edge smoke suite passed at 1440, 768, and 360 px.
- The new Mosaic browser suite tested welcome persistence, text and document entry, sandbox creation, tour replay and completion, threshold editing, both sandbox outcomes, and no paid onboarding requests. Creation layout was tested from 320 to 1920 px.
- Recording screenshots use a simulated microphone with an actual captured signal and a mocked Saaras response. Live integrations were not called for this redesign.
- Compared the rendered desktop creation panel and condition spotlight with the supplied mockup. The existing canvas keeps its vertical layout and actual node types. Full accessibility audit, hardware microphone validation, and production rollout are pending.

[Speak](screenshots/mosaic/speak.png) · [Type](screenshots/mosaic/type.png) · [Upload](screenshots/mosaic/upload.png) · [Recording](screenshots/mosaic/recording.png) · [Transcript](screenshots/mosaic/transcript.png) · [Welcome](screenshots/mosaic/welcome.png) · [Language tour](screenshots/mosaic/tour-language.png) · [Input tour](screenshots/mosaic/tour-input.png) · [Condition tour](screenshots/mosaic/tour-condition.png) · [Toolbar](screenshots/mosaic/active.png) · [Execution](screenshots/mosaic/execution.png) · [Completion](screenshots/mosaic/tour-completion.png) · [Mobile](screenshots/mosaic/mobile.png) · [Mobile tour](screenshots/mosaic/mobile-tour.png)
