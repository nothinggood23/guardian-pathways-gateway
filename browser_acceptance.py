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
        page.goto(BASE+"/participant/login")
        assert page.get_by_label("Case number",exact=True).is_visible()
        assert page.get_by_label("Password",exact=True).is_visible()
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
        skip.press("Enter")
        assert page.evaluate("document.activeElement.id")=="main-content"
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
        dashboard=page.locator("main#main-content.guardian-dashboard")
        assert dashboard.count()==1
        expected_layout="grid" if label=="desktop" else "block"
        assert dashboard.evaluate("(el) => getComputedStyle(el).display")==expected_layout
        assert dashboard.locator(":scope > section").count()>=4
        shell=page.locator(".guardian-shell")
        expected_position="sticky" if label=="desktop" else "static"
        assert shell.evaluate("(el) => getComputedStyle(el).position")==expected_position
        assert page.get_by_role("navigation",name="Dashboard sections").is_visible()
        assert page.locator("section#participants-panel").count()==1
        assert page.locator("section#plans-panel").count()==1
        # Overview metrics reflow to one column on mobile, two on desktop.
        metrics=page.locator(".guardian-overview .guardian-metric")
        assert metrics.count()==2
        assert "Fictional cases shown" in metrics.nth(0).inner_text()
        assert "Simulated outstanding balance" in metrics.nth(1).inner_text()
        expected_columns=1 if label=="mobile" else 2
        assert len(page.locator(".guardian-overview").evaluate("(el) => getComputedStyle(el).gridTemplateColumns.split(' ')"))==expected_columns
        # Search is a named landmark and Clear explains its purpose.
        search_form=page.get_by_role("search")
        assert search_form.count()==1
        assert page.get_by_role("search",name="Participant directory").count()==1
        assert search_form.get_by_role("link",name="Clear participant search").is_visible()
        # Anchor shortcuts expose their target panel and visually highlight it.
        shortcut=page.get_by_role("navigation",name="Dashboard sections").get_by_role("link",name="Participants")
        shortcut.focus()
        shortcut.press("Enter")
        assert page.evaluate("location.hash")=="#participants-panel"
        assert page.locator("#participants-panel:target").count()==1
        assert page.evaluate("document.activeElement.id")=="participants-panel"
        page.keyboard.press("Tab")
        assert page.evaluate("document.activeElement.id")=="participant-search"
        assert page.locator("#participants-panel").bounding_box()["y"] >= (70 if label=="desktop" else 0)
        assert page.locator("#participants-panel").evaluate("(el) => getComputedStyle(el).borderTopColor")=="rgb(227, 191, 125)"
        assert skip.evaluate("(el) => getComputedStyle(el).clipPath")=="inset(50%)"
        page.screenshot(path=str(OUT/f"{label}-keyboard-participants.png"))
        page.keyboard.press("Escape")
        page.goto(BASE+"/")
        page.screenshot(path=str(OUT/f"{label}-dashboard.png"),full_page=True)
        for width in (320,390,720,1440):
            page.set_viewport_size({"width":width,"height":844})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), width
            menu.click()
            bounds=nav.bounding_box()
            assert bounds and bounds["x"]>=0 and bounds["x"]+bounds["width"]<=width, (width,bounds)
            menu.click()
        page.set_viewport_size(viewport)
        search_form.get_by_role("searchbox").fill("DEMO-001")
        search_form.get_by_role("button",name="Search",exact=True).click()
        assert page.evaluate("location.hash")=="#participants-panel"
        assert page.locator(".guardian-search-results").inner_text()=="1 matching fictional participant"
        search_form.get_by_role("link",name="Clear participant search").click()
        assert page.evaluate("location.hash")=="#participants-panel"
        assert search_form.get_by_role("searchbox").input_value()==""
        page.get_by_role("link",name="Financial overview").click()
        assert page.get_by_role("heading",name="Financial overview").is_visible()
        page.screenshot(path=str(OUT/f"{label}-finance.png"),full_page=True)
        for route,heading,slug in [("/staff","Team management","staff"),("/staff/mfa","Set up authenticator","mfa-setup"),("/staff/password","Change staff password","password")]:
            page.goto(BASE+route)
            assert page.get_by_role("heading",name=heading).is_visible()
            if slug=="mfa-setup":
                page.locator("code").evaluate("(el) => { el.textContent = '[REDACTED TEST SECRET]'; }")
            page.screenshot(path=str(OUT/f"{label}-{slug}.png"),full_page=True)
        page.goto(BASE+"/")
        search_form.get_by_role("combobox",name="Status filter").select_option("Active")
        search_form.get_by_role("combobox",name="Sort participants").select_option("newest")
        search_form.get_by_role("searchbox").fill("Fictional")
        search_form.get_by_role("button",name="Search",exact=True).click()
        private=page.get_by_role("group",name="My saved views")
        private.get_by_role("button",name="Save current filters").click()
        assert search_form.get_by_role("searchbox").input_value()==""
        assert private.get_by_role("link",name="Active · Recently added").count()==1
        assert "q=" not in private.get_by_role("link",name="Active · Recently added").get_attribute("href")
        page.goto(BASE+"/")
        private.get_by_role("link",name="Active · Recently added").click()
        assert search_form.get_by_role("combobox",name="Status filter").input_value()=="Active"
        assert search_form.get_by_role("combobox",name="Sort participants").input_value()=="newest"
        if label=="mobile":
            page.set_viewport_size({"width":320,"height":640})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
            target=private.get_by_role("button",name="Remove view: Active · Recently added").bounding_box()
            assert target and target["height"]>=44
            page.set_viewport_size(viewport)
        private.screenshot(path=str(OUT/f"{label}-directory-saved-views.png"))
        # The preceding viewport leaves a draft, then another staff member edits the case.
        page.goto(BASE+"/case/1")
        if label=="mobile":
            assert page.get_by_role("alert").get_by_text("This draft predates the current label",exact=False).is_visible()
            assert page.get_by_label("Display label",exact=True).input_value()=="Private fictional draft desktop"
            assert page.get_by_text("Current label: Assigned fictional case desktop",exact=True).is_visible()
            page.get_by_role("button",name="Discard saved draft").click()
        # Two independent tab views exercise stale-version recovery on a fictional label.
        other=context.new_page()
        other.goto(BASE+"/case/1")
        first=f"Demo label {label}"
        draft=f"Reviewed label {label}"
        page.get_by_label("Display label",exact=True).fill(first)
        page.get_by_role("button",name="Save display label").click()
        assert page.get_by_text(f"Current label: {first}",exact=True).is_visible()
        other.get_by_label("Display label",exact=True).fill(draft)
        with other.expect_response(lambda r:r.url==BASE+"/case/1/label" and r.request.method=="POST") as save:
            other.get_by_role("button",name="Save display label").click()
        assert save.value.status==409
        assert other.get_by_role("alert").get_by_text("Someone saved another version",exact=False).is_visible()
        assert other.get_by_text(f"Current label: {first}",exact=True).is_visible()
        assert other.get_by_label("Display label",exact=True).input_value()==draft
        other.screenshot(path=str(OUT/f"{label}-case-label-conflict.png"),full_page=True)
        other.get_by_role("button",name="Save reviewed label").click()
        assert other.get_by_text(f"Current label: {draft}",exact=True).is_visible()
        other.close()
        # A stored draft survives navigation and never changes the case until reviewed and saved.
        page.goto(BASE+"/case/1")
        original=page.locator("#saved-case-label").inner_text()
        draft_name=f"Private fictional draft {label}"
        page.get_by_label("Display label",exact=True).fill(draft_name)
        page.get_by_role("button",name="Save private draft").click()
        page.goto(BASE+"/")
        page.goto(BASE+"/case/1")
        assert page.locator("#saved-case-label").inner_text()==original
        assert page.get_by_label("Display label",exact=True).input_value()==draft_name
        assert page.get_by_text("Private saved draft:",exact=False).is_visible()
        page.locator("#case-display-label").screenshot(path=str(OUT/f"{label}-private-draft.png"))
        page.get_by_role("button",name="Discard saved draft").click()
        assert page.get_by_text("Private saved draft:",exact=False).count()==0
        assert page.locator("#saved-case-label").inner_text()==original
        # Leave an admin-only draft so the next staff account can prove isolation.
        page.get_by_label("Display label",exact=True).fill(draft_name)
        page.get_by_role("button",name="Save private draft").click()
        # Start staff administration from the actual navigation, including at phone width.
        page.locator(".guardian-nav summary").click()
        page.get_by_role("navigation",name="Primary navigation").get_by_role("link",name="Team management").click()
        page.wait_for_url(BASE+"/staff")
        assert page.get_by_role("heading",name="Team management",exact=True).is_visible()
        page.locator("form").filter(has=page.get_by_role("button",name="Create")).locator("input[name=username]").fill("browser_case_manager_"+label)
        page.locator("form").filter(has=page.get_by_role("button",name="Create")).locator("input[name=password]").fill("case-manager-test-password")
        page.locator("form").filter(has=page.get_by_role("button",name="Create")).locator("select[name=role]").select_option("case_manager")
        page.get_by_role("button",name="Create",exact=True).click()
        assert ("browser_case_manager_"+label) in page.locator("body").inner_text()
        page.screenshot(path=str(OUT/f"{label}-staff-created.png"),full_page=True)
        page.goto(BASE+"/case/1")
        manager="browser_case_manager_"+label
        page.get_by_role("button",name="Assign "+manager,exact=True).click()
        remove=page.get_by_role("button",name="Remove assignment for "+manager,exact=True)
        assert remove.is_visible()
        remove.click()
        assignment=page.get_by_role("button",name="Assign "+manager,exact=True)
        assert assignment.is_visible()
        assert remove.count()==0
        assignment.click()
        assert remove.is_visible()
        # Clear administrator session; case managers must not access staff admin or finance.
        page.context.clear_cookies()
        page.goto(BASE+"/login")
        page.locator("input[name=username]").fill("browser_case_manager_"+label)
        page.locator("input[name=password]").fill("case-manager-test-password")
        page.get_by_role("button",name="Sign in").click()
        page.wait_for_url(BASE+"/")
        assert page.get_by_role("heading",name="Participants").is_visible()
        private=page.get_by_role("group",name="My saved views")
        assert private.get_by_text("No views saved for this account.").is_visible()
        assert private.get_by_role("link",name="Active · Recently added").count()==0
        search_form.get_by_role("combobox",name="Status filter").select_option("Pending")
        search_form.get_by_role("combobox",name="Sort participants").select_option("name")
        search_form.get_by_role("button",name="Search",exact=True).click()
        private.get_by_role("button",name="Save current filters").click()
        assert private.get_by_role("link",name="Pending · Name A–Z").is_visible()
        private.get_by_role("button",name="Remove view: Pending · Name A–Z").click()
        assert private.get_by_text("No views saved for this account.").is_visible()
        search_form.get_by_role("link",name="Clear participant search").click()
        # Navigation must not advertise routes denied to case managers.
        case_menu=page.locator(".guardian-nav summary")
        case_menu.click()
        case_nav=page.get_by_role("navigation",name="Primary navigation")
        assert case_nav.is_visible()
        assert case_nav.get_by_role("link",name="Participants").is_visible()
        assert case_nav.get_by_role("link",name="Financial overview").count()==0
        assert case_nav.get_by_role("link",name="Team management").count()==0
        assert case_nav.get_by_role("link",name="Password").is_visible()
        case_nav.get_by_role("link",name="Participants",exact=True).click()
        page.wait_for_url(BASE+"/#participants-panel")
        assert page.locator("#participants-panel").is_visible()
        case_menu.click()
        assert not case_nav.is_visible()
        assert page.goto(BASE+"/staff").status==403
        assert page.goto(BASE+"/finance").status==403
        page.goto(BASE+"/case/1")
        assert page.get_by_text("Private saved draft:",exact=False).count()==0
        assert "Private fictional draft" not in page.get_by_label("Display label",exact=True).input_value()
        page.get_by_label("Display label",exact=True).fill("Assigned fictional case "+label)
        page.get_by_role("button",name="Save display label").click()
        assert page.get_by_text("Current label: Assigned fictional case "+label).is_visible()
        assert page.get_by_role("heading",name="Fictional case assignments").count()==0
        page.goto(BASE+"/")
        page.screenshot(path=str(OUT/f"{label}-case-manager.png"),full_page=True)
        # Case manager can create a fictional enrollment and inspect its profile.
        page.goto(BASE+"/")
        enrollment_form=page.locator("form[action='/enroll/review']")
        case_number=enrollment_form.get_by_role("spinbutton",name="Fictional case number")
        assert case_number.get_attribute("aria-describedby")=="case-number-help"
        assert enrollment_form.get_by_text("No real participant details.",exact=False).is_visible()
        assert enrollment_form.get_by_role("combobox",name="Initial case status").is_visible()
        assert case_number.get_attribute("min")=="1" and case_number.get_attribute("max")=="999999"
        page.locator("form[action='/enroll/review'] input[name=number]").fill("71" if label=="desktop" else "72")
        page.locator("form[action='/enroll/review'] select[name=status]").select_option("Active")
        page.get_by_role("button",name="Review fictional enrollment").click()
        assert page.get_by_role("heading",name="Review fictional enrollment").is_visible()
        assert page.get_by_text("No record has been created yet.",exact=False).is_visible()
        if os.environ.get("AXE_SCRIPT"):
            page.add_script_tag(path=os.environ["AXE_SCRIPT"])
            review_errors=page.evaluate("""async () => (await axe.run(document,{
                runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v=>v.id)""")
            assert not review_errors, review_errors
        if label=="mobile":
            page.set_viewport_size({"width":320,"height":640})
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
            edit_bounds=page.get_by_role("button",name="Edit case details").bounding_box()
            assert edit_bounds and edit_bounds["height"]>=44
            page.set_viewport_size(viewport)
        page.get_by_role("button",name="Edit case details").click()
        assert case_number.input_value()==("71" if label=="desktop" else "72")
        assert page.evaluate("document.activeElement.id")=="case-number"
        enrollment_form.get_by_role("button",name="Review fictional enrollment").click()
        page.screenshot(path=str(OUT/f"{label}-enrollment-review.png"),full_page=True)
        page.get_by_role("button",name="Confirm fictional enrollment").click()
        assert page.get_by_role("heading",name="Participants").is_visible()
        # Keep the original fictional enrollment intact and offer an accessible correction.
        assert page.evaluate("location.hash")=="#participants-panel"
        case_number.fill("71" if label=="desktop" else "72")
        enrollment_form.get_by_role("combobox",name="Initial case status").select_option("Active")
        with page.expect_response(lambda r: r.url==BASE+"/enroll/review" and r.request.method=="POST") as result:
            enrollment_form.get_by_role("button",name="Review fictional enrollment").click()
        assert result.value.status==409
        assert enrollment_form.get_by_role("alert").get_by_text("already exists",exact=False).is_visible()
        assert case_number.get_attribute("aria-invalid")=="true"
        assert "enrollment-error" in case_number.get_attribute("aria-describedby")
        assert case_number.input_value()==("71" if label=="desktop" else "72")
        assert enrollment_form.get_by_role("combobox").input_value()=="Active"
        assert page.evaluate("document.activeElement.id")=="case-number"
        page.screenshot(path=str(OUT/f"{label}-enrollment-recovery.png"))
        case_number.fill("81" if label=="desktop" else "82")
        enrollment_form.get_by_role("button",name="Review fictional enrollment").click()
        page.get_by_role("link",name="Cancel enrollment").click()
        assert not page.get_by_role("link",name="Fictional Participant "+("81" if label=="desktop" else "82"),exact=True).count()
        case_number.fill("81" if label=="desktop" else "82")
        enrollment_form.get_by_role("combobox",name="Initial case status").select_option("Pending")
        enrollment_form.get_by_role("button",name="Review fictional enrollment").click()
        page.get_by_role("button",name="Confirm fictional enrollment").click()
        assert not enrollment_form.get_by_role("alert").count()
        assert page.get_by_role("link",name="Fictional Participant "+("81" if label=="desktop" else "82"),exact=True).is_visible()
        # A stale status editor must recover without adding another history entry.
        review_case=page.get_by_role("link",name="Fictional Participant "+("81" if label=="desktop" else "82"),exact=True)
        directory_url=page.url
        review_case.click()
        profile_url=page.url.split("#",1)[0]
        assert page.get_by_role("combobox",name="Case status").count()==0
        assert page.get_by_text("An administrator must assign you",exact=False).is_visible()
        admin_assignment=browser.new_context(viewport=viewport)
        assign_page=admin_assignment.new_page()
        assign_page.goto(BASE+"/login")
        assign_page.get_by_label("Username",exact=True).fill("admin")
        assign_page.get_by_label("Password",exact=True).fill("browser-test-password")
        assign_page.get_by_role("button",name="Sign in").click()
        assign_page.wait_for_url(BASE+"/")
        assign_page.goto(profile_url)
        assign_page.get_by_role("button",name="Assign "+manager,exact=True).click()
        assert assign_page.get_by_role("button",name="Remove assignment for "+manager,exact=True).is_visible()
        page.reload()
        older=context.new_page()
        older.goto(profile_url)
        for current in (page,older):
            current.get_by_role("combobox",name="Case status").select_option("Active")
        page.get_by_role("button",name="Update case status").click()
        with older.expect_response(lambda r:r.url==profile_url and r.request.method=="POST") as stale:
            older.get_by_role("button",name="Update case status").click()
        assert stale.value.status==409
        assert older.get_by_role("alert").get_by_text("Another session changed",exact=False).is_visible()
        assert older.get_by_role("combobox",name="Case status").input_value()=="Active"
        assert older.get_by_role("option",name="Completed").is_disabled()
        older.close()
        for requirement in ("Orientation","Education","Completion review"):
            page.get_by_role("button",name=f"Mark complete: {requirement}",exact=True).click()
        assert page.get_by_role("option",name="Completed").is_enabled()
        page.get_by_role("combobox",name="Case status").select_option("Completed")
        page.get_by_role("button",name="Update case status").click()
        assert page.get_by_text("Current fictional status: Completed").is_visible()
        assert page.get_by_role("button",name="Update case status").count()==0
        page.locator("#program-status").screenshot(path=str(OUT/f"{label}-status-completed.png"))
        assign_page.get_by_role("button",name="Remove assignment for "+manager,exact=True).click()
        page.reload()
        assert page.get_by_role("combobox",name="Case status").count()==0
        admin_assignment.close()
        page.goto(directory_url)
        # Server-side search works without JavaScript and can be cleared.
        clear=page.get_by_role("link",name="Clear participant search",exact=True)
        clear_box=clear.bounding_box()
        assert clear_box and clear_box["height"]>=44, f"Search Clear touch target too small: {clear_box}"
        if label=="mobile":
            search_box=page.get_by_role("searchbox",name="Search participants").bounding_box()
            button_box=page.get_by_role("button",name="Search",exact=True).bounding_box()
            assert search_box and button_box and clear_box
            assert button_box["y"]>=search_box["y"]+search_box["height"]-1
            assert clear_box["y"]>=button_box["y"]+button_box["height"]-1
            assert clear_box["width"]>=search_box["width"]*.9

        page.get_by_role("searchbox",name="Search participants").fill("DEMO-000071" if label=="desktop" else "DEMO-000072")
        page.get_by_role("button",name="Search",exact=True).click()
        assert page.evaluate("location.hash")=="#participants-panel"
        assert page.locator("section a[href^='/case/']").count()==1
        assert page.locator(".guardian-search-results").inner_text()=="1 matching fictional participant"
        assert page.get_by_role("searchbox",name="Search participants").get_attribute("aria-describedby")=="participant-search-help"
        assert ("DEMO-000071" if label=="desktop" else "DEMO-000072") in page.locator("body").inner_text()
        page.get_by_role("link",name="Clear participant search",exact=True).click()
        assert page.locator("section a[href^='/case/']").count()>=1
        page.get_by_role("searchbox",name="Search participants").fill("DEMO-NOT-FOUND")
        page.get_by_role("button",name="Search",exact=True).click()
        assert page.get_by_role("status").get_by_text("No matching fictional participants",exact=False).is_visible()
        assert page.locator("section a[href^='/case/']").count()==0
        assert page.locator(".guardian-search-results").inner_text()=="0 matching fictional participants"
        page.get_by_role("link",name="Clear participant search",exact=True).click()
        case_link=page.get_by_role("link",name="Fictional Participant "+("71" if label=="desktop" else "72"),exact=True)
        case_link.click()
        assert page.get_by_role("heading").count()>=1
        assert page.get_by_text("Current fictional status: Active").is_visible()
        assert page.get_by_role("combobox",name="Case status").count()==0
        assert page.get_by_role("button",name="Save display label").count()==0
        assert page.get_by_text("Only administrators and assigned case managers",exact=False).is_visible()
        assert page.get_by_label("New demo portal password",exact=True).count()==0
        assert page.get_by_text("Only administrators and assigned managers",exact=False).is_visible()
        page.screenshot(path=str(OUT/f"{label}-case-profile.png"),full_page=True)
        fixture_case_url=page.url.split("#",1)[0]
        assert page.get_by_role("link",name="Documents and reminders").count()==0
        assert page.goto(fixture_case_url+"/documents").status==403

        # Role-denied routes must be rejected above, not silently omitted from the audit.
        for route in ["/","/case/1"]:
            assert page.goto(BASE+route).status==200
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), route
        page.context.clear_cookies()
        page.goto(BASE+"/login")
        page.get_by_label("Username",exact=True).fill("admin")
        page.get_by_label("Password",exact=True).fill("browser-test-password")
        page.get_by_role("button",name="Sign in").click()
        page.wait_for_url(BASE+"/")
        # Review and approve a built-in sample, authenticated participant submission,
        # and staff receipt confirmation. No local file selection or user-provided text.
        page.goto(fixture_case_url)
        page.get_by_label("New demo portal password").fill("fixture-browser-participant-only")
        page.get_by_role("button",name="Set or reset demo password").click()
        page.get_by_role("link",name="Documents and reminders",exact=True).click()
        assert page.get_by_role("heading",name="Participant workspace",exact=True).is_visible()
        staff_workspace=page.url.split("?",1)[0]
        sample="Sample orientation form"
        assert page.locator("input[type=file]").count()==0
        page.get_by_label("Sample document",exact=True).select_option("orientation-v1")
        page.get_by_role("button",name="Create request and draft").press("Enter")
        assert page.get_by_text("Needs review",exact=True).is_visible()
        page.locator(".guardian-nav summary").press("Enter")
        page.get_by_role("navigation",name="Primary navigation").get_by_role("link",name="Reminder queue").click()
        assert page.get_by_role("heading",name="Reminder queue",exact=True).is_visible()
        assert page.locator("main#main-content").count()==1
        page.screenshot(path=str(OUT/f"{label}-fixture-reminder-queue.png"),full_page=True)
        page.get_by_role("button",name="Approve reminder for "+sample).click()
        assert page.get_by_role("status").get_by_text("Reminder updated.").is_visible()

        with browser.new_context(viewport=viewport,java_script_enabled=False) as participant_context:
            participant=participant_context.new_page()
            participant.goto(BASE+"/participant/login")
            participant.get_by_label("Case number",exact=True).fill(fixture_case_url.rsplit("/",1)[-1])
            participant.get_by_label("Password",exact=True).fill("fixture-browser-participant-only")
            participant.get_by_role("button",name="Sign in").press("Enter")
            participant.get_by_role("link",name="Documents and reminders",exact=True).click()
            assert participant.get_by_text("Friendly reminder:",exact=False).is_visible()
            assert participant.locator("input[type=file]").count()==0
            participant.get_by_role("button",name="Submit sample: "+sample).press("Enter")
            assert participant.get_by_role("status").get_by_text("Fictional sample received.").is_visible()
            assert participant.get_by_text("No active reminders.",exact=False).is_visible()
            with participant.expect_download() as response:
                participant.get_by_role("link",name="Download "+sample,exact=True).click()
            assert response.value.path().read_bytes().startswith(b"FICTIONAL DEMO ONLY")
            participant.screenshot(path=str(OUT/f"{label}-fixture-sample-received.png"),full_page=True)
            participant.get_by_role("navigation",name="Workspace",exact=True).get_by_role("link",name="Participant home").click()
            participant.get_by_role("link",name="Program check-ins",exact=True).click()
            participant.get_by_role("button",name="Submit orientation check-in",exact=True).press("Enter")
            assert participant.get_by_text("Awaiting staff review",exact=True).is_visible()
            page.goto(fixture_case_url)
            page.get_by_role("link",name="Program check-ins",exact=True).click()
            page.get_by_role("button",name="Return orientation for retry",exact=True).press("Enter")
            participant.reload()
            assert participant.get_by_text("Ready to retry",exact=True).is_visible()
            participant.get_by_role("button",name="Submit orientation check-in",exact=True).press("Enter")
            page.reload()
            page.get_by_role("button",name="Acknowledge orientation check-in",exact=True).press("Enter")
            participant.reload()
            assert participant.get_by_text("Acknowledged",exact=True).is_visible()
            assert participant.evaluate("document.documentElement.scrollWidth <= innerWidth + 2")
            participant.screenshot(path=str(OUT/f"{label}-fictional-checkin.png"),full_page=True)
            participant.get_by_role("link",name="Participant home",exact=True).click()
            assert participant.get_by_text("Orientation — Pending",exact=True).is_visible()

        for url in (staff_workspace, BASE+"/reminders?stage=closed"):
            assert page.goto(url).status==200
            assert page.get_by_text("Cancelled",exact=True).count()>=1
            if label=="mobile":
                page.set_viewport_size({"width":320,"height":844})
                assert page.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), url
                page.set_viewport_size(viewport)
            if os.environ.get("AXE_SCRIPT"):
                page.add_script_tag(path=os.environ["AXE_SCRIPT"])
                findings=page.evaluate("""async () => (await axe.run(document,{runOnly:{type:'tag',
                    values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v => v.id)""")
                assert not findings, (url,findings)
        # Audit the full allowed staff route set under an administrator session.
        for route in ["/login","/participant/login","/","/finance","/case/1"]:
            response=page.goto(BASE+route)
            assert response.status==200, f"Expected accessible demo route {route}: {response.status}"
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
            for route in ["/login","/participant/login","/", "/staff", "/staff/password", "/staff/mfa", "/finance", "/case/1"]:
                response=page.goto(BASE+route)
                assert response.status == 200, f"Expected accessible demo route {route}: {response.status}"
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
            for route in ["/login","/participant/login", "/", "/staff", "/staff/password", "/finance", "/case/1"]:
                response=page.goto(BASE+route)
                assert response.status == 200, f"Expected accessible demo route {route}: {response.status}"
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
    # Run the whole enrollment -> assignment -> draft -> save flow at each width.
    for width, number in ((320, 731320), (390, 731390)):
        with browser.new_context(viewport={"width":width,"height":740}) as admin_context, \
             browser.new_context(viewport={"width":width,"height":740}) as manager_context:
            admin=admin_context.new_page()
            manager_page=manager_context.new_page()

            def narrow_login(tab, username, password):
                tab.goto(BASE+"/login")
                tab.get_by_label("Username",exact=True).fill(username)
                tab.get_by_label("Password",exact=True).fill(password)
                tab.get_by_role("button",name="Sign in",exact=True).click()
                tab.wait_for_url(BASE+"/")

            def no_overflow(tab):
                assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth + 2"), (width,tab.url)

            narrow_login(admin,"admin","browser-test-password")
            enrollment=admin.locator("form[action='/enroll/review']")
            enrollment.get_by_role("spinbutton",name="Fictional case number").fill(str(number))
            enrollment.get_by_role("combobox",name="Initial case status").select_option("Active")
            no_overflow(admin)
            enrollment.get_by_role("button",name="Review fictional enrollment").click()
            assert admin.get_by_role("heading",name="Review fictional enrollment",exact=True).is_visible()
            assert admin.get_by_text("No record has been created yet.",exact=False).is_visible()
            no_overflow(admin)
            admin.get_by_role("button",name="Confirm fictional enrollment",exact=True).click()
            admin.get_by_role("link",name=f"Fictional Participant {number}",exact=True).click()
            profile=admin.url.split("#",1)[0]
            no_overflow(admin)

            account="browser_case_manager_mobile"
            narrow_login(manager_page,account,"case-manager-test-password")
            assert manager_page.goto(profile).status==200
            assert manager_page.get_by_label("Display label",exact=True).count()==0
            admin.get_by_role("button",name="Assign "+account,exact=True).click()
            manager_page.reload()
            label_input=manager_page.get_by_label("Display label",exact=True)
            original=manager_page.locator("#saved-case-label").inner_text()
            saved_label=f"Synthetic narrow profile {width}"
            label_input.fill(saved_label)
            manager_page.get_by_role("button",name="Save private draft",exact=True).click()
            manager_page.reload()
            assert label_input.input_value()==saved_label
            assert manager_page.locator("#saved-case-label").inner_text()==original
            no_overflow(manager_page)
            manager_page.get_by_role("button",name="Save display label",exact=True).click()
            assert manager_page.get_by_text("Current label: "+saved_label,exact=True).is_visible()
            assert manager_page.get_by_text("Private saved draft:",exact=False).count()==0
            no_overflow(manager_page)
            manager_page.locator("#case-display-label").screenshot(path=str(OUT/f"m4-complete-journey-{width}.png"))
            admin.get_by_role("button",name="Remove assignment for "+account,exact=True).click()
            manager_page.reload()
            assert manager_page.get_by_label("Display label",exact=True).count()==0
            assert manager_page.get_by_text("Current label: "+saved_label,exact=True).is_visible()
            no_overflow(manager_page)
            print(f"PASS: M4 enrollment, assignment, draft and save at {width}px")
    browser.close()
print("Chromium desktop/mobile acceptance passed; screenshots saved.")
