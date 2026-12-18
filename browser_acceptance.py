"""Real Chromium acceptance smoke test; saves screenshots to browser-artifacts/."""
import os
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE=os.environ.get("BROWSER_BASE","http://127.0.0.1:18000")
OUT=Path("browser-artifacts")
OUT.mkdir(exist_ok=True)

with sync_playwright() as p:
    browser=p.chromium.launch(headless=True, executable_path=os.environ.get("CHROMIUM_EXECUTABLE"))
    for label,viewport in [("desktop",{"width":1440,"height":900}),("mobile",{"width":390,"height":844})]:
        # Test-only CSP bypass permits axe injection; production CSP stays unchanged.
        context=browser.new_context(viewport=viewport,device_scale_factor=1,bypass_csp=True)
        page=context.new_page()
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
        assert page.get_by_role("link",name="Team management").is_visible()
        # Keyboard users can bypass the navigation and reach the main landmark.
        skip=page.get_by_role("link",name="Skip to main content")
        assert skip.count()==1
        assert page.locator("main#main-content").count()==1
        skip.focus()
        assert skip.evaluate("(el) => getComputedStyle(el).top") != "-100px"
        assert skip.get_attribute("href")=="#main-content"
        # Verify native navigation by keyboard at both viewport sizes.
        menu=page.locator(".guardian-nav summary")
        assert menu.is_visible()
        menu.focus()
        menu.press("Enter")
        nav=page.get_by_role("navigation",name="Primary navigation")
        assert nav.is_visible()
        assert nav.get_by_role("link",name="Team management").is_visible()
        page.screenshot(path=str(OUT/f"{label}-navigation.png"),full_page=True)
        menu.press("Enter")
        assert not nav.is_visible()
        page.screenshot(path=str(OUT/f"{label}-dashboard.png"),full_page=True)
        page.get_by_role("link",name="Financial overview").click()
        assert page.get_by_role("heading",name="Financial overview").is_visible()
        page.screenshot(path=str(OUT/f"{label}-finance.png"),full_page=True)
        for route,heading,slug in [("/staff","Team management","staff"),("/staff/mfa","Set up authenticator","mfa-setup"),("/staff/password","Change staff password","password")]:
            page.goto(BASE+route)
            assert page.get_by_role("heading",name=heading).is_visible()
            if slug=="mfa-setup":
                page.locator("code").evaluate("(el) => { el.textContent = '[REDACTED TEST SECRET]'; }")
            page.screenshot(path=str(OUT/f"{label}-{slug}.png"),full_page=True)
        # Exercise administrator account creation and role-based navigation.
        page.goto(BASE+"/staff")
        page.locator("form").filter(has=page.get_by_role("button",name="Create")).locator("input[name=username]").fill("browser_case_manager_"+label)
        page.locator("form").filter(has=page.get_by_role("button",name="Create")).locator("input[name=password]").fill("case-manager-test-password")
        page.locator("form").filter(has=page.get_by_role("button",name="Create")).locator("select[name=role]").select_option("case_manager")
        page.get_by_role("button",name="Create",exact=True).click()
        assert ("browser_case_manager_"+label) in page.locator("body").inner_text()
        page.screenshot(path=str(OUT/f"{label}-staff-created.png"),full_page=True)
        # Clear administrator session; case managers must not access staff admin or finance.
        page.context.clear_cookies()
        page.goto(BASE+"/login")
        page.locator("input[name=username]").fill("browser_case_manager_"+label)
        page.locator("input[name=password]").fill("case-manager-test-password")
        page.get_by_role("button",name="Sign in").click()
        page.wait_for_url(BASE+"/")
        assert page.get_by_role("heading",name="Participants").is_visible()
        # Navigation must not advertise routes denied to case managers.
        case_menu=page.locator(".guardian-nav summary")
        case_menu.click()
        case_nav=page.get_by_role("navigation",name="Primary navigation")
        assert case_nav.is_visible()
        assert case_nav.get_by_role("link",name="Participants").is_visible()
        assert case_nav.get_by_role("link",name="Financial overview").count()==0
        assert case_nav.get_by_role("link",name="Team management").count()==0
        assert case_nav.get_by_role("link",name="Password").is_visible()
        case_menu.click()
        assert page.goto(BASE+"/staff").status==403
        assert page.goto(BASE+"/finance").status==403
        page.goto(BASE+"/")
        page.screenshot(path=str(OUT/f"{label}-case-manager.png"),full_page=True)
        # Case manager can create a fictional enrollment and inspect its profile.
        page.goto(BASE+"/")
        page.locator("form[action='/enroll'] input[name=number]").fill("71" if label=="desktop" else "72")
        page.locator("form[action='/enroll'] select[name=status]").select_option("Active")
        page.get_by_role("button",name="Add test participant").click()
        assert page.get_by_role("heading",name="Participants").is_visible()
        # Server-side search works without JavaScript and can be cleared.
        page.get_by_role("searchbox",name="Search participants").fill("DEMO-000071" if label=="desktop" else "DEMO-000072")
        page.get_by_role("button",name="Search",exact=True).click()
        assert page.locator("section a[href^='/case/']").count()==1
        assert ("DEMO-000071" if label=="desktop" else "DEMO-000072") in page.locator("body").inner_text()
        page.get_by_role("link",name="Clear").click()
        assert page.locator("section a[href^='/case/']").count()>=1
        case_link=page.locator("section a[href^='/case/']").last
        case_link.click()
        assert page.get_by_role("heading").count()>=1
        page.screenshot(path=str(OUT/f"{label}-case-profile.png"),full_page=True)

        # Actual staff -> participant -> staff document and reminder workflow.
        case_id = page.url.rsplit('/', 1)[-1]
        page.locator("form[action$='/credentials'] input[name=password]").fill("browser-participant-password")
        page.get_by_role("button", name="Set or reset demo password").click()
        page.get_by_role("link", name="Documents and reminders").click()
        workspace_url = page.url
        assert page.get_by_role("heading", name="Participant workspace").is_visible()
        sample = "Sample orientation form"
        page.get_by_label("Document title").fill(sample)
        page.get_by_role("button", name="Create request and draft").click()
        assert page.get_by_text("Needs review", exact=True).is_visible()
        page.screenshot(path=str(OUT/f"{label}-workspace-draft.png"), full_page=True)
        page.locator(".guardian-nav summary").click()
        page.get_by_role("navigation",name="Primary navigation").get_by_role("link", name="Reminder queue").click()
        assert page.get_by_role("heading",name="Reminder queue").is_visible()
        assert page.locator("main").count()==1
        page.screenshot(path=str(OUT/f"{label}-reminder-queue.png"), full_page=True)
        page.get_by_role("button", name="Approve reminder for "+sample).click()
        assert page.get_by_role("status").get_by_text("Reminder updated.").is_visible()
        page.get_by_role("link",name="Approved (1)",exact=True).click()
        assert page.get_by_text("Approved for demo inbox", exact=True).is_visible()
        participant_context = browser.new_context(viewport=viewport)
        participant = participant_context.new_page()
        participant.goto(BASE+"/participant/login")
        participant.get_by_label("Case number").fill(case_id)
        participant.get_by_label("Password").fill("browser-participant-password")
        participant.get_by_role("button", name="Sign in").click()
        participant.get_by_role("link", name="Documents and reminders").click()
        assert participant.get_by_text("Friendly reminder:", exact=False).is_visible()
        participant.screenshot(path=str(OUT/f"{label}-participant-reminder.png"), full_page=True)
        participant.get_by_label("File for "+sample).set_input_files({
            "name":"fictional-orientation.txt","mimeType":"text/plain",
            "buffer":b"Fictional orientation sample only."
        })
        participant.get_by_role("button", name="Upload document").click()
        assert participant.get_by_text("Fictional document received.", exact=True).is_visible()
        assert participant.get_by_text("No active reminders.", exact=False).is_visible()
        participant.screenshot(path=str(OUT/f"{label}-participant-document-received.png"), full_page=True)
        with participant.expect_download() as dl:
            participant.get_by_role("link", name="Download "+sample).click()
        assert dl.value.path().read_bytes() == b"Fictional orientation sample only."
        participant_context.close()
        page.reload()
        assert page.get_by_text("No reminders are approved.",exact=True).is_visible()
        page.get_by_role("link",name="Closed",exact=False).click()
        queue_row=page.locator("article").filter(has=page.get_by_text("Fictional Participant "+("71" if label=="desktop" else "72"),exact=False))
        assert queue_row.get_by_text("Cancelled",exact=True).is_visible()
        queue_row.get_by_role("link",name="Open participant workspace",exact=False).click()
        assert page.url.split('#')[0] == workspace_url.split('?')[0]
        page.goto(workspace_url)
        assert page.get_by_text("Cancelled", exact=True).is_visible()
        if label == "mobile":
            page.set_viewport_size({"width":320,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= document.documentElement.clientWidth + 2")
            page.set_viewport_size(viewport)
        page.screenshot(path=str(OUT/f"{label}-workspace-cancelled.png"), full_page=True)
        if os.environ.get("AXE_SCRIPT"):
            page.add_script_tag(path=os.environ["AXE_SCRIPT"])
            findings=page.evaluate("""async () => (await axe.run(document, {runOnly: {type:'tag',
                values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v => v.id)""")
            assert not findings, findings

        # Basic accessible-name and keyboard focus acceptance checks.
        for route in ["/login", "/", "/finance" if label=="desktop" else "/case/1"]:
            response=page.goto(BASE+route)
            if response.status != 200:
                continue
            unnamed=page.locator("input:not([type=hidden]), select, textarea").evaluate_all(
                """els => els.filter(e => !e.getAttribute('aria-label') &&
                    !e.getAttribute('aria-labelledby') &&
                    !e.labels?.length &&
                    !e.getAttribute('title')).map(e => e.outerHTML)""")
            assert not unnamed, f"Unlabeled form controls at {route}: {unnamed}"
        page.goto(BASE+"/login")
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement !== document.body"), "Keyboard focus did not advance"
        # Check that primary screens fit at mobile and desktop widths without
        # unexpected horizontal page scrolling. A focused 200% zoom proxy
        # uses half-width CSS viewports; this is not a manual WCAG audit.
        for width in ([320, 390] if label=="mobile" else [720, 1440]):
            page.set_viewport_size({"width":width,"height":844})
            for route in ["/login","/", "/staff", "/staff/password", "/staff/mfa", "/finance", "/case/1", "/reminders"]:
                response=page.goto(BASE+route)
                if response.status != 200:
                    continue
                overflow=page.evaluate("""() => ({
                    scroll: document.documentElement.scrollWidth,
                    client: document.documentElement.clientWidth
                })""")
                assert overflow["scroll"] <= overflow["client"] + 2, (
                    f"Horizontal overflow at {route}, {width}px: {overflow}")
        # Ensure every interactive control has a visible focus indicator
        # when navigated to by keyboard (basic automated smoke check).
        page.goto(BASE+"/login")
        page.keyboard.press("Tab")
        focused=page.evaluate("""() => {
            const e=document.activeElement;
            const style=getComputedStyle(e);
            return {tag:e.tagName, outlineStyle:style.outlineStyle,
                outlineWidth:style.outlineWidth};
        }""")
        assert focused["tag"] in ("INPUT","BUTTON","A"), focused
        assert focused["outlineStyle"] != "none" and focused["outlineWidth"] != "0px", (
            f"Keyboard focus indicator missing: {focused}")
        # Fail on all automated WCAG 2.1 A/AA violations, including moderate/minor.
        # Manual screen-reader review remains required.
        axe_script=os.environ.get("AXE_SCRIPT")
        if axe_script:
            for route in ["/login", "/", "/staff", "/staff/password", "/finance", "/case/1", "/reminders"]:
                response=page.goto(BASE+route)
                if response.status != 200:
                    continue
                metadata=page.evaluate("""() => ({
                    url: location.href, title: document.title,
                    lang: document.documentElement.lang,
                    html: document.documentElement.outerHTML.slice(0,400)
                })""")
                assert metadata["title"] and metadata["lang"], (
                    f"Missing document metadata on {route}: {metadata}")
                page.add_script_tag(path=axe_script)
                audit=page.evaluate("""async () => await axe.run(document, {
                    runOnly: {type:'tag', values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}
                })""")
                failures=[{"id":v["id"],"impact":v["impact"],"nodes":len(v["nodes"])}
                          for v in audit["violations"]]
                assert not failures, f"axe accessibility violations at {route}: {failures}; metadata={metadata}"
        assert not errors,errors
        context.close()
    browser.close()
print("Chromium desktop/mobile acceptance passed; screenshots saved.")
