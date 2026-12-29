"""Offline Chromium smoke test against a running MyFlow instance."""
import os
from pathlib import Path

from playwright.sync_api import expect, sync_playwright


def main():
    base = os.getenv("MYFLOW_TEST_URL", "http://127.0.0.1:8000").rstrip("/") + "/app"
    artifacts = Path("docs/screenshots")
    artifacts.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as playwright:
        edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
        browser = playwright.chromium.launch(executable_path=edge if edge.exists() else None)
        for width, height, label in [(1440, 960, "desktop"), (768, 1024, "tablet"), (360, 800, "phone")]:
            page = browser.new_page(viewport={"width": width, "height": height})
            page.add_init_script("localStorage.setItem('myflow-onboarding-v1', 'done')")
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(base)
            expect(page.get_by_role("button", name="Coordinator approval Review")).to_be_visible()
            assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
            language = page.get_by_label("Recording language")
            for value in ["ta-IN", "hi-IN", "te-IN", "kn-IN", "ml-IN", "bn-IN", "mr-IN",
                          "gu-IN", "pa-IN", "od-IN"]:
                language.select_option(value)
                expect(page.locator("#transcript-review")).to_have_attribute("lang", value)
                assert page.evaluate("document.documentElement.scrollWidth === innerWidth")
                assert page.evaluate("localStorage.getItem('myflow-language')") == value
            language.select_option("en-IN")
            page.screenshot(path=artifacts / f"{label}.png", full_page=True)
            if label == "desktop":
                for outcome, expected in [("Approve", "Send confirmation"),
                                          ("Request revisions", "Send revision request")]:
                    page.get_by_role("button", name="Test run").click()
                    page.get_by_role("button", name="Start sandbox run").click()
                    page.get_by_role("button", name=outcome, exact=True).click()
                    expect(page.locator(".outbox").first).to_contain_text(expected)
                    page.get_by_role("button", name="Builder").click()
                page.get_by_role("textbox", name="Workflow instruction").fill("Add a reminder before approval")
                page.get_by_role("button", name="Preview instruction").click()
                expect(page.get_by_text("Add Reminder before approval", exact=True)).to_be_visible()
                page.get_by_role("button", name="Confirm change").click()
                expect(page.locator(".node[data-id=reminder]")).to_be_visible()
                page.get_by_role("button", name="Undo").click()
                expect(page.locator(".node[data-id=reminder]")).to_have_count(0)
                page.get_by_role("button", name="Redo").click()
                expect(page.locator(".node[data-id=reminder]")).to_be_visible()
                page.get_by_role("button", name="Publish", exact=False).first.click()
                page.get_by_role("button", name="Publish revision").click()
                expect(page.get_by_role("status")).to_contain_text("Published revision")
                page.get_by_role("button", name="Workflows").click()
                expect(page.get_by_text("Published · Revision 1")).to_be_visible()
                check_clarification(page)
            assert not errors, errors
            page.close()
        browser.close()
    print("Browser smoke passed at 1440, 768 and 360 px")


def check_clarification(page):
    """Exercise the browser's clarification state without spending credits."""
    page.route("**/api/credits", lambda route: route.fulfill(json={"estimated_reserved": 0}))
    requests = []

    def compile_reply(route):
        requests.append(route.request.post_data_json)
        if len(requests) == 1:
            route.fulfill(json={"status": "needs_clarification", "summary": "",
                                "questions": ["Which reviewer should approve?"]})
        else:
            route.fulfill(json={"status": "ready", "summary": "Keep the existing review step.",
                                "graph": requests[0]["graph"]})

    page.route("**/api/live/compile", compile_reply)
    page.on("dialog", lambda dialog: dialog.accept())
    page.get_by_role("button", name="Settings").click()
    page.get_by_label("Reviewer token").fill("test-token")
    page.get_by_role("button", name="Use token for this tab").click()
    expect(page.get_by_text("Live Sarvam", exact=True)).to_be_visible()
    page.get_by_role("button", name="Builder").click()
    instruction = page.get_by_role("textbox", name="Workflow instruction")
    instruction.fill("Review the new request")
    page.get_by_role("button", name="Preview instruction").click()
    expect(page.get_by_text("Which reviewer should approve?", exact=True)).to_be_visible()
    page.get_by_role("textbox", name="Your answer").fill("The coordinator")
    page.get_by_role("button", name="Submit answer").click()
    expect(page.get_by_role("heading", name="Review change")).to_be_visible()
    assert "Review the new request" in requests[1]["text"]
    assert "The coordinator" in requests[1]["text"]
    page.route("**/api/live/parse-document", lambda route: route.fulfill(json={
        "text": "Collect the request and send it for approval.", "page": 1, "truncated": False,
    }))
    page.locator("#advanced-options summary").click()
    page.get_by_role("button", name="Import procedure").click()
    page.get_by_label("Procedure file").set_input_files("examples/event-sop.pdf")
    page.get_by_role("button", name="Use typed instruction").click()
    expect(instruction).to_have_value("Collect the request and send it for approval.")
    expect(page.get_by_role("status")).to_contain_text("Page 1")
    page.route("**/api/live/transcribe", lambda route: route.fulfill(json={
        "transcript": "Save the request.",
    }))
    page.locator("#audio-file").set_input_files({
        "name": "test.wav", "mimeType": "audio/wav", "buffer": b"RIFF",
    })
    expect(page.get_by_role("heading", name="Review transcript")).to_be_visible()
    transcript = page.get_by_label("Edit what Sarvam heard")
    expect(transcript).to_have_value("Save the request.")
    transcript.fill("Save the revised request.")
    page.get_by_role("button", name="Submit transcript").click()
    expect(page.get_by_role("heading", name="Review change")).to_be_visible()
    expect(page.get_by_role("heading", name="Review transcript")).to_be_hidden()
    assert requests[-1]["text"] == "Save the revised request."
    page.unroute("**/api/live/transcribe")
    page.route("**/api/live/transcribe", lambda route: route.fulfill(json={"transcript": " "}))
    page.locator("#audio-file").set_input_files({
        "name": "silence.wav", "mimeType": "audio/wav", "buffer": b"RIFF",
    })
    expect(page.get_by_role("heading", name="Review transcript")).to_be_visible()
    expect(page.get_by_text("No speech was detected.", exact=False)).to_be_visible()
    expect(transcript).to_have_value("")
    page.route("**/api/live/dictate", lambda route: route.fulfill(json={
        "transcript": "Record the reminder before approval.",
        "raw_transcript": "Um, approval, sorry, reminder first.",
        "degraded": False,
    }))
    page.get_by_label("Voice input mode").select_option("dictate")
    page.locator("#audio-file").set_input_files({
        "name": "procedure.wav", "mimeType": "audio/wav", "buffer": b"RIFF",
    })
    expect(transcript).to_have_value("Record the reminder before approval.")
    page.get_by_text("Original dictation transcript", exact=True).click()
    expect(page.get_by_text("Um, approval, sorry, reminder first.", exact=True)).to_be_visible()
    page.route("**/api/live/review", lambda route: route.fulfill(json={
        "choice": "missing_value", "description": "A passing score is missing.", "confidence": 0.80,
    }))
    page.get_by_role("button", name="Check my workflow").click()
    expect(page.locator("#prism-result")).to_contain_text("Model confidence 80%")


if __name__ == "__main__":
    main()
