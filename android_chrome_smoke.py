"""Release smoke on real Android Chrome over adb CDP; never use participant data."""
import json
import os
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

from playwright.sync_api import sync_playwright


def loopback(value):
    parsed = urlparse(value)
    if parsed.scheme != "http" or parsed.hostname not in ("127.0.0.1", "localhost") or parsed.path not in ("", "/"):
        raise ValueError("Use only a disposable loopback server or CDP endpoint")
    return value.rstrip("/")


def login(page, base, username, password):
    page.goto(base + "/login")
    page.get_by_label("Username", exact=True).fill(username)
    page.get_by_label("Password", exact=True).fill(password)
    page.get_by_role("button", name="Sign in", exact=True).click()
    page.wait_for_url(base + "/")


def menu(page):
    disclosure = page.locator(".guardian-nav summary")
    if not disclosure.evaluate("(summary) => summary.parentElement.open"):
        disclosure.click()
    return page.get_by_role("navigation", name="Primary navigation")


def run():
    cdp = loopback(os.environ.get("ANDROID_CHROME_CDP", "http://127.0.0.1:9222"))
    base = loopback(os.environ.get("ANDROID_FIXTURE_URL", "http://127.0.0.1:18000"))
    out = Path(os.environ.get("ANDROID_ARTIFACTS", "android-browser-artifacts"))
    out.mkdir(exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp(cdp, timeout=20000)
        context = browser.contexts[0]
        page = context.new_page()
        page.set_default_timeout(12000)
        page.goto(base + "/login")
        evidence = page.evaluate("""() => ({ua:navigator.userAgent,
            cssWidth:innerWidth, cssHeight:innerHeight, maxTouchPoints:navigator.maxTouchPoints})""")
        assert all(v in evidence["ua"] for v in ("Android","Chrome/","Mobile")), evidence
        assert "; wv)" not in evidence["ua"] and evidence["maxTouchPoints"] > 0, evidence
        assert evidence["cssWidth"] <= 600, evidence
        login(page,base,"admin","browser-test-password")
        menu(page).get_by_role("link",name="Team management",exact=True).click()
        page.wait_for_url(base+"/staff")
        assert page.get_by_role("heading",name="Team management",exact=True).is_visible()
        user="android_demo_"+uuid4().hex[:8]
        password="fake-android-worker-password"
        create=page.locator("form").filter(has=page.get_by_role("button",name="Create",exact=True))
        create.locator("input[name=username]").fill(user)
        create.locator("input[name=password]").fill(password)
        create.locator("select[name=role]").select_option("case_manager")
        create.get_by_role("button",name="Create",exact=True).click()
        assert page.get_by_text(user,exact=False).count()>0
        menu(page).get_by_role("link",name="Participants",exact=True).click()
        page.get_by_role("link",name="Fictional Participant A",exact=True).click()
        profile=page.url.split("#",1)[0]
        grant=page.get_by_role("button",name="Assign "+user,exact=True)
        revoke=page.get_by_role("button",name="Remove assignment for "+user,exact=True)
        grant.click()
        assert revoke.is_visible()
        revoke.click()
        assert grant.is_visible()
        grant.click()
        assert revoke.is_visible()
        page.screenshot(path=str(out/"android-assignment.png"))
        context.clear_cookies()
        login(page,base,user,password)
        nav=menu(page)
        assert nav.get_by_role("link",name="Team management",exact=True).count()==0
        assert nav.get_by_role("link",name="Financial overview",exact=True).count()==0
        nav.get_by_role("link",name="Participants",exact=True).click()
        page.wait_for_url(base+"/#participants-panel")
        assert page.get_by_role("heading",name="Participants",exact=True).is_visible()
        page.get_by_role("link",name="Fictional Participant A",exact=True).click()
        assert page.url.split("#",1)[0]==profile
        assert page.get_by_role("link",name="Documents and reminders",exact=True).is_visible()
        assert page.goto(base+"/staff").status==403
        assert page.goto(base+"/finance").status==403
        page.goto(profile)
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        page.screenshot(path=str(out/"android-manager.png"))
        # The assigned manager prepares one built-in sample; no file or free text.
        participant_password = "android-synthetic-participant-only"
        page.get_by_label("New demo portal password", exact=True).fill(participant_password)
        page.get_by_role("button", name="Set or reset demo password", exact=True).click()
        page.get_by_role("link", name="Documents and reminders", exact=True).click()
        page.get_by_label("Sample document", exact=True).select_option("orientation-v1")
        page.get_by_role("button", name="Create request and draft", exact=True).click()
        page.get_by_role("button", name="Approve reminder", exact=True).click()

        def participant_login():
            context.clear_cookies()
            page.goto(base + "/participant/login")
            page.get_by_label("Case number", exact=True).fill(profile.rsplit("/", 1)[-1])
            page.get_by_label("Password", exact=True).fill(participant_password)
            page.get_by_role("button", name="Sign in", exact=True).click()
            page.wait_for_url(base + "/participant")
            assert page.get_by_role("heading", name="Fictional Participant A", exact=True).is_visible()

        participant_login()
        assert page.goto(profile + "/documents").status == 403
        page.goto(base + "/participant")
        page.get_by_role("link", name="Documents and reminders", exact=True).click()
        assert page.get_by_text("Friendly reminder:", exact=False).is_visible()
        assert page.locator("input[type=file]").count() == 0
        page.get_by_role("button", name="Submit sample: Sample orientation form", exact=True).click()
        assert page.get_by_role("status").get_by_text("Fictional sample received.").is_visible()
        assert page.get_by_text("No active reminders.", exact=False).is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        page.screenshot(path=str(out / "android-participant-sample.png"))
        page.get_by_role("navigation", name="Workspace", exact=True).get_by_role(
            "link", name="Participant home"
        ).click()
        page.get_by_role("link", name="Program check-ins", exact=True).click()
        page.get_by_role("button", name="Submit orientation check-in", exact=True).click()
        assert page.get_by_text("Awaiting staff review", exact=True).is_visible()

        context.clear_cookies()
        login(page, base, user, password)
        page.goto(profile)
        page.get_by_role("link", name="Program check-ins", exact=True).click()
        page.get_by_role("button", name="Acknowledge orientation check-in", exact=True).click()
        participant_login()
        assert page.get_by_text("Orientation — Pending", exact=True).is_visible()
        page.get_by_role("link", name="Program check-ins", exact=True).click()
        assert page.get_by_text("Acknowledged", exact=True).is_visible()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
        page.screenshot(path=str(out / "android-participant-checkin.png"))
        page.get_by_role("link", name="Participant home", exact=True).click()
        page.get_by_role("button", name="Sign out", exact=True).click()
        page.wait_for_url(base + "/login")
        assert page.goto(base + "/participant/checkins").status == 401
        page.close()
    (out/"android-client.json").write_text(json.dumps(evidence,indent=2)+"\n")
    print("PASS: genuine Android Chrome staff and fictional participant workflows")


if __name__=="__main__":
    run()
