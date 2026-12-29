"""Verify fresh onboarding and the offline exam workflow in Edge/Chromium."""
import os
import math
import struct
import tempfile
import wave
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    base = os.getenv("MYFLOW_TEST_URL", "http://127.0.0.1:8000").rstrip("/") + "/app"
    captures = Path("docs/screenshots/mosaic")
    captures.mkdir(parents=True, exist_ok=True)
    edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=edge if edge.exists() else None)
        page = browser.new_page(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        live_calls = []
        errors = []
        page.on("request", lambda request: live_calls.append(request.url) if "/api/live/" in request.url else None)
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.goto(base)
        expect(page.get_by_role("dialog", name="Welcome to MyFlow!")).to_be_visible()
        page.screenshot(path=captures / "welcome.png")
        page.get_by_role("button", name="I'll explore myself").click()
        expect(page.get_by_role("heading", name="What would you like to automate?")).to_be_visible()
        page.screenshot(path=captures / "speak.png")
        page.get_by_role("button", name="Type Write instructions").click()
        draft = page.get_by_label("Describe your task")
        draft.fill("Exam pass/fail at 50%")
        page.screenshot(path=captures / "type.png")
        page.get_by_role("button", name="Upload Use a document").click()
        page.screenshot(path=captures / "upload.png")
        page.locator("#creation-document").set_input_files({
            "name": "example.txt", "mimeType": "text/plain", "buffer": b"Exam pass/fail at 50%",
        })
        expect(draft).to_have_value("Exam pass/fail at 50%")
        page.get_by_role("button", name="Create my workflow").click()
        page.get_by_role("button", name="Confirm change").click()
        expect(page.locator("[data-id=check]")).to_be_visible()
        page.screenshot(path=captures / "active.png")
        page.get_by_role("button", name="Help").click()
        expect(page.get_by_role("heading", name="Use the language you know best")).to_be_visible()
        page.screenshot(path=captures / "tour-language.png")
        next_step = page.get_by_role("button", name="Next", exact=True)
        next_step.click()
        page.screenshot(path=captures / "tour-input.png")
        for _ in range(4):
            next_step.click()
        expect(page.get_by_role("heading", name="Make it work your way")).to_be_visible()
        page.locator("[data-id=check]").click()
        threshold = page.get_by_label("Pass percentage")
        threshold.fill("60")
        page.get_by_role("button", name="Apply step edits").click()
        expect(page.locator("[data-id=check]")).to_contain_text("60%")
        page.screenshot(path=captures / "tour-condition.png")
        page.get_by_role("button", name="Close guided tour").click()
        page.locator("[data-id=check]").click()
        expect(threshold).to_have_value("50")
        threshold.fill("60")
        page.get_by_role("button", name="Apply step edits").click()
        for score, outcome in [("59", "Fail"), ("60", "Pass")]:
            page.get_by_role("button", name="Run workflow", exact=True).click()
            page.get_by_label("Score percentage").fill(score)
            page.get_by_role("button", name="Start sandbox run").click()
            expect(page.locator(".outbox").first).to_contain_text(outcome)
            if outcome == "Pass":
                page.screenshot(path=captures / "execution.png")
            page.get_by_role("button", name="Builder").click()
        page.reload()
        expect(page.get_by_role("dialog", name="Welcome to MyFlow!")).to_be_hidden()
        page.get_by_role("button", name="Help").click()
        for _ in range(7):
            next_step.click()
        expect(page.get_by_role("heading", name="You created your first workflow!")).to_be_visible()
        page.screenshot(path=captures / "tour-completion.png")
        page.get_by_role("button", name="Keep exploring").click()
        assert not live_calls, live_calls
        assert not errors, errors
        for width in (1920, 1366, 1024, 768, 430, 390, 360, 320):
            mobile = browser.new_page(viewport={"width": width, "height": 844}, reduced_motion="reduce")
            mobile.goto(base)
            mobile.get_by_role("button", name="I'll explore myself").click()
            assert mobile.evaluate("document.documentElement.scrollWidth === innerWidth"), width
            if width == 390:
                mobile.screenshot(path=captures / "mobile.png", full_page=True)
                mobile.get_by_role("button", name="Help").click()
                mobile.screenshot(path=captures / "mobile-tour.png")
            mobile.close()
        browser.close()
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "microphone.wav"
            with wave.open(str(source), "wb") as clip:
                clip.setparams((1, 2, 16000, 0, "NONE", "not compressed"))
                clip.writeframes(b"".join(struct.pack("<h", int(4000 * math.sin(i * .12)))
                                          for i in range(16000 * 4)))
            mock_browser = playwright.chromium.launch(executable_path=edge if edge.exists() else None, args=[
                "--use-fake-device-for-media-stream", "--use-fake-ui-for-media-stream",
                "--use-file-for-fake-audio-capture=" + str(source),
            ])
            recording = mock_browser.new_page(viewport={"width": 1440, "height": 900},
                                              permissions=["microphone"])
            recording.route("**/api/credits", lambda route: route.fulfill(json={"local_reviewer": True}))
            recording.route("**/api/live/transcribe", lambda route: route.fulfill(
                json={"transcript": "Create an exam pass/fail workflow at 50%."}))
            recording.on("dialog", lambda dialog: dialog.accept())
            recording.goto(base)
            recording.get_by_role("button", name="I'll explore myself").click()
            recording.get_by_role("button", name="Record a voice command").click()
            stop = recording.get_by_role("button", name="Stop recording")
            expect(stop).to_be_visible()
            expect(recording.locator("#recording-wave")).to_be_visible()
            expect(recording.locator("#recording-time")).to_contain_text("1 / 25 seconds")
            recording.screenshot(path=captures / "recording.png")
            stop.click()
            expect(recording.get_by_label("Edit what Sarvam heard")).to_have_value(
                "Create an exam pass/fail workflow at 50%.")
            recording.screenshot(path=captures / "transcript.png")
            mock_browser.close()
    print("Mosaic onboarding, document import, exam execution and responsive checks passed.")


if __name__ == "__main__":
    main()
