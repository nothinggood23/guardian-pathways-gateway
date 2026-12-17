"""Real Chromium acceptance smoke test; saves screenshots to browser-artifacts/."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=os.environ.get("BROWSER_BASE","http://127.0.0.1:18000")
OUT=Path("browser-artifacts")
OUT.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True)
    for label,viewport in [("desktop",{"width":1440,"height":900}),("mobile",{"width":390,"height":844})]:
        page=browser.new_page(viewport=viewport,device_scale_factor=1)
        errors=[]
        page.on("pageerror",lambda error: errors.append(str(error)))
        page.goto(BASE+"/login",wait_until="networkidle")
        assert page.get_by_role("heading",name="Guardian Pathways — simulation login").is_visible()
        assert page.locator("input[name=username]").is_visible()
        page.screenshot(path=str(OUT/f"{label}-login.png"),full_page=True)
        page.locator("input[name=username]").fill("admin")
        page.locator("input[name=password]").fill("browser-test-password")
        page.get_by_role("button",name="Sign in").click()
        page.wait_for_url(BASE+"/")
        assert page.get_by_role("heading",name="Guardian Pathways",exact=True).is_visible()
        assert "FICTIONAL SIMULATION ONLY" in page.locator("body").inner_text()
        assert page.get_by_role("link",name="Staff administration").is_visible()
        page.screenshot(path=str(OUT/f"{label}-dashboard.png"),full_page=True)
        page.get_by_role("link",name="Financial operations").click()
        assert page.get_by_role("heading",name="Financial operations").is_visible()
        page.screenshot(path=str(OUT/f"{label}-finance.png"),full_page=True)
        for route,heading,slug in [("/staff","Staff administration","staff"),("/staff/mfa","Set up authenticator","mfa-setup"),("/staff/password","Change staff password","password")]:
            page.goto(BASE+route)
            assert page.get_by_role("heading",name=heading).is_visible()
            page.screenshot(path=str(OUT/f"{label}-{slug}.png"),full_page=True)
        assert not errors,errors
        page.close()
    browser.close()
print("Chromium desktop/mobile acceptance passed; screenshots saved.")
