import os
from pathlib import Path

base = os.getenv("MYFLOW_AUTH_TEST_URL", "http://127.0.0.1:8780").rstrip("/")
artifacts = Path(".tools/auth-review")
artifacts.mkdir(parents=True, exist_ok=True)
from playwright.sync_api import sync_playwright,expect
with sync_playwright() as p:
 b=p.firefox.launch() if os.getenv("MYFLOW_BROWSER") == "firefox" else p.chromium.launch(channel="msedge")
 for mode in ("dark","light"):
  for width in (1920,1440,1280,768,390,360,320):
   page=b.new_page(viewport={"width":width,"height":900},color_scheme=mode)
   page.goto(base + "/")
   page.locator("header a[href='/app']").click()
   expect(page).to_have_url(base + "/auth")
   expect(page.locator("#form-title")).to_have_text("Welcome back")
   assert page.evaluate("document.documentElement.scrollWidth <= innerWidth"),(mode,width)
   if width in (1440,390):
    page.wait_for_timeout(270)
    page.screenshot(path=f".tools/auth-review/signin-{width}-{mode}.png",full_page=True)
   page.close()
 q=b.new_page(viewport={"width":1440,"height":900})
 exceptions=[]
 q.on("pageerror",lambda e: exceptions.append(str(e)))
 q.goto(base + "/auth")
 q.locator("[data-mode=signup]").click()
 email="mosaic-"+__import__("uuid").uuid4().hex[:8]+"@example.test"
 q.locator("#email").fill(email)
 q.locator("#password").fill("sample-passphrase")
 q.locator("#auth-submit").click()
 expect(q.locator("#code")).to_be_visible()
 expect(q.locator("#resend")).to_be_disabled()
 q.locator("#email").fill("demo@example.test")
 q.screenshot(path=".tools/auth-review/verify.png")
 q.locator("#email").fill(email)
 q.locator("#code").fill("123456")
 q.locator("#auth-submit").click()
 expect(q.locator("#form-title")).to_have_text("Welcome back")
 q.locator("#password").fill("sample-passphrase")
 q.locator("#auth-submit").click()
 expect(q).to_have_url(base + "/app")
 expect(q.locator("#welcome")).to_be_visible()
 q.locator("#welcome-dismiss").click()
 q.locator("[data-page=builder]").click()
 expect(q.locator("#credit-stamp")).to_have_text("25 / 25 credits")
 q.screenshot(path=".tools/auth-review/workspace.png")
 q.locator("#member-controls summary").click()
 q.locator("#member-logout").click()
 expect(q).to_have_url(base + "/")
 assert not exceptions, exceptions
 print("Auth browser signup, verification, session, quota and logout passed at seven layouts in both palettes")
