"""Browser verification for the deterministic homepage and studio entry."""
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import expect, sync_playwright


def main():
    base = os.getenv("MYFLOW_TEST_URL", "http://127.0.0.1:8772").rstrip("/")
    output = Path(os.getenv("MYFLOW_HOME_ARTIFACTS", ".tools/homepage-review"))
    output.mkdir(parents=True, exist_ok=True)
    fixture = json.loads(Path("myflow/web/home/samples.json").read_text(encoding="utf-8"))
    with sync_playwright() as playwright:
        browser_name = os.getenv("MYFLOW_BROWSER", "msedge")
        browser = (playwright.firefox.launch() if browser_name == "firefox"
                   else playwright.chromium.launch(channel=browser_name))
        context = browser.new_context(viewport={"width": 1440, "height": 900}, reduced_motion="reduce")
        requests = []
        denied = []
        errors = []

        def guard(route):
            url = urlsplit(route.request.url)
            if url.netloc != urlsplit(base).netloc or url.path.startswith("/api/"):
                denied.append(route.request.url)
                route.abort()
            else:
                requests.append(url.path)
                route.continue_()

        context.route("**/*", guard)
        page = context.new_page()
        page.on("pageerror", lambda error: errors.append(str(error)))
        page.on("console", lambda message: errors.append(message.text) if message.type == "error" else None)
        page.add_init_script("""
            if (navigator.mediaDevices) navigator.mediaDevices.getUserMedia = () => {
                throw Error('Homepage attempted to open the microphone');
            };
        """)
        page.goto(base)
        page.locator("[data-play]").first.click()
        expect(page.locator("#example-title")).to_be_focused()
        slider = page.locator("#limit")
        result = page.locator("#sample-result")
        set_limit = """(e,v) => {e.value=v;e.dispatchEvent(new Event('input',{bubbles:true}));}"""
        expected = {
            "classroom": ("pass", "retry", ["pass", "pass", "retry"]),
            "shop": ("review", "record", ["review", "record", "record"]),
            "leave": ("lead", "queue", ["lead", "queue", "queue"]),
        }
        page.screenshot(path=output / "classroom-before.png")
        page.locator("#other").click()
        expect(result).to_have_attribute("data-outcome", "retry")
        expect(page.locator("#reason")).to_have_text("56% is below the 60% pass mark.")
        page.screenshot(path=output / "classroom-after.png")
        page.locator("#example-language").select_option("ta")
        page.locator("[data-scenario=shop]").click()
        page.locator("#example-language").select_option("hi")
        page.locator("[data-scenario=classroom]").click()
        expect(slider).to_have_value("60")
        expect(page.locator("#fixed-value")).to_have_text("56%")
        expect(result).to_have_attribute("data-outcome", "retry")

        for language in ["en", "ta", "hi"]:
            page.locator("#example-language").select_option(language)
            for scenario in fixture["scenarios"]:
                name = scenario["id"]
                first, second, adjacent = expected[name]
                page.locator(f"[data-scenario={name}]").click()
                page.locator("#reset").click()
                expect(result).to_have_attribute("data-outcome", first)
                page.locator("#other").click()
                expect(result).to_have_attribute("data-outcome", second)
                copy = scenario["copy"][language]
                for index, value in enumerate(range(-1, 2)):
                    limit = scenario["value"] + value * scenario["step"]
                    slider.evaluate(set_limit, limit)
                    expect(result).to_have_attribute("data-outcome", adjacent[index])
                    formatted = f"{limit:,}" if name == "shop" else str(limit)
                    expect(page.locator("#reason")).to_contain_text(formatted)
                    expect(page.locator("#reason")).not_to_be_empty()
                    assert not any(token in page.locator("#laboratory").inner_text()
                                   for token in ("{limit}", "{value}", "{limitUnit}", "NaN", "%%", "₹₹"))
                if name == "leave":
                    slider.evaluate(set_limit, 1)
                    expect(page.locator("#limit-output")).to_have_text("1 " + fixture["dayForms"][language]["valueUnit"][0])
                assert copy["title"] in page.locator(".choice-list").first.inner_text()
        page.locator("#example-language").select_option("ta")
        page.locator("[data-scenario=classroom]").click()
        slider.evaluate(set_limit, 60)
        page.locator("#laboratory").screenshot(path=output / "tamil-result.png")
        page.locator("#steps").click()
        expect(page.locator("#guide-title")).to_be_focused()
        page.locator("#guide-next").click()
        page.keyboard.press("Escape")
        expect(page.locator("#steps")).to_be_focused()
        page.locator("[data-story=flow]").click()
        expect(page.locator("#story-result")).to_have_text(page.locator("#reason").inner_text())
        page.locator("[data-walk='2']").click()
        page.locator("#example-edit").click()
        expect(slider).to_have_value("50")
        page.locator("#undo-example").click()
        expect(slider).to_have_value("60")
        page.locator(".prefs summary").click()
        page.locator("[data-mf-value=dark]").click()
        expect(page.locator("html")).to_have_attribute("data-mf-theme", "dark")
        page.keyboard.press("Escape")
        page.locator("[data-scenario=shop]").click()
        page.locator("#laboratory").screenshot(path=output / "dark-shop.png")
        page.reload()
        expect(page.locator("html")).to_have_attribute("data-mf-theme", "dark")
        assert not context.cookies(), context.cookies()
        assert not denied, denied
        assert not errors, errors
        print(f"Homepage interaction suite: {len(requests)} same-origin static requests, 0 API/external requests")

        for color in ["dark", "light"]:
            for width in [320, 390, 768, 1024, 1440]:
                width_context = browser.new_context(
                    viewport={"width": width, "height": 900}, color_scheme=color,
                    has_touch=width < 600, reduced_motion="reduce",
                )
                width_context.route("**/*", guard)
                view = width_context.new_page()
                view.goto(base)
                view.locator("#example-language").select_option("ta")
                view.locator("[data-scenario=leave]").click()
                assert view.evaluate("document.documentElement.scrollWidth <= innerWidth"), (width, color)
                if width == 390:
                    view.locator(".mobile-nav summary").tap()
                    view.keyboard.press("Escape")
                    expect(view.locator(".mobile-nav summary")).to_be_focused()
                if width in (390, 1440):
                    view.evaluate("scrollTo(0, 0)")
                    view.screenshot(path=output / f"hero-{width}-{color}.png")
                width_context.close()

        context.unroute("**/*", guard)
        page.locator("header a[href='/app']").click()
        expect(page).to_have_url(base + "/auth")
        expect(page.locator("#form-title")).to_have_text("Welcome back")
        page.go_back()
        expect(page.locator("#hero-title")).to_be_visible()
        page.locator(".invitation a[href='/app']").click()
        expect(page).to_have_url(base + "/auth")
        page.goto(base + "/?workflow=example")
        expect(page.locator("#form-title")).to_have_text("Welcome back")

        native = browser.new_context(java_script_enabled=False)
        plain = native.new_page()
        plain.goto(base)
        plain.locator("header a[href='/app']").click()
        expect(plain).to_have_url(base + "/auth")
        assert not denied, denied
        print("Five widths in both themes and all tested links reached the workspace sign-in boundary.")


if __name__ == "__main__":
    main()
